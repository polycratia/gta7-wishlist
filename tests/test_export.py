import json
from pathlib import Path

from gta7_wishlist import Report, Standing, load_all, load_updates, tally_board
from gta7_wishlist.export import (
    JSON_FILE,
    LLMS_FILE,
    PROPOSAL_KEYS,
    export_json,
    export_llms_txt,
    render_json,
)

ROOT = Path(__file__).resolve().parent.parent

TYPES = {
    "id": str,
    "title": str,
    "category": str,
    "status": str,
    "problem": str,
    "proposal": str,
    "evidence": list,
    "picks": int,
    "points": int,
}

MULTILINE = '''id = "radio-under-cutscenes"
title = "Keep the radio playing under cutscenes"
category = "world"
status = "open"
proposal = "Keep the current station playing under cutscenes, so a song is never lost."
problem = """
The radio cuts out in GTA 6
whenever a cutscene begins.
The song then restarts from the top.
"""

[[evidence]]
url = "https://www.rockstargames.com/gta-vi"
checked_on = "2026-11-20"
'''

UPDATE = '''id = "gta6-1-02"
version = "1.02"
released_on = "2026-12-10"
summary = "Adds mission replay to the pause menu for finished story missions."

[[evidence]]
url = "https://www.rockstargames.com/newswire/article/gta-vi-title-update"
checked_on = "2026-12-11"
'''


def addressed_proposal(proposal_id, update_id):
    return (
        f'id = "{proposal_id}"\n'
        f'title = "Wish about {proposal_id}"\n'
        'category = "missions"\n'
        'status = "addressed"\n'
        'problem = "GTA 6 ships without a mission replay option, so a mission '
        'cannot be repeated."\n'
        'proposal = "Add a mission replay menu so a finished mission can be '
        'restarted."\n'
        f'addressed_by = "{update_id}"\n'
        "\n"
        "[[evidence]]\n"
        'url = "https://www.rockstargames.com/gta-vi"\n'
        'checked_on = "2026-11-22"\n'
    )


def generated():
    proposals = load_all(ROOT / "proposals")
    document = export_json(
        proposals,
        tally_board(ROOT / "wishlists", proposals),
        load_updates(ROOT / "updates"),
    )
    return render_json(document), export_llms_txt(proposals)


def test_the_committed_feed_and_index_match_the_generated_ones():
    feed, index = generated()

    assert (ROOT / JSON_FILE).read_text(encoding="utf-8") == feed
    assert (ROOT / LLMS_FILE).read_text(encoding="utf-8") == index


def test_the_same_inputs_give_the_same_bytes():
    assert generated() == generated()


def test_the_feed_holds_the_documented_keys_and_types():
    document = json.loads((ROOT / JSON_FILE).read_text(encoding="utf-8"))

    assert list(document) == ["schema", "generated_from", "proposals"]
    assert document["schema"] == 1
    assert list(document["generated_from"]) == ["proposals", "ballots"]
    assert isinstance(document["generated_from"]["proposals"], int)
    assert isinstance(document["generated_from"]["ballots"], int)
    assert isinstance(document["proposals"], list)
    assert len(document["proposals"]) == document["generated_from"]["proposals"]

    for row in document["proposals"]:
        assert list(row) == list(PROPOSAL_KEYS)
        for key, kind in TYPES.items():
            assert isinstance(row[key], kind), key
        assert row["rank"] is None or isinstance(row["rank"], int)
        assert row["addressed_by"] is None or isinstance(row["addressed_by"], str)
        for item in row["evidence"]:
            assert list(item) == ["url", "checked_on"]
            assert item["url"].startswith("https://")


def test_rows_follow_the_rank_then_the_id():
    proposals = load_all(ROOT / "proposals")
    result = Report(
        standings=(
            Standing(
                id="pc-at-launch",
                title="Announce the PC date together with the console date",
                category="platforms",
                rank=1,
                points=25,
                picks=1,
                first_places=1,
            ),
            Standing(
                id="mission-replay",
                title="Ship mission replay and chapter select on day one",
                category="missions",
                rank=2,
                points=24,
                picks=1,
                first_places=0,
            ),
        )
    )

    rows = export_json(proposals, result)["proposals"]

    assert [row["id"] for row in rows] == [
        "pc-at-launch",
        "mission-replay",
        "cheats-before-credits",
    ]
    assert rows[0]["points"] == 25
    assert rows[-1]["rank"] is None
    assert rows[-1]["points"] == 0


def test_a_newline_in_a_wish_becomes_one_line(tmp_path):
    proposals = tmp_path / "proposals"
    proposals.mkdir()
    (proposals / "radio-under-cutscenes.toml").write_text(MULTILINE, encoding="utf-8")
    listed = load_all(proposals)

    index = export_llms_txt(listed)
    row = export_json(listed, Report())["proposals"][0]

    assert [line for line in index.splitlines() if line.startswith("- [")] == [
        "- [Keep the radio playing under cutscenes]"
        "(proposals/radio-under-cutscenes.toml): "
        "The radio cuts out in GTA 6 whenever a cutscene begins."
    ]
    assert "\n" not in row["problem"]
    assert row["problem"].endswith("The song then restarts from the top.")


def test_addressed_by_names_only_a_recorded_update(tmp_path):
    proposals = tmp_path / "proposals"
    updates = tmp_path / "updates"
    proposals.mkdir()
    updates.mkdir()
    (updates / "gta6-1-02.toml").write_text(UPDATE, encoding="utf-8")
    (proposals / "mission-replay.toml").write_text(
        addressed_proposal("mission-replay", "gta6-1-02"), encoding="utf-8"
    )
    (proposals / "flying-cars.toml").write_text(
        addressed_proposal("flying-cars", "gta6-9-99"), encoding="utf-8"
    )

    document = export_json(load_all(proposals), Report(), load_updates(updates))
    rows = {row["id"]: row for row in document["proposals"]}

    assert rows["mission-replay"]["addressed_by"] == "gta6-1-02"
    assert rows["flying-cars"]["addressed_by"] is None


def test_the_index_groups_the_wishes_by_category():
    index = export_llms_txt(load_all(ROOT / "proposals"))

    headings = [line for line in index.splitlines() if line.startswith("## ")]

    assert headings == ["## missions", "## platforms", "## progression"]
    assert "not affiliated with or endorsed by Rockstar Games" in index
