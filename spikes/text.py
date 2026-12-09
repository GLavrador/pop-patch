import re

IMAGE = re.compile(r"\[img[^\]]*\].*?\[/img\]", re.S | re.I)
VIDEO = re.compile(r"\[previewyoutube[^\]]*\].*?\[/previewyoutube\]", re.S | re.I)
CLAN_IMAGE = re.compile(r"\{STEAM_CLAN_IMAGE\}\S*")
BBCODE = re.compile(r"\[/?[a-z0-9*]+(?:[= ][^\]]*)?\]", re.I)
HTML = re.compile(r"<[^>]+>")
SPACE = re.compile(r"\s+")
PATCH_TITLE = re.compile(
    r"\b(?:patch|hotfix|hot-fix|update|changelog|release notes|fixes|bug ?fix(?:es)?)\b"
    r"|\bv?\d+\.\d+(?:\.\d+)*[a-z]?\b",
    re.I,
)


def clean_text(text: str) -> str:
    for pattern in (IMAGE, VIDEO, CLAN_IMAGE):
        text = pattern.sub(" ", text)
    text = HTML.sub(" ", BBCODE.sub(" ", text))
    return SPACE.sub(" ", text).strip()


def looks_like_patch(title: str, tags: list[str]) -> bool:
    return "patchnotes" in tags or bool(PATCH_TITLE.search(title))
