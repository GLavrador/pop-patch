import json

import pytest

from pop_patch.annotations import DEFINITIONS, BalanceDirection, Category, ChangeType
from pop_patch.classify import (
    MAX_CHARS,
    MODELS,
    SYSTEM_PROMPT,
    Announcement,
    estimate_cost,
    request_params,
    safe_parse,
)

POST = Announcement(gid="1", game="Helldivers 2", title="Patch 1.0", text="Railgun damage down")


def answer(**fields) -> str:
    base = {
        "evidence": "Lists weapon changes.",
        "category": "patch",
        "size": "small",
        "change_types": ["balance"],
        "balance_direction": "nerfs",
    }
    return json.dumps(base | fields)


def test_the_prompt_carries_every_definition():
    assert all(definition in SYSTEM_PROMPT for definition in DEFINITIONS.values())


def test_haiku_runs_without_thinking_and_opus_keeps_its_default():
    haiku = request_params(MODELS["haiku"], POST)
    opus = request_params(MODELS["opus"], POST)

    assert haiku["thinking"] == {"type": "disabled"}
    assert "thinking" not in opus
    assert haiku["output_config"]["format"]["type"] == "json_schema"
    assert "Railgun damage down" in haiku["messages"][0]["content"]


def test_a_patch_answer_becomes_a_label():
    label, evidence, error = safe_parse(answer())

    assert error is None
    assert label.category is Category.PATCH
    assert label.balance_direction is BalanceDirection.NERFS
    assert evidence == "Lists weapon changes."


def test_details_of_a_non_patch_are_dropped():
    label, _, _ = safe_parse(
        answer(category="event_or_promotion", size="not_a_patch", change_types=["content"])
    )

    assert label.category is Category.EVENT_OR_PROMOTION
    assert label.change_types == []


def test_a_direction_without_balance_changes_is_dropped():
    label, _, _ = safe_parse(answer(change_types=["fix", "fix"], balance_direction="buffs"))

    assert label.change_types == [ChangeType.FIX]
    assert label.balance_direction is None


@pytest.mark.parametrize("text", ["not json", answer(size="not_a_patch"), answer(category="sale")])
def test_unusable_answers_are_reported(text):
    label, _, error = safe_parse(text)

    assert label is None
    assert error.startswith("unusable answer")


def test_long_posts_are_cut_and_flagged():
    long_post = Announcement(gid="2", game="G", title="T", text="x" * (MAX_CHARS + 10))

    assert long_post.truncated
    assert len(long_post.prompt_text) == MAX_CHARS


def test_cost_grows_with_the_price_of_the_model():
    posts = [POST] * 100

    assert estimate_cost(MODELS["haiku"], posts) < estimate_cost(MODELS["sonnet"], posts)
    assert estimate_cost(MODELS["sonnet"], posts, batch=False) == pytest.approx(
        2 * estimate_cost(MODELS["sonnet"], posts)
    )
