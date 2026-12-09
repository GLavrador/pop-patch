import time
from collections.abc import Callable
from typing import Any

from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
from anthropic.types.messages.batch_create_params import Request

from pop_patch.bronze import BronzeStore
from pop_patch.classify import (
    PROMPT_VERSION,
    Announcement,
    ModelSpec,
    estimate_cost,
    request_params,
    safe_parse,
    usage_cost,
)
from pop_patch.collect import Progress, Run, quiet

POLL_SECONDS = 30


class BudgetExceededError(Exception):
    pass


def pending(store: BronzeStore, spec: ModelSpec, announcements: list[Announcement]) -> list:
    with store.connect() as db:
        done = {
            (gid, text_hash)
            for gid, text_hash in db.execute(
                "SELECT gid, text_hash FROM llm_labels "
                "WHERE model = ? AND prompt_version = ? AND error IS NULL",
                [spec.model_id, PROMPT_VERSION],
            ).fetchall()
        }
    return [item for item in announcements if (item.gid, item.text_hash) not in done]


def submit(client: Any, spec: ModelSpec, announcements: list[Announcement]) -> str:
    requests = [
        Request(
            custom_id=item.gid,
            params=MessageCreateParamsNonStreaming(**request_params(spec, item)),
        )
        for item in announcements
    ]
    return client.messages.batches.create(requests=requests).id


def wait(
    client: Any,
    batch_id: str,
    sleep: Callable[[float], None] = time.sleep,
    progress: Progress = quiet,
) -> None:
    while True:
        batch = client.messages.batches.retrieve(batch_id)
        if batch.processing_status == "ended":
            return
        progress(f"batch {batch_id}: {batch.request_counts.processing} still processing")
        sleep(POLL_SECONDS)


def result_row(spec: ModelSpec, item: Announcement, batch_id: str, result: Any) -> dict:
    row = {
        "gid": item.gid,
        "model": spec.model_id,
        "prompt_version": PROMPT_VERSION,
        "text_hash": item.text_hash,
        "truncated": item.truncated,
        "change_types": [],
        "input_tokens": 0,
        "output_tokens": 0,
        "batch_id": batch_id,
    }
    if result.type != "succeeded":
        return row | {"error": f"batch request {result.type}"}
    message = result.message
    row |= {
        "stop_reason": message.stop_reason,
        "input_tokens": message.usage.input_tokens,
        "output_tokens": message.usage.output_tokens,
    }
    if message.stop_reason == "refusal":
        return row | {"error": "refused"}
    text = next((block.text for block in message.content if block.type == "text"), "")
    label, evidence, error = safe_parse(text)
    if label is None:
        return row | {"error": error}
    return row | {
        "category": label.category,
        "size": label.size,
        "change_types": list(label.change_types),
        "balance_direction": label.balance_direction,
        "evidence": evidence,
    }


def label_announcements(
    client: Any,
    store: BronzeStore,
    spec: ModelSpec,
    announcements: list[Announcement],
    budget_usd: float,
    run: Run,
    sleep: Callable[[float], None] = time.sleep,
    progress: Progress = quiet,
) -> float:
    todo = pending(store, spec, announcements)
    if not todo:
        progress("nothing to label")
        return 0.0
    estimate = estimate_cost(spec, todo)
    if estimate > budget_usd:
        raise BudgetExceededError(
            f"{len(todo)} posts would cost about US$ {estimate:.2f}, over US$ {budget_usd:.2f}"
        )
    progress(f"submitting {len(todo)} posts, estimated US$ {estimate:.2f}")
    batch_id = submit(client, spec, todo)
    wait(client, batch_id, sleep, progress)
    by_gid = {item.gid: item for item in todo}
    rows = [
        result_row(spec, by_gid[result.custom_id], batch_id, result.result) | run.stamp()
        for result in client.messages.batches.results(batch_id)
    ]
    run.rows["llm_labels"] += store.append("llm_labels", rows)
    return usage_cost(
        spec,
        sum(row["input_tokens"] for row in rows),
        sum(row["output_tokens"] for row in rows),
    )
