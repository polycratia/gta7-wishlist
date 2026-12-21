"""Which open wishes a GTA 6 title update may have addressed.

A wish only becomes addressed once somebody reads a patch note next to the wish
text and writes addressed_by by hand. That reading is quick with three wishes on
the list and slow with three hundred, so match_update() scores the summary of an
update against the open wishes with the same local text score that backs
gta7 similar, and the files worth opening come first.

The score is a reading order, never a decision: it says two texts use the same
words, not that the patch covers the wish, so nothing here writes a status.
Wishes that already point at the update are listed apart from the candidates, so
a second pass over an update does not suggest again what was recorded last time.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from gta7_wishlist.model import Proposal, Update
from gta7_wishlist.triage import local_candidates
from gta7_wishlist.watch import released_on

OPEN = "open"
DEFAULT_LIMIT = 5


@dataclass(frozen=True)
class UpdateMatch:
    id: str
    title: str
    category: str
    status: str
    score: float


@dataclass(frozen=True)
class UpdateReport:
    update_id: str
    version: str
    released_on: str
    summary: str
    candidates: tuple[UpdateMatch, ...] = ()
    already: tuple[UpdateMatch, ...] = ()


def match_update(
    update: Update,
    proposals: Iterable[Proposal],
    limit: int | None = DEFAULT_LIMIT,
) -> UpdateReport:
    """Score the summary of one update against the open wishes, closest first."""
    recorded = _text(update.id)
    wanted: dict[str, Proposal] = {}
    for proposal in proposals:
        if _text(proposal.status) == OPEN or _points_at(proposal, recorded):
            wanted[_text(proposal.id)] = proposal

    candidates: list[UpdateMatch] = []
    already: list[UpdateMatch] = []
    for row in local_candidates(_text(update.summary), wanted.values(), limit=None):
        proposal = wanted[row.id]
        match = _match(proposal, row.score)
        if _points_at(proposal, recorded):
            already.append(match)
        elif row.score > 0.0:
            candidates.append(match)

    return UpdateReport(
        update_id=recorded,
        version=_text(update.version),
        released_on=released_on(update),
        summary=_line(update.summary),
        candidates=tuple(
            candidates if limit is None else candidates[: max(limit, 0)]
        ),
        already=tuple(already),
    )


def match_all(
    updates: Iterable[Update],
    proposals: Iterable[Proposal],
    limit: int | None = DEFAULT_LIMIT,
) -> tuple[UpdateReport, ...]:
    """One report per update, in the order the updates were read."""
    listed = list(proposals)
    return tuple(match_update(update, listed, limit) for update in updates)


def _points_at(proposal: Proposal, update_id: str) -> bool:
    return bool(update_id) and _text(proposal.addressed_by) == update_id


def _match(proposal: Proposal, score: float) -> UpdateMatch:
    return UpdateMatch(
        id=_text(proposal.id),
        title=_text(proposal.title),
        category=_text(proposal.category),
        status=_text(proposal.status),
        score=score,
    )


def _line(value: object) -> str:
    return " ".join(_text(value).split())


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""
