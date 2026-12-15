"""The free-form tags on the wishes, counted and read for two spellings of one tag.

`category` is a closed list, so counting it needs no thought. `tags` is free
text: nothing stops one wish carrying `chapter-select` while the next one
carries `chapter_select`, and a filter that takes either spelling literally
then finds half the wishes. review_tags(proposals) counts every tag with the
wishes behind it and groups the spellings that differ only in case, separator
or a trailing plural, so one of them can be picked while the list is still
small enough to edit.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from gta7_wishlist.model import Proposal

_SEPARATORS = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True)
class Tag:
    name: str
    wishes: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()


@dataclass(frozen=True)
class TagReport:
    tags: tuple[Tag, ...] = ()
    untagged: tuple[str, ...] = ()
    variants: tuple[tuple[str, ...], ...] = ()
    wishes: int = 0


def review_tags(proposals: Iterable[Proposal]) -> TagReport:
    """Count every tag, the wishes carrying it, and the spellings of one tag."""
    listed = list(proposals)
    wishes: dict[str, list[str]] = {}
    categories: dict[str, set[str]] = {}
    untagged: list[str] = []

    for proposal in listed:
        names = _names(proposal)
        if not names:
            untagged.append(_text(proposal.id))
            continue
        for name in names:
            wishes.setdefault(name, []).append(_text(proposal.id))
            categories.setdefault(name, set()).add(_text(proposal.category))

    tags = tuple(
        Tag(
            name=name,
            wishes=tuple(sorted(wishes[name])),
            categories=tuple(sorted(value for value in categories[name] if value)),
        )
        for name in sorted(wishes, key=lambda name: (-len(wishes[name]), name))
    )

    groups: dict[str, set[str]] = {}
    for name in wishes:
        groups.setdefault(tag_key(name), set()).add(name)
    variants = tuple(
        tuple(sorted(names)) for _, names in sorted(groups.items()) if len(names) > 1
    )

    return TagReport(
        tags=tags,
        untagged=tuple(sorted(untagged)),
        variants=variants,
        wishes=len(listed),
    )


def with_tag(proposals: Iterable[Proposal], tag: str) -> tuple[Proposal, ...]:
    """Every wish carrying that tag, in any spelling that reads as the same tag."""
    wanted = tag_key(tag)
    if not wanted:
        return ()
    return tuple(
        proposal
        for proposal in proposals
        if any(tag_key(name) == wanted for name in proposal.tags)
    )


def tag_key(tag: object) -> str:
    """The spelling-insensitive key of a tag: lowercase, one separator, no plural."""
    words = [word for word in _SEPARATORS.split(_text(tag).lower()) if word]
    if not words:
        return ""
    words[-1] = _singular(words[-1])
    return "-".join(words)


def _names(proposal: Proposal) -> tuple[str, ...]:
    found = [name for name in (_text(tag).strip() for tag in proposal.tags) if name]
    return tuple(dict.fromkeys(found))


def _singular(word: str) -> str:
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        return word[:-1]
    return word


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""
