from pop_patch.annotations import AnnouncementLabel
from pop_patch.labeling import display_text, parse_label, read_label_rows, save_label


def test_saved_labels_round_trip_in_sample_order(tmp_path):
    path = tmp_path / "labels.csv"
    order = ["b", "a"]
    patch = AnnouncementLabel(category="patch", size="large", change_types=["content", "ui"])

    save_label(path, "a", AnnouncementLabel(category="other"), order)
    save_label(path, "b", patch, order)
    save_label(path, "a", AnnouncementLabel(category="roadmap_or_dev_blog"), order)

    rows = read_label_rows(path)
    assert list(rows) == ["b", "a"]
    assert parse_label(rows["b"]) == patch
    assert parse_label(rows["a"]).category == "roadmap_or_dev_blog"


def test_display_text_keeps_structure_and_drops_embeds():
    contents = (
        "[h1]Balance[/h1][list][*]Railgun damage down[*]Shotgun up[/list]"
        '[img src="{STEAM_CLAN_IMAGE}/a.png"][/img][p]See you soon[/p]'
    )

    assert display_text(contents) == (
        "Balance\n\n- Railgun damage down\n- Shotgun up\n\nSee you soon"
    )
