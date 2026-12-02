import io
from pathlib import Path

from gta7_wishlist import EchoModel, load_all, load_updates, tally_board
from gta7_wishlist.cli import main
from gta7_wishlist.digest import (
    DIGEST_FILE,
    digest,
    introduction_text,
    render_digest_markdown,
    summarize,
)

ROOT = Path(__file__).resolve().parent.parent
PROPOSALS_DIR = ROOT / "proposals"
WISHLISTS_DIR = ROOT / "wishlists"
UPDATES_DIR = ROOT / "updates"

CHECKED = (
    'Players filed 3 wishes and all 3 of them are still open. The list is led '
    'by "Ship mission replay and chapter select on day one". No GTA 6 title '
    "update has addressed any of them yet."
)
INVENTED_NUMBER = (
    "Players filed 41 wishes for the next game. Most of them are still open. "
    "Nothing has been addressed yet."
)
UNKNOWN_WISH = (
    'Players filed 3 wishes for the next game. The loudest one is "Bring back '
    'the stunt plane". Nothing has been addressed yet.'
)


def shipped():
    proposals = load_all(PROPOSALS_DIR)
    return digest(
        proposals,
        tally_board(WISHLISTS_DIR, proposals),
        load_updates(UPDATES_DIR),
    )


def run(*argv):
    out = io.StringIO()
    code = main(
        [
            "--dir",
            str(PROPOSALS_DIR),
            *argv,
            "--wishlists",
            str(WISHLISTS_DIR),
            "--updates",
            str(UPDATES_DIR),
        ],
        out=out,
    )
    return code, out.getvalue()


def test_the_digest_counts_the_shipped_wishes():
    result = shipped()

    assert result.total == 3
    assert (result.open_count, result.addressed_count, result.declined_count) == (
        3,
        0,
        0,
    )
    assert [row.id for row in result.top] == [
        "cheats-before-credits",
        "mission-replay",
        "pc-at-launch",
    ]
    assert [name for name, _ in result.per_category] == [
        "missions",
        "platforms",
        "progression",
    ]
    assert "world" in result.empty_categories
    assert result.addressed == ()


def test_the_shipped_digest_is_stable_byte_for_byte():
    committed = (ROOT / DIGEST_FILE).read_text(encoding="utf-8")

    assert render_digest_markdown(shipped()) == committed
    assert render_digest_markdown(shipped()) == render_digest_markdown(shipped())


def test_an_introduction_with_an_invented_number_is_rejected():
    result = shipped()

    summary = summarize(result, EchoModel(INVENTED_NUMBER))

    assert not summary.accepted
    assert "41" in summary.reason
    assert summary.text == introduction_text(result)


def test_an_introduction_naming_an_unknown_proposal_is_rejected():
    result = shipped()

    summary = summarize(result, EchoModel(UNKNOWN_WISH))

    assert not summary.accepted
    assert "stunt plane" in summary.reason
    assert summary.text == introduction_text(result)


def test_a_checked_introduction_is_used():
    result = shipped()
    model = EchoModel(CHECKED)

    summary = summarize(result, model)

    assert summary.accepted
    assert summary.reason == ""
    assert summary.text == CHECKED
    assert CHECKED in render_digest_markdown(result, summary.text)
    assert "WISHLIST-DIGEST" in model.prompts[0]


def test_digest_prints_the_committed_report():
    code, output = run("digest")

    assert code == 0
    assert output == (ROOT / DIGEST_FILE).read_text(encoding="utf-8")


def test_digest_write_writes_the_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    code, output = run("digest", "--write")

    assert code == 0
    assert DIGEST_FILE in output
    assert (tmp_path / DIGEST_FILE).read_text(encoding="utf-8") == (
        ROOT / DIGEST_FILE
    ).read_text(encoding="utf-8")
