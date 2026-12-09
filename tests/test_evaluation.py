import pytest

from pop_patch.annotations import AnnouncementLabel
from pop_patch.evaluation import label_scores, patch_scores


def patch(size: str, *change_types: str, direction: str | None = None) -> AnnouncementLabel:
    return AnnouncementLabel(
        category="patch", size=size, change_types=list(change_types), balance_direction=direction
    )


GOLD = {
    "a": patch("small", "fix"),
    "b": patch("large", "balance", "content", direction="nerfs"),
    "c": AnnouncementLabel(category="event_or_promotion"),
    "d": AnnouncementLabel(category="other"),
}


def test_patch_scores_count_unanswered_posts_as_misses():
    gold = {gid: label.category == "patch" for gid, label in GOLD.items()}

    scores = patch_scores(gold, {"a": True, "b": None, "c": True, "d": False})

    assert (scores.answered, scores.precision, scores.recall) == (3, 0.5, 0.5)
    assert scores.f1 == pytest.approx(0.5)


def test_label_scores_compare_details_only_on_shared_patches():
    predicted = {
        "a": patch("medium", "fix"),
        "b": patch("large", "balance", direction="nerfs"),
        "c": AnnouncementLabel(category="roadmap_or_dev_blog"),
        "d": None,
    }

    scores = label_scores(GOLD, predicted)

    assert scores.category_accuracy == 0.5
    assert scores.size_accuracy == 0.5
    assert scores.change_type_f1 == pytest.approx(0.8)
    assert scores.direction_accuracy == 1.0
