from enum import StrEnum
from typing import Self

from pydantic import BaseModel, model_validator


class Category(StrEnum):
    PATCH = "patch"
    EVENT_OR_PROMOTION = "event_or_promotion"
    ROADMAP_OR_DEV_BLOG = "roadmap_or_dev_blog"
    OTHER = "other"


class PatchSize(StrEnum):
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"


class ChangeType(StrEnum):
    BALANCE = "balance"
    CONTENT = "content"
    FIX = "fix"
    PERFORMANCE = "performance"
    MONETIZATION = "monetization"
    UI = "ui"


class BalanceDirection(StrEnum):
    BUFFS = "buffs"
    NERFS = "nerfs"
    MIXED = "mixed"


DEFINITIONS: dict[StrEnum, str] = {
    Category.PATCH: "Ships or documents changes to the game: patch notes, hotfixes, an update "
    "or season going live.",
    Category.EVENT_OR_PROMOTION: "Sales, free weekends, in-game events, contests, giveaways, "
    "streams, store or DLC promotions.",
    Category.ROADMAP_OR_DEV_BLOG: "Roadmaps, dev blogs, previews of updates that are not out "
    "yet, community updates.",
    Category.OTHER: "Anything else: maintenance notices, known issues, trailers, awards, hiring.",
    PatchSize.SMALL: "A hotfix or a short list of fixes.",
    PatchSize.MEDIUM: "A regular update with several changes.",
    PatchSize.LARGE: "A major update, a new season or an expansion.",
    ChangeType.BALANCE: "Numbers that change how strong something is: weapons, characters, "
    "economy.",
    ChangeType.CONTENT: "New maps, modes, items, characters, quests or story.",
    ChangeType.FIX: "Bug and crash fixes.",
    ChangeType.PERFORMANCE: "Frame rate, memory, loading, server or network performance.",
    ChangeType.MONETIZATION: "Store, prices, battle pass, currencies, paid items.",
    ChangeType.UI: "Interface, menus, settings, controls and quality-of-life changes.",
    BalanceDirection.BUFFS: "Mostly makes things stronger.",
    BalanceDirection.NERFS: "Mostly makes things weaker.",
    BalanceDirection.MIXED: "Both, with no clear side.",
}


class AnnouncementLabel(BaseModel):
    category: Category
    size: PatchSize | None = None
    change_types: list[ChangeType] = []
    balance_direction: BalanceDirection | None = None

    @model_validator(mode="after")
    def patch_details_need_a_patch(self) -> Self:
        details = self.size or self.change_types or self.balance_direction
        if self.category is not Category.PATCH and details:
            raise ValueError("size, change types and balance direction only apply to patches")
        if self.category is Category.PATCH and self.size is None:
            raise ValueError("a patch needs a size")
        if self.balance_direction and ChangeType.BALANCE not in self.change_types:
            raise ValueError("a balance direction needs a balance change")
        return self
