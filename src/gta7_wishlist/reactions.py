"""GitHub reactions on the wishlist issues, counted beside the ballots.

A ballot is a ranked list a player wrote; a thumbs up on an issue is one click
from an account nobody checked. Both say something, so the two are reported
side by side and never mixed: merge_signal() writes the reaction counts next to
the rank the ballots already produced and leaves that rank alone.

An issue is linked to a wish by a line reading 'Proposal: <id>' in its body.
Without that line the counts belong to no wish, so the issue is listed apart
instead of being guessed at from its title.

The GitHub call goes through a transport callable, (url, headers) -> (status,
headers, body), so the tests inject pages instead of reaching the network. The
real transport adds GITHUB_TOKEN as a Bearer header when it is set; the token
is never part of a returned message.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from gta7_wishlist.tally import Report

API_ROOT = "https://api.github.com"
LABEL = "proposal"
MAX_PAGES = 10
PER_PAGE = 100
TIMEOUT = 20
TOKEN_ENV_VAR = "GITHUB_TOKEN"
USER_AGENT = "gta7-wishlist"
ACCEPT = "application/vnd.github+json"
API_VERSION = "2022-11-28"

RATE_LIMITED = "RATE_LIMITED"
BAD_REPO = "BAD_REPO"
BAD_BODY = "BAD_BODY"
UNREACHABLE = "UNREACHABLE"

THUMBS_UP = "+1"
THUMBS_DOWN = "-1"

Headers = Sequence[tuple[str, str]]
Transport = Callable[[str, Headers], tuple[int, Headers, str]]

_REPO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*$")
_PROPOSAL_LINE = re.compile(
    r"^[ \t]*Proposal:[ \t]*([A-Za-z0-9][A-Za-z0-9._-]*)[ \t]*$", re.MULTILINE
)
_NEXT = re.compile(r'<([^>]+)>\s*;\s*[^,]*rel="next"')


@dataclass(frozen=True)
class IssueReactions:
    number: int
    title: str
    thumbs_up: int
    thumbs_down: int
    proposal_id: str | None = None


@dataclass(frozen=True)
class ReactionReport:
    issues: tuple[IssueReactions, ...] = ()
    pages: int = 0
    truncated: bool = False
    error: str = ""
    detail: str = ""
    reset_at: str = ""


@dataclass(frozen=True)
class ReactionRow:
    id: str
    title: str
    category: str
    rank: int
    points: int
    picks: int
    first_places: int
    thumbs_up: int = 0
    thumbs_down: int = 0
    issues: tuple[int, ...] = ()


@dataclass(frozen=True)
class MergedSignal:
    rows: tuple[ReactionRow, ...] = ()
    unlinked: tuple[IssueReactions, ...] = ()


def first_url(repo: str) -> str:
    """The first page of the issue list for a repository."""
    return (
        f"{API_ROOT}/repos/{repo}/issues"
        f"?labels={LABEL}&state=all&per_page={PER_PAGE}"
    )


def fetch_reactions(repo: str, transport: Transport | None = None) -> ReactionReport:
    """Count the thumbs on every issue labelled 'proposal' in a repository."""
    if not _REPO.match(repo or ""):
        return ReactionReport(
            error=BAD_REPO, detail=f"--repo takes owner/name, got {repo!r}"
        )

    call = transport if transport is not None else urllib_transport
    url: str | None = first_url(repo)
    issues: list[IssueReactions] = []
    pages = 0

    while url is not None and pages < MAX_PAGES:
        status, raw_headers, body = call(url, _headers())
        pages += 1
        headers = {name.lower(): value for name, value in _pairs(raw_headers)}

        reset = _rate_limit_reset(status, headers)
        if reset is not None:
            return ReactionReport(
                issues=tuple(issues),
                pages=pages,
                error=RATE_LIMITED,
                detail=_rate_limit_detail(repo, reset),
                reset_at=reset,
            )
        if status == 0:
            return ReactionReport(
                issues=tuple(issues),
                pages=pages,
                error=UNREACHABLE,
                detail=f"{repo}: GitHub could not be reached ({body})",
            )
        if status != 200:
            return ReactionReport(
                issues=tuple(issues),
                pages=pages,
                error=f"HTTP_{status}",
                detail=f"{repo}: GitHub answered {status} for the issue list",
            )

        found = _issues(body)
        if found is None:
            return ReactionReport(
                issues=tuple(issues),
                pages=pages,
                error=BAD_BODY,
                detail=f"{repo}: the issue list did not read back as JSON",
            )

        issues += found
        url = _next_url(headers.get("link"))

    return ReactionReport(issues=tuple(issues), pages=pages, truncated=url is not None)


def merge_signal(
    tally_result: Report, reactions: Iterable[IssueReactions] | ReactionReport
) -> MergedSignal:
    """Write the reaction counts next to the standings, leaving every rank alone."""
    issues = (
        reactions.issues if isinstance(reactions, ReactionReport) else tuple(reactions)
    )
    known = {row.id for row in tally_result.standings}

    thumbs_up: dict[str, int] = {}
    thumbs_down: dict[str, int] = {}
    numbers: dict[str, list[int]] = {}
    unlinked: list[IssueReactions] = []

    for item in issues:
        linked = item.proposal_id
        if linked is None or linked not in known:
            unlinked.append(item)
            continue
        thumbs_up[linked] = thumbs_up.get(linked, 0) + item.thumbs_up
        thumbs_down[linked] = thumbs_down.get(linked, 0) + item.thumbs_down
        numbers.setdefault(linked, []).append(item.number)

    rows = tuple(
        ReactionRow(
            id=row.id,
            title=row.title,
            category=row.category,
            rank=row.rank,
            points=row.points,
            picks=row.picks,
            first_places=row.first_places,
            thumbs_up=thumbs_up.get(row.id, 0),
            thumbs_down=thumbs_down.get(row.id, 0),
            issues=tuple(numbers.get(row.id, ())),
        )
        for row in tally_result.standings
    )
    return MergedSignal(rows=rows, unlinked=tuple(unlinked))


def proposal_id(body: object) -> str | None:
    """The id named by a 'Proposal: <id>' line in an issue body, or None."""
    found = _PROPOSAL_LINE.search(_text(body))
    return found.group(1) if found is not None else None


def urllib_transport(url: str, headers: Headers) -> tuple[int, Headers, str]:
    """Fetch one page with urllib, adding GITHUB_TOKEN as a Bearer header."""
    sent = list(headers)
    token = os.environ.get(TOKEN_ENV_VAR, "").strip()
    if token:
        sent.append(("Authorization", f"Bearer {token}"))

    request = urllib.request.Request(url, headers=dict(sent))
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            body = response.read().decode("utf-8", "replace")
            return response.status, _pairs(response.headers), body
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", "replace") if error.fp is not None else ""
        return error.code, _pairs(error.headers), body
    except OSError as error:
        return 0, (), str(error) or type(error).__name__


def _headers() -> tuple[tuple[str, str], ...]:
    return (
        ("Accept", ACCEPT),
        ("User-Agent", USER_AGENT),
        ("X-GitHub-Api-Version", API_VERSION),
    )


def _pairs(headers: object) -> tuple[tuple[str, str], ...]:
    if headers is None:
        return ()
    items = headers.items() if hasattr(headers, "items") else headers
    return tuple((str(name), str(value)) for name, value in items)


def _next_url(link: str | None) -> str | None:
    if not link:
        return None
    found = _NEXT.search(link)
    if found is None:
        return None
    url = found.group(1).strip()
    return url if url.startswith(f"{API_ROOT}/") else None


def _rate_limit_reset(status: int, headers: dict[str, str]) -> str | None:
    """The reset time when this answer is a rate limit, None when it is not one."""
    if status not in (403, 429):
        return None
    reset = headers.get("x-ratelimit-reset")
    retry = headers.get("retry-after")
    if reset is None and retry is None and "x-ratelimit-remaining" not in headers:
        return None
    if reset is not None and reset.strip().isdigit():
        return _written(datetime.fromtimestamp(int(reset.strip()), timezone.utc))
    if retry is not None and retry.strip().isdigit():
        return _written(
            datetime.now(timezone.utc) + timedelta(seconds=int(retry.strip()))
        )
    return ""


def _rate_limit_detail(repo: str, reset: str) -> str:
    when = f", it resets at {reset}" if reset else ""
    hint = (
        ""
        if os.environ.get(TOKEN_ENV_VAR, "").strip()
        else f"; set {TOKEN_ENV_VAR} for the higher authenticated limit"
    )
    return f"{repo}: the GitHub rate limit is reached{when}{hint}"


def _written(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


def _issues(body: str) -> list[IssueReactions] | None:
    try:
        raw = json.loads(body)
    except ValueError:
        return None
    if not isinstance(raw, list):
        return None

    found: list[IssueReactions] = []
    for item in raw:
        if not isinstance(item, dict) or "pull_request" in item:
            continue
        counts = item.get("reactions")
        counts = counts if isinstance(counts, dict) else {}
        number = item.get("number")
        found.append(
            IssueReactions(
                number=number if isinstance(number, int) else 0,
                title=_text(item.get("title")),
                thumbs_up=_count(counts.get(THUMBS_UP)),
                thumbs_down=_count(counts.get(THUMBS_DOWN)),
                proposal_id=proposal_id(item.get("body")),
            )
        )
    return found


def _count(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return 0
    return value


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""
