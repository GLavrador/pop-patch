from pathlib import Path

import pyarrow.parquet as pq
import streamlit as st
from pydantic import ValidationError

from pop_patch.annotations import (
    DEFINITIONS,
    AnnouncementLabel,
    BalanceDirection,
    Category,
    ChangeType,
    PatchSize,
)
from pop_patch.labeling import display_text, load_sample, parse_label, read_label_rows, save_label

SAMPLE = Path("eval/sample.csv")
LABELS = Path("eval/labels.csv")
TEXTS = Path("data/labels/texts.parquet")


@st.cache_data
def load_texts() -> dict[str, str]:
    table = pq.read_table(TEXTS)
    return dict(zip(table["gid"].to_pylist(), table["contents"].to_pylist(), strict=True))


def readable(name: str) -> str:
    return name.replace("_", " ").capitalize()


def choice(label: str, options: list, current, key: str):
    index = options.index(current) if current in options else None
    return st.radio(
        label,
        options,
        index=index,
        format_func=readable,
        captions=[DEFINITIONS[option] for option in options],
        key=key,
    )


def go_to(position: int) -> None:
    st.session_state.position = position
    st.rerun()


st.set_page_config(page_title="pop-patch labeling", layout="wide")
sample = load_sample(SAMPLE)
rows = read_label_rows(LABELS)
order = [item.gid for item in sample]
unlabeled = [index for index, item in enumerate(sample) if item.gid not in rows]
if "position" not in st.session_state:
    st.session_state.position = unlabeled[0] if unlabeled else 0

done = len(sample) - len(unlabeled)
st.progress(done / len(sample), text=f"{done} of {len(sample)} labeled")
position = st.session_state.position
item = sample[position]
current = parse_label(rows[item.gid]) if item.gid in rows else None

text_column, form_column = st.columns([3, 2], gap="large")
with text_column:
    st.subheader(item.title)
    st.caption(f"{item.game} · {item.published_day} · {position + 1} of {len(sample)}")
    with st.container(height=640):
        st.text(display_text(load_texts().get(item.gid, "")) or "No text")

with form_column:
    category = choice("Category", list(Category), current and current.category, f"c-{item.gid}")
    size, change_types, direction = None, [], None
    if category is Category.PATCH:
        size = choice("Size", list(PatchSize), current and current.size, f"s-{item.gid}")
        change_types = st.multiselect(
            "Change types",
            list(ChangeType),
            default=current.change_types if current else [],
            format_func=readable,
            help="  \n".join(f"**{readable(kind)}**: {DEFINITIONS[kind]}" for kind in ChangeType),
            key=f"t-{item.gid}",
        )
        if ChangeType.BALANCE in change_types:
            direction = choice(
                "Balance direction",
                list(BalanceDirection),
                current and current.balance_direction,
                f"d-{item.gid}",
            )
    if st.button("Save and go to the next unlabeled", type="primary", disabled=category is None):
        try:
            label = AnnouncementLabel(
                category=category,
                size=size,
                change_types=change_types,
                balance_direction=direction,
            )
        except ValidationError as error:
            st.error(error.errors()[0]["msg"].removeprefix("Value error, ").capitalize())
        else:
            save_label(LABELS, item.gid, label, order)
            remaining = [index for index in unlabeled if index != position]
            go_to(remaining[0] if remaining else position)
    previous_column, next_column = st.columns(2)
    if previous_column.button("Previous", disabled=position == 0, width="stretch"):
        go_to(position - 1)
    if next_column.button("Next", disabled=position == len(sample) - 1, width="stretch"):
        go_to(position + 1)
