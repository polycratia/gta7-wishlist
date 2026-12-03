"""The wishlist as data: a JSON feed and an llms.txt index for AI assistants.

Both documents are built from the files in the repository and hold no timestamp,
so the same wishlist renders to the same bytes and a regenerated copy shows a
real change instead of the moment it ran.

Every text reaches both documents as a single line, and an addressed_by that
names no file in updates/ is dropped: an update nobody recorded is not evidence,
so the feed does not repeat the claim.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from typing import Any

from gta7_wishlist.model import CATEGORIES, Proposal, Update, as_date
from gta7_wishlist.tally import Report, Standing

SCHEMA = 1
INDENT = 2
JSON_FILE = "data/wishlist.json"
LLMS_FILE = "llms.txt"

PROPOSAL_KEYS = (
    "id",
    "title",
    "category",
    "status",
    "problem",
    "proposal",
    "evidence",
    "picks",
    "points",
    "rank",
    "addressed_by",
)

TITLE = "# GTA 7 Wishlist"
SUMMARY = (
    "Community wishlist for the next Grand Theft Auto, grounded in evidence "
    "from GTA 6."
)
DESCRIPTION = (
    "One wish lives in one TOML file under proposals/, and every wish names a "
    "public source for the GTA 6 behaviour it describes. Each line below links "
    "the file that holds the full text: the problem, the proposal, the evidence "
    "and the status. data/wishlist.json carries the same list as a "
    "machine-readable feed, with the vote tally and the GTA 6 title update that "
    "addressed a wish when one did. Both files are generated from the "
    "repository, so neither is written by hand."
)
DISCLAIMER = (
    "Unofficial fan project, not affiliated with or endorsed by Rockstar Games "
    "or Take-Two Interactive. Grand Theft Auto and GTA are their trademarks. No "
    "next game has been announced, and nothing here is a prediction."
)
EMPTY = "No wish is filed yet."
REGENERATE = "Regenerate this with `gta7 export --write`."

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def export_json(
    proposals: Iterable[Proposal],
    tally_result: Report,
    updates: Iterable[Update] = (),
) -> dict[str, Any]:
    """The feed as one stable document: fixed keys, sorted rows, no timestamp."""
    listed = list(proposals)
    recorded = {_text(update.id) for update in updates if _text(update.id)}
    standings = {_text(row.id): row for row in tally_result.standings}

    rows = [
        _row(proposal, standings.get(_text(proposal.id)), recorded)
        for proposal in listed
    ]
    rows.sort(key=lambda row: row["id"])
    rows.sort(key=lambda row: (row["rank"] is None, row["rank"] or 0))

    return {
        "schema": SCHEMA,
        "generated_from": {
            "proposals": len(listed),
            "ballots": len(tally_result.counted),
        },
        "proposals": rows,
    }


def render_json(document: dict[str, Any]) -> str:
    """Write the document as the text committed to data/wishlist.json."""
    return json.dumps(document, indent=INDENT, ensure_ascii=False) + "\n"


def export_llms_txt(proposals: Iterable[Proposal]) -> str:
    """The llms.txt index: the project, the disclaimer, one line per wish."""
    grouped: dict[str, list[Proposal]] = {}
    for proposal in proposals:
        grouped.setdefault(_text(proposal.category), []).append(proposal)

    names = [name for name in CATEGORIES if name in grouped]
    names += sorted(name for name in grouped if name not in CATEGORIES)

    lines = [TITLE, "", f"> {SUMMARY}", "", DESCRIPTION, "", DISCLAIMER]
    if not names:
        lines += ["", EMPTY]

    for name in names:
        lines += ["", f"## {name or 'unknown'}", ""]
        for proposal in sorted(grouped[name], key=lambda item: _text(item.id)):
            lines.append(
                f"- [{_line(proposal.title)}]"
                f"(proposals/{_text(proposal.id)}.toml): "
                f"{_first_sentence(proposal.problem)}"
            )

    lines += ["", REGENERATE]
    return "\n".join(lines) + "\n"


def _row(
    proposal: Proposal, standing: Standing | None, recorded: set[str]
) -> dict[str, Any]:
    addressed_by = _text(proposal.addressed_by)
    return {
        "id": _text(proposal.id),
        "title": _line(proposal.title),
        "category": _text(proposal.category),
        "status": _text(proposal.status),
        "problem": _line(proposal.problem),
        "proposal": _line(proposal.proposal),
        "evidence": [
            {"url": _text(item.url), "checked_on": _moment(item.checked_on)}
            for item in proposal.evidence
        ],
        "picks": standing.picks if standing is not None else 0,
        "points": standing.points if standing is not None else 0,
        "rank": standing.rank if standing is not None else None,
        "addressed_by": addressed_by if addressed_by in recorded else None,
    }


def _first_sentence(value: object) -> str:
    line = _line(value)
    return _SENTENCE_END.split(line, maxsplit=1)[0] if line else line


def _moment(value: object) -> str:
    if isinstance(value, str):
        return value
    moment = as_date(value)
    return moment.isoformat() if moment is not None else ""


def _line(value: object) -> str:
    return " ".join(_text(value).split())


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""
