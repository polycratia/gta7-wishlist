"""How old the evidence behind each open wish is.

Every wish describes what GTA 6 does today, and "today" moves: a behaviour
nobody has looked at in half a year is a claim, not a record. review(proposals)
reads the newest checked_on date on each open wish and splits the list into the
ones still inside the window and the ones waiting for another look, with the
urls to open.

Addressed and declined wishes are left out: an addressed wish is recorded
against a file in updates/, and a declined one is closed, so neither is waiting
on another look at the game.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from gta7_wishlist.model import Evidence, Proposal, as_date

DEFAULT_MAX_AGE = 180
OPEN = "open"


@dataclass(frozen=True)
class Checked:
    id: str
    title: str
    category: str
    checked_on: str
    age: int
    urls: tuple[str, ...] = ()


@dataclass(frozen=True)
class FreshnessReport:
    stale: tuple[Checked, ...] = ()
    fresh: tuple[Checked, ...] = ()
    undated: tuple[Checked, ...] = ()
    settled: int = 0
    max_age: int = DEFAULT_MAX_AGE


def review(
    proposals: Iterable[Proposal],
    max_age: int = DEFAULT_MAX_AGE,
    today: date | None = None,
) -> FreshnessReport:
    """Split the open wishes into fresh evidence, stale evidence and no date at all."""
    now = today or date.today()
    window = max(int(max_age), 0)

    stale: list[Checked] = []
    fresh: list[Checked] = []
    undated: list[Checked] = []
    settled = 0

    for proposal in proposals:
        if _text(proposal.status) != OPEN:
            settled += 1
            continue

        row = _checked(proposal, now)
        if not row.checked_on:
            undated.append(row)
        elif row.age > window:
            stale.append(row)
        else:
            fresh.append(row)

    stale.sort(key=lambda row: (-row.age, row.id))
    fresh.sort(key=lambda row: (-row.age, row.id))
    undated.sort(key=lambda row: row.id)

    return FreshnessReport(
        stale=tuple(stale),
        fresh=tuple(fresh),
        undated=tuple(undated),
        settled=settled,
        max_age=window,
    )


def _checked(proposal: Proposal, now: date) -> Checked:
    newest = _newest(proposal.evidence)
    return Checked(
        id=_text(proposal.id),
        title=_text(proposal.title),
        category=_text(proposal.category),
        checked_on=newest.isoformat() if newest is not None else "",
        age=max((now - newest).days, 0) if newest is not None else 0,
        urls=tuple(_text(item.url) for item in proposal.evidence if _text(item.url)),
    )


def _newest(evidence: Iterable[Evidence]) -> date | None:
    dates = [
        moment
        for moment in (as_date(item.checked_on) for item in evidence)
        if moment is not None
    ]
    return max(dates) if dates else None


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""
