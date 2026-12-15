"""Where the evidence behind the wishlist comes from.

Every wish has to name a public page for the GTA 6 behaviour it describes, so
the list is only as good as the pages it leans on. review_sources(proposals)
groups the evidence by host: which wishes cite it, how many links, and the day
it was last looked at. A host that carries half the list is a single point of
failure, and an official page is worth more than three write-ups of it.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from urllib.parse import urlsplit

from gta7_wishlist.model import Proposal, as_date

OFFICIAL_HOSTS = (
    "rockstargames.com",
    "take2games.com",
    "playstation.com",
    "xbox.com",
)


@dataclass(frozen=True)
class Citation:
    id: str
    title: str
    url: str
    checked_on: str


@dataclass(frozen=True)
class Source:
    host: str
    official: bool = False
    citations: tuple[Citation, ...] = ()

    @property
    def wishes(self) -> tuple[str, ...]:
        seen: list[str] = []
        for citation in self.citations:
            if citation.id not in seen:
                seen.append(citation.id)
        return tuple(seen)

    @property
    def links(self) -> int:
        return len(self.citations)

    @property
    def newest(self) -> str:
        dates = self._dates()
        return max(dates).isoformat() if dates else ""

    @property
    def oldest(self) -> str:
        dates = self._dates()
        return min(dates).isoformat() if dates else ""

    def _dates(self) -> list[date]:
        return [
            moment
            for moment in (as_date(citation.checked_on) for citation in self.citations)
            if moment is not None
        ]


@dataclass(frozen=True)
class SourceReport:
    sources: tuple[Source, ...] = ()
    wishes: int = 0
    unsourced: tuple[str, ...] = ()

    @property
    def links(self) -> int:
        return sum(source.links for source in self.sources)

    @property
    def official_links(self) -> int:
        return sum(source.links for source in self.sources if source.official)

    @property
    def crowded(self) -> tuple[Source, ...]:
        """The hosts cited by at least half the wishes, where more than one cites them."""
        if self.wishes < 2:
            return ()
        return tuple(
            source
            for source in self.sources
            if len(source.wishes) > 1 and len(source.wishes) * 2 >= self.wishes
        )


def review_sources(proposals: Iterable[Proposal]) -> SourceReport:
    """Group the evidence of every wish by the host it points at, widest first."""
    grouped: dict[str, list[Citation]] = {}
    unsourced: list[str] = []
    wishes = 0

    for proposal in proposals:
        wishes += 1
        cited = False
        for item in proposal.evidence:
            host = host_of(item.url)
            if not host:
                continue
            cited = True
            grouped.setdefault(host, []).append(
                Citation(
                    id=_text(proposal.id),
                    title=_text(proposal.title),
                    url=_text(item.url),
                    checked_on=_text(item.checked_on),
                )
            )
        if not cited:
            unsourced.append(_text(proposal.id))

    ranked = sorted(
        (
            Source(host=host, official=is_official(host), citations=tuple(citations))
            for host, citations in grouped.items()
        ),
        key=lambda source: (-len(source.wishes), -source.links, source.host),
    )

    return SourceReport(
        sources=tuple(ranked), wishes=wishes, unsourced=tuple(sorted(unsourced))
    )


def is_official(host: str) -> bool:
    """Whether a host is Rockstar Games, its publisher or a console store."""
    name = host_of(host)
    if not name:
        return False
    return any(
        name == official or name.endswith(f".{official}") for official in OFFICIAL_HOSTS
    )


def host_of(url: object) -> str:
    """The host a url points at, lowercase and without a leading www."""
    text = _text(url).strip()
    if not text:
        return ""
    try:
        host = urlsplit(text if "//" in text else f"//{text}").hostname or ""
    except ValueError:
        return ""
    host = host.strip(".")
    return host[4:] if host.startswith("www.") else host


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""
