import hashlib
import json
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ValidationError

from pop_patch.annotations import (
    DEFINITIONS,
    AnnouncementLabel,
    BalanceDirection,
    Category,
    ChangeType,
    PatchSize,
)

PROMPT_VERSION = "v1"
MAX_CHARS = 20_000
NOT_A_PATCH = "not_a_patch"
NO_BALANCE = "no_balance_changes"
BATCH_DISCOUNT = 0.5


@dataclass(frozen=True)
class ModelSpec:
    model_id: str
    input_price: float
    output_price: float
    max_tokens: int
    thinking: dict | None
    expected_output_tokens: int


MODELS = {
    "haiku": ModelSpec("claude-haiku-5-5", 0.10, 0.50, 1024, {"type": "disabled"}, 120),
    "sonnet": ModelSpec("claude-sonnet-5-5", 2.00, 10.00, 1024, {"type": "between_tools"}, 120),
    "opus": ModelSpec("claude-opus-5-5", 4.00, 20.00, 4096, None, 600),
}


def _bullets(options: list) -> str:
    return "\n".join(f"- {option.value}: {DEFINITIONS[option]}" for option in options)


SYSTEM_PROMPT = f"""You label announcements that game studios post on Steam.

category, pick one:
{_bullets(list(Category))}

For a patch, also give:
size:
{_bullets(list(PatchSize))}
change_types, every type the post contains:
{_bullets(list(ChangeType))}
balance_direction, when change_types includes balance:
{_bullets(list(BalanceDirection))}

For anything that is not a patch, answer size "{NOT_A_PATCH}", an empty change_types list and \
balance_direction "{NO_BALANCE}". Use "{NO_BALANCE}" as well for a patch without balance changes.

evidence: one short sentence, under 25 words, naming what in the post decided the category.

Judge only what this post says. A post announcing an update that is not out yet is \
roadmap_or_dev_blog, not patch."""

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "evidence": {"type": "string"},
        "category": {"type": "string", "enum": [option.value for option in Category]},
        "size": {"type": "string", "enum": [option.value for option in PatchSize] + [NOT_A_PATCH]},
        "change_types": {
            "type": "array",
            "items": {"type": "string", "enum": [option.value for option in ChangeType]},
        },
        "balance_direction": {
            "type": "string",
            "enum": [option.value for option in BalanceDirection] + [NO_BALANCE],
        },
    },
    "required": ["evidence", "category", "size", "change_types", "balance_direction"],
    "additionalProperties": False,
}


class ModelAnswer(BaseModel):
    evidence: str
    category: Category
    size: Literal["small", "medium", "large", "not_a_patch"]
    change_types: list[ChangeType]
    balance_direction: Literal["buffs", "nerfs", "mixed", "no_balance_changes"]


@dataclass(frozen=True)
class Announcement:
    gid: str
    game: str
    title: str
    text: str

    @property
    def prompt_text(self) -> str:
        return self.text[:MAX_CHARS]

    @property
    def truncated(self) -> bool:
        return len(self.text) > MAX_CHARS

    @property
    def text_hash(self) -> str:
        return hashlib.sha256(f"{self.title}\n{self.text}".encode()).hexdigest()[:16]


def user_message(announcement: Announcement) -> str:
    return f"Game: {announcement.game}\nTitle: {announcement.title}\n\n{announcement.prompt_text}"


def request_params(spec: ModelSpec, announcement: Announcement) -> dict:
    params: dict = {
        "model": spec.model_id,
        "max_tokens": spec.max_tokens,
        "system": SYSTEM_PROMPT,
        "messages": [{"role": "user", "content": user_message(announcement)}],
        "output_config": {
            "effort": "low",
            "format": {"type": "json_schema", "schema": ANSWER_SCHEMA},
        },
    }
    if spec.thinking is not None:
        params["thinking"] = spec.thinking
    return params


def parse_answer(text: str) -> tuple[AnnouncementLabel, str]:
    answer = ModelAnswer.model_validate(json.loads(text))
    if answer.category is not Category.PATCH:
        return AnnouncementLabel(category=answer.category), answer.evidence
    direction = None if answer.balance_direction == NO_BALANCE else answer.balance_direction
    if ChangeType.BALANCE not in answer.change_types:
        direction = None
    size = None if answer.size == NOT_A_PATCH else answer.size
    label = AnnouncementLabel(
        category=answer.category,
        size=size,
        change_types=list(dict.fromkeys(answer.change_types)),
        balance_direction=direction,
    )
    return label, answer.evidence


def safe_parse(text: str) -> tuple[AnnouncementLabel | None, str, str | None]:
    try:
        label, evidence = parse_answer(text)
    except (ValueError, ValidationError) as error:
        return None, "", f"unusable answer: {error}"
    return label, evidence, None


def estimate_tokens(announcement: Announcement) -> int:
    return (len(SYSTEM_PROMPT) + len(user_message(announcement))) // 4 + 300


def estimate_cost(spec: ModelSpec, announcements: list[Announcement], batch: bool = True) -> float:
    input_tokens = sum(estimate_tokens(announcement) for announcement in announcements)
    output_tokens = spec.expected_output_tokens * len(announcements)
    cost = (input_tokens * spec.input_price + output_tokens * spec.output_price) / 1_000_000
    return cost * (BATCH_DISCOUNT if batch else 1)


def usage_cost(spec: ModelSpec, input_tokens: int, output_tokens: int, batch: bool = True) -> float:
    cost = (input_tokens * spec.input_price + output_tokens * spec.output_price) / 1_000_000
    return cost * (BATCH_DISCOUNT if batch else 1)
