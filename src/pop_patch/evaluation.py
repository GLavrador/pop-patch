from dataclasses import dataclass

from pop_patch.annotations import AnnouncementLabel, Category, ChangeType


@dataclass(frozen=True)
class PatchScores:
    items: int
    answered: int
    precision: float
    recall: float
    f1: float


@dataclass(frozen=True)
class LabelScores:
    category_accuracy: float
    size_accuracy: float | None
    change_type_f1: float | None
    direction_accuracy: float | None


def f1(precision: float, recall: float) -> float:
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def ratio(hits: int, total: int) -> float:
    return hits / total if total else 0.0


def patch_scores(gold: dict[str, bool], predicted: dict[str, bool | None]) -> PatchScores:
    answers = {gid: predicted.get(gid) for gid in gold}
    hits = sum(bool(answers[gid]) and gold[gid] for gid in gold)
    claimed = sum(bool(answer) for answer in answers.values())
    actual = sum(gold.values())
    precision, recall = ratio(hits, claimed), ratio(hits, actual)
    return PatchScores(
        items=len(gold),
        answered=sum(answer is not None for answer in answers.values()),
        precision=precision,
        recall=recall,
        f1=f1(precision, recall),
    )


def label_scores(
    gold: dict[str, AnnouncementLabel], predicted: dict[str, AnnouncementLabel | None]
) -> LabelScores:
    answers = {gid: predicted.get(gid) for gid in gold}
    correct = sum(
        answer is not None and answer.category is gold[gid].category
        for gid, answer in answers.items()
    )
    both_patches = [
        (gold[gid], answer)
        for gid, answer in answers.items()
        if answer is not None
        and gold[gid].category is Category.PATCH
        and answer.category is Category.PATCH
    ]
    sizes = sum(truth.size is answer.size for truth, answer in both_patches)
    hits = sum(
        len(set(truth.change_types) & set(answer.change_types)) for truth, answer in both_patches
    )
    claimed = sum(len(answer.change_types) for _, answer in both_patches)
    actual = sum(len(truth.change_types) for truth, _ in both_patches)
    with_balance = [
        (truth, answer)
        for truth, answer in both_patches
        if ChangeType.BALANCE in truth.change_types
    ]
    directions = sum(
        truth.balance_direction is answer.balance_direction for truth, answer in with_balance
    )
    return LabelScores(
        category_accuracy=ratio(correct, len(gold)),
        size_accuracy=ratio(sizes, len(both_patches)) if both_patches else None,
        change_type_f1=f1(ratio(hits, claimed), ratio(hits, actual)) if both_patches else None,
        direction_accuracy=ratio(directions, len(with_balance)) if with_balance else None,
    )
