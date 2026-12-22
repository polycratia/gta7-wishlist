"""Find a wish by the words it holds, before a second copy of it is filed.

`gta7 similar` needs the id of a wish that already exists, and `gta7 triage`
needs a model. Somebody about to file a wish has neither: they have a sentence
about what the game does. search() reads that sentence as plain terms, keeps
the wishes that hold every one of them, and quotes the text around each hit, so
an existing wish can be read before it is written a second time.

Words inside double quotes are one term: "chapter select" finds the wishes that
hold those words side by side, not every wish that mentions both somewhere.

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
_TERM = re.compile(r'"([^"]*)"|([^\s"]+)')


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
    """The query as lowercase words and quoted phrases, in order, without repeats.

    A quote that is never closed is dropped, and its words are read one by one.
    """
    found: list[str] = []
    for phrase, word in _TERM.findall(_text(query).lower()):
        term = word or _collapse(phrase)
        if term and term not in found:
            found.append(term)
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
        return _collapse(", ".join(_text(tag) for tag in proposal.tags))
    return _collapse(_text(getattr(proposal, name)))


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


def _snippet(body: str, term: str) -> str:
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


def _collapse(value: str) -> str:
    return _SPACE.sub(" ", value).strip()


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""
