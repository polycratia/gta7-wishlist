import io
from pathlib import Path

from gta7_wishlist.cli import main

PROPOSALS_DIR = Path(__file__).resolve().parent.parent / "proposals"


def run(*argv, directory=PROPOSALS_DIR):
    out = io.StringIO()
    code = main(["--dir", str(directory), *argv], out=out)
    return code, out.getvalue()


def write(directory, wish_id, tags):
    body = (
        f'id = "{wish_id}"\n'
        'title = "A wish written to exercise the tag report"\n'
        'category = "missions"\n'
        'status = "open"\n'
        'problem = "What GTA 6 does today, written out at some length here."\n'
        'proposal = "What the next game could do instead, at some length too."\n'
        f"tags = {tags}\n"
    )
    (directory / f"{wish_id}.toml").write_text(body, encoding="utf-8")


def test_tags_counts_every_tag_with_the_wishes_behind_it():
    code, output = run("tags")
    lines = output.splitlines()

    assert code == 0
    assert lines[0] == "3 wishes read, 8 tags in use, 0 with no tag"
    assert "  chapter-select  1 wish  missions" in lines
    assert "      mission-replay" in lines


def test_tags_warns_about_two_spellings_of_one_tag(tmp_path):
    write(tmp_path, "replay-one", '["chapter-select"]')
    write(tmp_path, "replay-two", '["Chapter_Select"]')

    code, output = run("tags", directory=tmp_path)

    assert code == 0
    assert "warning:" in output
    assert "'Chapter_Select'" in output
    assert "'chapter-select'" in output


def test_tags_lists_a_wish_with_no_tag_apart(tmp_path):
    write(tmp_path, "no-tag-at-all", "[]")

    code, output = run("tags", directory=tmp_path)
    lines = output.splitlines()

    assert code == 0
    assert lines[0] == "1 wish read, 0 tags in use, 1 with no tag"
    assert "Wishes with no tag" in lines
    assert "  no-tag-at-all" in lines


def test_list_filters_by_tag_in_any_spelling():
    code, output = run("list", "--tag", "Mission")
    lines = output.strip().splitlines()

    assert code == 0
    assert len(lines) == 1
    assert lines[0].startswith("mission-replay")


def test_list_with_a_tag_nobody_carries_matches_nothing():
    code, output = run("list", "--tag", "helicopter")

    assert code == 0
    assert output.strip() == "no proposal matches"


def test_list_refuses_an_empty_tag():
    code, output = run("list", "--tag", "   ")

    assert code == 2
    assert "empty" in output
