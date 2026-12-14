"""Find a wish by the words it holds, before a second copy of it is filed.

`gta7 similar` needs the id of a wish that already exists, and `gta7 triage`
needs a model. Somebody about to file a wish has neither: they have a sentence
about what the game does. search() reads that sentence as plain terms, keeps
the wishes that hold every one of them, and quotes the text around each hit, so
an existing wish can be read before it is written a second time.

A hit in the title weighs more than one in the body, so the wish a word is
about comes before the wish that mentions it in passing.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from gta7_wishlist.model import Proposal

SNIPPET_WIDTH = 72
ELLIPSIS = "..."

FIELD_WEIGHTS = {"title": 3, "tags": 2, "problem": 1, "proposal": 1}
FIELDS = tuple(FIELD_WEIGHTS)

_SPACE = re.compile(r"\s+")


@dataclass(frozen=True)
class Hit:
    field: str
    snippet: str


@dataclass(frozen=True)
class Match:
    id: str
    title: str
    category: str
    status: str
    score: int
    hits: tuple[Hit, ...] = ()


def terms(query: str) -> tuple[str, ...]:
    """The query as lowercase terms, in the order written, without repeats."""
    found: list[str] = []
    for word in _SPACE.split(_text(query).strip().lower()):
        if word and word not in found:
            found.append(word)
    return tuple(found)


def search(proposals: Iterable[Proposal], query: str) -> tuple[Match, ...]:
    """Every wish whose text holds all of the query terms, best score first."""
    wanted = terms(query)
    if not wanted:
        return ()

    matches: list[Match] = []
    for proposal in proposals:
        fields = {name: _field(proposal, name) for name in FIELDS}
        lowered = [value.lower() for value in fields.values()]
        if not all(any(term in value for value in lowered) for term in wanted):
            continue
        matches.append(_match(proposal, fields, wanted))

    matches.sort(key=lambda row: (-row.score, row.id))
    return tuple(matches)


def _field(proposal: Proposal, name: str) -> str:
    if name == "tags":
        return ", ".join(_text(tag) for tag in proposal.tags)
    return _text(getattr(proposal, name))


def _match(proposal: Proposal, fields: dict[str, str], wanted: Sequence[str]) -> Match:
    score = 0
    hits: list[Hit] = []

    for name, value in fields.items():
        lowered = value.lower()
        found = [term for term in wanted if term in lowered]
        if not found:
            continue
        score += FIELD_WEIGHTS[name] * len(found)
        hits.append(Hit(field=name, snippet=_snippet(value, found[0])))

    return Match(
        id=_text(proposal.id),
        title=_text(proposal.title),
        category=_text(proposal.category),
        status=_text(proposal.status),
        score=score,
        hits=tuple(hits),
    )


def _snippet(value: str, term: str) -> str:
    body = _SPACE.sub(" ", value).strip()
    at = body.lower().find(term)
    if at < 0 or len(body) <= SNIPPET_WIDTH:
        return body

    start = min(max(at - (SNIPPET_WIDTH - len(term)) // 2, 0), len(body) - SNIPPET_WIDTH)
    end = start + SNIPPET_WIDTH
    window = body[start:end]
    offset = at - start

    head = ""
    if start > 0:
        head = ELLIPSIS
        space = window.find(" ")
        if 0 <= space < offset:
            window = window[space + 1 :]
            offset -= space + 1

    tail = ""
    if end < len(body):
        tail = ELLIPSIS
        space = window.rfind(" ")
        if space > offset + len(term):
            window = window[:space]

    return f"{head}{window.strip()}{tail}"


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""
