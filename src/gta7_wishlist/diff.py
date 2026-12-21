"""What moved on the list between two renderings of the JSON feed.

data/wishlist.json carries no timestamp, so two copies of it differ only when
the list itself differs. diff_feeds(old, new) reads that difference back into
words: the wishes added and removed, and per wish the fields that moved - a
status that became addressed, a rank that climbed, a title that was edited.

The evidence dates are left out on purpose. Looking at a page again moves
checked_on without changing what the list says, and a report that repeats every
re-check buries the wish that actually changed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SCALARS = ("status", "addressed_by", "rank", "points", "picks", "title", "category")
BODY = ("problem", "proposal")
TEXT_FIELD = "text"
EVIDENCE_FIELD = "evidence"
FIELDS = (*SCALARS, TEXT_FIELD, EVIDENCE_FIELD)

EDITED = "edited"
NONE = "none"

HEADING = "## What changed in the wishlist"
ADDED_HEADING = "### Added"
REMOVED_HEADING = "### Removed"
CHANGED_HEADING = "### Changed"
NOTHING = "Nothing changed: both feeds hold the same wishes."


@dataclass(frozen=True)
class Listed:
    id: str
    title: str
    category: str
    status: str


@dataclass(frozen=True)
class Change:
    id: str
    title: str
    field: str
    before: str
    after: str


@dataclass(frozen=True)
class FeedDiff:
    added: tuple[Listed, ...] = ()
    removed: tuple[Listed, ...] = ()
    changed: tuple[Change, ...] = ()
    unchanged: int = 0

    @property
    def wishes(self) -> int:
        """How many wishes carry at least one change."""
        return len({row.id for row in self.changed})

    @property
    def empty(self) -> bool:
        return not (self.added or self.removed or self.changed)


def load_feed(path: str | Path) -> Any:
    """Read a feed document written by render_json()."""
    with Path(path).open("rb") as handle:
        return json.load(handle)


def diff_feeds(old: Any, new: Any) -> FeedDiff:
    """Compare two feed documents by wish id, field by field."""
    before = _rows(old)
    after = _rows(new)

    changed: list[Change] = []
    unchanged = 0
    for key in sorted(before.keys() & after.keys()):
        found = _changes(key, before[key], after[key])
        if found:
            changed.extend(found)
        else:
            unchanged += 1

    return FeedDiff(
        added=tuple(
            _listed(after[key]) for key in sorted(after.keys() - before.keys())
        ),
        removed=tuple(
            _listed(before[key]) for key in sorted(before.keys() - after.keys())
        ),
        changed=tuple(changed),
        unchanged=unchanged,
    )


def render_diff(diff: FeedDiff) -> str:
    """Render the difference as Markdown: what was added, removed and moved."""
    lines = [HEADING, "", _counts(diff)]
    if diff.empty:
        return "\n".join([*lines, "", NOTHING]) + "\n"

    if diff.added:
        lines += ["", ADDED_HEADING, ""]
        lines += [_listed_line(row) for row in diff.added]
    if diff.removed:
        lines += ["", REMOVED_HEADING, ""]
        lines += [_listed_line(row) for row in diff.removed]
    if diff.changed:
        lines += ["", CHANGED_HEADING, ""]
        lines += _changed_lines(diff.changed)
    return "\n".join(lines) + "\n"


def _rows(document: Any) -> dict[str, dict[str, Any]]:
    rows = document.get("proposals") if isinstance(document, dict) else None
    found: dict[str, dict[str, Any]] = {}
    for row in rows if isinstance(rows, list) else ():
        if not isinstance(row, dict):
            continue
        key = _value(row.get("id"))
        if key:
            found[key] = row
    return found


def _changes(
    key: str, before: dict[str, Any], after: dict[str, Any]
) -> list[Change]:
    title = _value(after.get("title")) or _value(before.get("title"))
    found: list[Change] = []

    for field in SCALARS:
        was = _value(before.get(field))
        now = _value(after.get(field))
        if was != now:
            found.append(
                Change(id=key, title=title, field=field, before=was, after=now)
            )

    if any(_value(before.get(field)) != _value(after.get(field)) for field in BODY):
        found.append(
            Change(id=key, title=title, field=TEXT_FIELD, before="", after=EDITED)
        )

    was_urls = _urls(before)
    now_urls = _urls(after)
    if was_urls != now_urls:
        found.append(
            Change(
                id=key,
                title=title,
                field=EVIDENCE_FIELD,
                before=_joined(was_urls),
                after=_joined(now_urls),
            )
        )
    return found


def _listed(row: dict[str, Any]) -> Listed:
    return Listed(
        id=_value(row.get("id")),
        title=_value(row.get("title")),
        category=_value(row.get("category")),
        status=_value(row.get("status")),
    )


def _changed_lines(changed: tuple[Change, ...]) -> list[str]:
    grouped: dict[str, list[Change]] = {}
    for row in changed:
        grouped.setdefault(row.id, []).append(row)

    lines: list[str] = []
    for key, rows in grouped.items():
        lines.append(f"- **{rows[0].title or key}** (`{key}`)")
        lines += [f"  - {_change_line(row)}" for row in rows]
    return lines


def _change_line(row: Change) -> str:
    if row.field == TEXT_FIELD:
        return f"{TEXT_FIELD}: {row.after}"
    return f"{row.field}: {row.before} -> {row.after}"


def _listed_line(row: Listed) -> str:
    label = row.title or row.id
    return f"- **{label}** ({row.category or 'unknown'}, {row.status or 'unknown'}) - `{row.id}`"


def _counts(diff: FeedDiff) -> str:
    return (
        f"{_count(len(diff.added))} added, {_count(len(diff.removed))} removed, "
        f"{_count(diff.wishes)} changed, {_count(diff.unchanged)} unchanged."
    )


def _count(number: int) -> str:
    return f"{number} {'wish' if number == 1 else 'wishes'}"


def _joined(urls: tuple[str, ...]) -> str:
    return ", ".join(urls) or NONE


def _urls(row: dict[str, Any]) -> tuple[str, ...]:
    items = row.get("evidence")
    found = {
        _value(item.get("url"))
        for item in (items if isinstance(items, list) else ())
        if isinstance(item, dict)
    }
    return tuple(sorted(url for url in found if url))


def _value(value: object) -> str:
    if isinstance(value, str):
        return " ".join(value.split())
    if isinstance(value, int):
        return str(value)
    return NONE
