import json
from types import SimpleNamespace

import pytest

from pop_patch.batches import BudgetExceededError, label_announcements
from pop_patch.bronze import ParquetBronze
from pop_patch.classify import MODELS, Announcement
from pop_patch.collect import Run

POSTS = [
    Announcement(gid=gid, game="Game", title=f"Post {gid}", text="Fixes and balance")
    for gid in ("1", "2", "3")
]


def succeeded(payload: dict | None, stop_reason: str = "end_turn") -> SimpleNamespace:
    text = json.dumps(payload) if payload else ""
    message = SimpleNamespace(
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=400, output_tokens=60),
        content=[SimpleNamespace(type="text", text=text)],
    )
    return SimpleNamespace(type="succeeded", message=message)


class FakeBatches:
    def __init__(self, results: dict[str, SimpleNamespace]) -> None:
        self.results_by_gid = results
        self.created: list[list] = []
        self.polls = 0

    def create(self, requests: list) -> SimpleNamespace:
        self.created.append(requests)
        return SimpleNamespace(id="batch-1")

    def retrieve(self, batch_id: str) -> SimpleNamespace:
        self.polls += 1
        status = "ended" if self.polls > 1 else "in_progress"
        return SimpleNamespace(
            processing_status=status, request_counts=SimpleNamespace(processing=3)
        )

    def results(self, batch_id: str):
        for request in self.created[-1]:
            gid = request["custom_id"]
            yield SimpleNamespace(custom_id=gid, result=self.results_by_gid[gid])


def fake_client(results: dict[str, SimpleNamespace]) -> SimpleNamespace:
    return SimpleNamespace(messages=SimpleNamespace(batches=FakeBatches(results)))


PATCH = {
    "evidence": "Patch notes.",
    "category": "patch",
    "size": "small",
    "change_types": ["fix"],
    "balance_direction": "no_balance_changes",
}


def test_results_are_stored_and_a_rerun_only_retries_failures(tmp_path):
    store = ParquetBronze(tmp_path)
    client = fake_client(
        {
            "1": succeeded(PATCH),
            "2": succeeded(None, stop_reason="refusal"),
            "3": SimpleNamespace(type="errored"),
        }
    )
    sleeps: list[float] = []

    cost = label_announcements(client, store, MODELS["haiku"], POSTS, 1.0, Run("t"), sleeps.append)
    label_announcements(client, store, MODELS["haiku"], POSTS, 1.0, Run("t"), sleeps.append)

    batches = client.messages.batches
    assert [len(requests) for requests in batches.created] == [3, 2]
    assert sleeps == [30]
    assert cost == pytest.approx((800 * 0.10 + 120 * 0.50) / 1_000_000 * 0.5)
    with store.connect() as db:
        rows = db.execute("SELECT gid, category, error FROM llm_labels ORDER BY gid").fetchall()
    assert rows == [
        ("1", "patch", None),
        ("2", None, "refused"),
        ("2", None, "refused"),
        ("3", None, "batch request errored"),
        ("3", None, "batch request errored"),
    ]


def test_nothing_is_submitted_over_budget(tmp_path):
    client = fake_client({})

    with pytest.raises(BudgetExceededError):
        label_announcements(
            client, ParquetBronze(tmp_path), MODELS["opus"], POSTS * 1000, 0.01, Run("t")
        )
    assert client.messages.batches.created == []
