import pytest
from pydantic import ValidationError

from pop_patch.annotations import AnnouncementLabel, Category, ChangeType, PatchSize


def test_a_patch_with_balance_changes_can_carry_a_direction():
    label = AnnouncementLabel(
        category="patch", size="medium", change_types=["balance", "fix"], balance_direction="nerfs"
    )

    assert label.size is PatchSize.MEDIUM
    assert label.change_types == [ChangeType.BALANCE, ChangeType.FIX]


@pytest.mark.parametrize(
    "fields",
    [
        {"category": "event_or_promotion", "size": "small"},
        {"category": "patch"},
        {
            "category": "patch",
            "size": "small",
            "change_types": ["fix"],
            "balance_direction": "buffs",
        },
        {"category": "sale"},
    ],
)
def test_inconsistent_labels_are_rejected(fields):
    with pytest.raises(ValidationError):
        AnnouncementLabel(**fields)


def test_non_patches_need_only_a_category():
    assert AnnouncementLabel(category="other").category is Category.OTHER
