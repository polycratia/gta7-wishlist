"""The questions this wishlist gets asked, answered from the files it holds.

docs/faq.md is generated: render_faq(proposals, tally_result) writes it and the
tests compare the committed copy against that function byte for byte, so an
answer cannot drift away from the data behind it. The answers that are not
counted from the files are fixed text, kept here instead of in the document.
"""

from __future__ import annotations

from collections.abc import Iterable

from gta7_wishlist.model import Proposal
from gta7_wishlist.tally import Report, Standing

FAQ_FILE = "docs/faq.md"
TOP_COUNT = 5

TITLE = "# GTA 7 wishlist FAQ"
REGENERATE = (
    "Generated from the files in this repository by `render_faq(proposals, "
    "tally_result)`."
)

ANNOUNCED_HEADING = "## Is GTA 7 announced?"
ANNOUNCED = (
    "No. No next Grand Theft Auto game has been announced, and nothing here is",
    "a prediction that one is coming. This is a wishlist: it records what GTA 6",
    "does today and what players would like the next game to do instead.",
)

WANTED_HEADING = "## What do players want most?"
NO_BALLOTS = "No ballots yet."
WANTED_EMPTY = (
    "The order comes from the ballots in `wishlists/`, and none has been merged",
    "yet, so there is nothing to rank. Send one and this answer changes.",
)
WANTED_NOTE = (
    "That is a poll of the people who sent a ballot, not a measurement of what",
    "every GTA 6 player wants.",
)

VOTE_HEADING = "## How do I vote?"
VOTE = (
    "Build your own ranked list from the shared one and send it in as a ballot.",
    "`gta7 pick <id>` adds a wish, `gta7 move <id> <rank>` reorders your picks",
    "and `gta7 drop <id>` removes one. Then open a pull request that adds the",
    "file as `wishlists/<your-handle>.toml`, one file per handle, and regenerate",
    "the leaderboard with `gta7 board --write` in the same pull request. Ranks",
    "run 1..n with no gaps, a ballot holds at most 25 picks, and rank 1 is worth",
    "the most points.",
)

PATCHED_HEADING = "## Does a wish get removed when GTA 6 is patched?"
PATCHED = (
    "No. The wish stays in `proposals/`, its status becomes `addressed`, and",
    "`addressed_by` names the file in `updates/` that records the GTA 6 title",
    "update that fixed it. `gta7 status` lists it under Addressed instead of",
    "Still open, so the list keeps what changed and when it changed.",
)


def render_faq(proposals: Iterable[Proposal], tally_result: Report) -> str:
    """Render the FAQ: the fixed answers, and the order the ballots produced."""
    listed = list(proposals)
    ranked = tally_result.standings[:TOP_COUNT]

    lines = [TITLE, "", _built_from(len(listed), len(tally_result.counted)), ""]
    lines += [ANNOUNCED_HEADING, "", *ANNOUNCED, ""]

    lines += [WANTED_HEADING, ""]
    if not tally_result.counted or not ranked:
        lines += [NO_BALLOTS, "", *WANTED_EMPTY, ""]
    else:
        lines += [_row(row) for row in ranked]
        lines += ["", *WANTED_NOTE, ""]

    lines += [VOTE_HEADING, "", *VOTE, ""]
    lines += [PATCHED_HEADING, "", *PATCHED, ""]
    return "\n".join([*lines, REGENERATE]) + "\n"


def _built_from(wishes: int, ballots: int) -> str:
    return (
        f"Built from {_count(wishes, 'wish', 'wishes')} in `proposals/` and "
        f"{_count(ballots, 'counted ballot', 'counted ballots')} in `wishlists/`."
    )


def _row(row: Standing) -> str:
    return (
        f"{row.rank}. **{row.title}** - {_count(row.points, 'point', 'points')} "
        f"from {_count(row.picks, 'ballot', 'ballots')} (`{row.id}`)"
    )


def _count(number: int, single: str, plural: str) -> str:
    return f"{number} {single if number == 1 else plural}"
