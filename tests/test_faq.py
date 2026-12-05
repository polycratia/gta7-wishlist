import argparse
import re
from pathlib import Path

from gta7_wishlist import board, cli, load_all
from gta7_wishlist.faq import FAQ_FILE, TOP_COUNT, render_faq
from gta7_wishlist.tally import Report, Standing

ROOT = Path(__file__).resolve().parent.parent
PROPOSALS = ROOT / "proposals"
WISHLISTS = ROOT / "wishlists"
CONTRIBUTING = ROOT / "CONTRIBUTING.md"

NAMED_COMMAND = re.compile(r"\bgta7 ([a-z][a-z0-9-]*)")


def _implemented_commands() -> set[str]:
    return {
        name
        for action in cli._build_parser()._actions
        if isinstance(action, argparse._SubParsersAction)
        for name in action.choices
    }


def _standing(position: int) -> Standing:
    return Standing(
        id=f"wish-{position}",
        title=f"Wish {position}",
        category="world",
        rank=position,
        points=26 - position,
        picks=1,
        first_places=1 if position == 1 else 0,
    )


def test_committed_faq_matches_render():
    proposals = load_all(PROPOSALS)
    result = board.tally_board(WISHLISTS, proposals)

    assert (ROOT / FAQ_FILE).read_text(encoding="utf-8") == render_faq(
        proposals, result
    )


def test_fixed_answers_are_in_the_document():
    text = render_faq(load_all(PROPOSALS), Report())

    assert "## Is GTA 7 announced?" in text
    assert "No next Grand Theft Auto game has been announced" in text
    assert "## Does a wish get removed when GTA 6 is patched?" in text
    assert "No ballots yet." in text


def test_top_wishes_come_from_the_tally():
    standings = tuple(_standing(position) for position in range(1, 8))

    text = render_faq((), Report(standings=standings, counted=("someone",)))

    assert "No ballots yet." not in text
    assert "`wish-5`" in text
    assert "`wish-6`" not in text
    assert text.count("**Wish ") == TOP_COUNT


def test_contributing_names_only_commands_the_cli_implements():
    named = set(NAMED_COMMAND.findall(CONTRIBUTING.read_text(encoding="utf-8")))

    assert named
    assert named <= _implemented_commands()
