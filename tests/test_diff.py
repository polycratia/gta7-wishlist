from pathlib import Path

from gta7_wishlist import (
    Evidence,
    Proposal,
    Report,
    Update,
    diff_feeds,
    export_json,
    load_all,
    load_feed,
    load_updates,
    render_diff,
    render_json,
    tally_board,
)
from gta7_wishlist.diff import NOTHING

ROOT = Path(__file__).resolve().parent.parent

UPDATE = Update(
    id="gta6-1-02",
    version="1.02",
    released_on="2026-12-10",
    summary="Adds mission replay to the pause menu for finished story missions.",
)


def _proposal(wish_id: str, **changes) -> Proposal:
    values = {
        "id": wish_id,
        "title": f"Title for {wish_id}",
        "category": "world",
        "problem": "What GTA 6 does today, written out at the documented length.",
        "proposal": "What the next game could do instead, at the same length.",
        "status": "open",
        "evidence": (Evidence(url="https://example.com/a", checked_on="2026-11-22"),),
    }
    values.update(changes)
    return Proposal(**values)


def _feed(*proposals: Proposal, updates=()) -> dict:
    return export_json(proposals, Report(), updates)


def test_the_same_feed_holds_no_change():
    feed = _feed(_proposal("one"), _proposal("two"))

    diff = diff_feeds(feed, feed)

    assert diff.empty
    assert diff.unchanged == 2
    assert diff.wishes == 0


def test_added_and_removed_wishes_are_listed():
    diff = diff_feeds(_feed(_proposal("one")), _feed(_proposal("two")))

    assert [row.id for row in diff.added] == ["two"]
    assert [row.id for row in diff.removed] == ["one"]
    assert diff.unchanged == 0


def test_a_status_and_the_update_behind_it_move():
    old = _feed(_proposal("one"))
    new = _feed(
        _proposal("one", status="addressed", addressed_by="gta6-1-02"),
        updates=(UPDATE,),
    )

    diff = diff_feeds(old, new)
    moved = {row.field: (row.before, row.after) for row in diff.changed}

    assert moved["status"] == ("open", "addressed")
    assert moved["addressed_by"] == ("none", "gta6-1-02")
    assert diff.wishes == 1
    assert diff.unchanged == 0


def test_edited_body_text_is_reported_once():
    old = _feed(_proposal("one"))
    new = _feed(
        _proposal(
            "one",
            problem="Something else entirely, long enough to read as a problem.",
            proposal="And something else again, long enough to read as a wish.",
        )
    )

    assert [(row.field, row.after) for row in diff_feeds(old, new).changed] == [
        ("text", "edited")
    ]


def test_evidence_urls_move_but_a_recheck_does_not():
    old = _feed(_proposal("one"))
    rechecked = _feed(
        _proposal(
            "one",
            evidence=(Evidence(url="https://example.com/a", checked_on="2026-12-19"),),
        )
    )
    swapped = _feed(
        _proposal(
            "one",
            evidence=(Evidence(url="https://example.com/b", checked_on="2026-11-22"),),
        )
    )

    assert diff_feeds(old, rechecked).empty

    changed = diff_feeds(old, swapped).changed
    assert [row.field for row in changed] == ["evidence"]
    assert changed[0].before == "https://example.com/a"
    assert changed[0].after == "https://example.com/b"


def test_render_says_when_nothing_changed():
    feed = _feed(_proposal("one"))

    text = render_diff(diff_feeds(feed, feed))

    assert NOTHING in text
    assert "### Changed" not in text


def test_render_names_every_section():
    old = _feed(_proposal("one"), _proposal("two"))
    new = _feed(_proposal("two", status="declined"), _proposal("three"))

    text = render_diff(diff_feeds(old, new))

    assert "### Added" in text
    assert "- **Title for three** (world, open) - `three`" in text
    assert "### Removed" in text
    assert "- **Title for one** (world, open) - `one`" in text
    assert "### Changed" in text
    assert "  - status: open -> declined" in text


def test_load_feed_reads_a_written_document(tmp_path):
    document = _feed(_proposal("one"))
    path = tmp_path / "wishlist.json"
    path.write_text(render_json(document), encoding="utf-8")

    assert diff_feeds(load_feed(path), document).empty


def test_committed_feed_matches_a_fresh_export():
    proposals = load_all(ROOT / "proposals")
    document = export_json(
        proposals,
        tally_board(ROOT / "wishlists", proposals),
        load_updates(ROOT / "updates"),
    )

    assert diff_feeds(load_feed(ROOT / "data" / "wishlist.json"), document).empty
