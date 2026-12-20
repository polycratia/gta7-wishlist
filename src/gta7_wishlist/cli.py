"""The gta7 command line: read the wishlist and build your own."""

from __future__ import annotations

import argparse
import difflib
import json
import os
import sys
import textwrap
import tomllib
from collections import Counter
from dataclasses import replace
from pathlib import Path
from typing import IO, Any, Sequence

from gta7_wishlist import board, freshness, intake, mine, reactions, sources, tags, watch
from gta7_wishlist.digest import DIGEST_FILE, render_digest_markdown
from gta7_wishlist.digest import digest as build_digest
from gta7_wishlist.export import (
    JSON_FILE,
    LLMS_FILE,
    export_json,
    export_llms_txt,
    render_json,
)
from gta7_wishlist.model import (
    CATEGORIES,
    STATUSES,
    Proposal,
    Update,
    as_date,
    load_proposal,
    load_update,
)
from gta7_wishlist.search import search, terms
from gta7_wishlist.similar import (
    DEFAULT_THRESHOLD,
    declared_different,
    find_duplicates,
    similarity,
)
from gta7_wishlist.triage import (
    DISPUTE_THRESHOLD,
    LLM_BASE_URL_ENV,
    Candidate,
    OpenAICompatModel,
    TriageError,
    local_candidates,
    triage,
)
from gta7_wishlist.validate import validate

DIR_ENV_VAR = "GTA7_WISHLIST_DIR"
DEFAULT_DIR = "proposals"
MY_FILE_ENV_VAR = "GTA7_MY_WISHLIST"
DEFAULT_MY_FILE = "my-wishlist.toml"
WISHLISTS_ENV_VAR = "GTA7_WISHLISTS_DIR"
DEFAULT_WISHLISTS = "wishlists"
UPDATES_ENV_VAR = "GTA7_UPDATES_DIR"
DEFAULT_UPDATES = "updates"
TEXT_WIDTH = 76


def main(argv: Sequence[str] | None = None, out: IO[str] | None = None) -> int:
    """Run one gta7 command and return the exit code."""
    stream = sys.stdout if out is None else out
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help(stream)
        return 2

    directory = _resolve_dir(getattr(args, "dir", None))
    if getattr(args, "needs_dir", True) and not directory.is_dir():
        print(f"{directory}: not a proposals directory", file=stream)
        return 2

    return args.handler(args, directory, stream)


def _build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--dir",
        metavar="DIR",
        default=argparse.SUPPRESS,
        help=f"proposals directory (default: ${DIR_ENV_VAR} or ./{DEFAULT_DIR})",
    )

    personal = argparse.ArgumentParser(add_help=False)
    personal.add_argument(
        "--file",
        metavar="FILE",
        default=argparse.SUPPRESS,
        help=f"your wishlist file (default: ${MY_FILE_ENV_VAR} or ./{DEFAULT_MY_FILE})",
    )

    patches = argparse.ArgumentParser(add_help=False)
    patches.add_argument(
        "--updates",
        metavar="DIR",
        default=argparse.SUPPRESS,
        help=f"GTA 6 title updates directory (default: ${UPDATES_ENV_VAR} "
        f"or ./{DEFAULT_UPDATES})",
    )

    ballots = argparse.ArgumentParser(add_help=False)
    ballots.add_argument(
        "--wishlists",
        metavar="DIR",
        default=argparse.SUPPRESS,
        help=f"ballots directory (default: ${WISHLISTS_ENV_VAR} "
        f"or ./{DEFAULT_WISHLISTS})",
    )

    parser = argparse.ArgumentParser(
        prog="gta7",
        parents=[common],
        description="Read the GTA 7 wishlist: an evidence-based list of what "
        "players want after GTA 6, and build your own ranked list from it.",
    )
    commands = parser.add_subparsers(dest="command")

    list_command = commands.add_parser(
        "list", parents=[common], help="one line per proposal"
    )
    list_command.add_argument("--category", metavar="C", help="keep one category")
    list_command.add_argument("--status", metavar="S", help="keep one status")
    list_command.add_argument(
        "--tag", metavar="T", help="keep one tag, in any spelling of it"
    )
    list_command.set_defaults(handler=_run_list)

    show_command = commands.add_parser(
        "show", parents=[common], help="the full text of one proposal"
    )
    show_command.add_argument("id", help="proposal id, as in the file name")
    show_command.set_defaults(handler=_run_show)

    check_command = commands.add_parser(
        "check", parents=[common, patches], help="report every format problem"
    )
    check_command.add_argument(
        "--strict",
        action="store_true",
        help="exit 1 when a possible duplicate is found",
    )
    check_command.set_defaults(handler=_run_check)

    similar_command = commands.add_parser(
        "similar", parents=[common], help="rank the other proposals against one id"
    )
    similar_command.add_argument("id", help="proposal id, as in the file name")
    similar_command.set_defaults(handler=_run_similar)

    search_command = commands.add_parser(
        "search",
        parents=[common],
        help="the wishes whose text holds every word you give",
    )
    search_command.add_argument(
        "text", metavar="WORD", nargs="+", help="the words to look for"
    )
    search_command.set_defaults(handler=_run_search)

    categories_command = commands.add_parser(
        "categories", parents=[common], help="every category with its count"
    )
    categories_command.set_defaults(handler=_run_categories)

    tags_command = commands.add_parser(
        "tags",
        parents=[common],
        help="every tag with the wishes carrying it, and the spellings of one tag",
    )
    tags_command.set_defaults(handler=_run_tags)

    sources_command = commands.add_parser(
        "sources",
        parents=[common],
        help="where the evidence behind the wishlist comes from, by host",
    )
    sources_command.set_defaults(handler=_run_sources)

    intake_command = commands.add_parser(
        "intake", help="turn a suggestion filed as an issue into a proposal draft"
    )
    intake_command.add_argument(
        "file", metavar="FILE", help="the issue as a file, or - for standard input"
    )
    intake_command.set_defaults(handler=_run_intake, needs_dir=False)

    triage_command = commands.add_parser(
        "triage",
        parents=[common],
        help="sort a free-text suggestion: category, title and likely duplicate",
    )
    triage_command.add_argument(
        "file",
        metavar="FILE",
        help="the suggestion as a file, or - for standard input",
    )
    triage_command.set_defaults(handler=_run_triage)

    pick_command = commands.add_parser(
        "pick", parents=[common, personal], help="add a proposal to your own list"
    )
    pick_command.add_argument("id", help="proposal id, as in the file name")
    pick_command.add_argument("--note", metavar="TEXT", help="why this one matters")
    pick_command.add_argument("--handle", metavar="NAME", help="the name on the card")
    pick_command.set_defaults(handler=_run_pick)

    drop_command = commands.add_parser(
        "drop", parents=[common, personal], help="remove a proposal from your own list"
    )
    drop_command.add_argument("id", help="proposal id, as in the file name")
    drop_command.set_defaults(handler=_run_drop)

    move_command = commands.add_parser(
        "move", parents=[common, personal], help="change the rank of one of your picks"
    )
    move_command.add_argument("id", help="proposal id, as in the file name")
    move_command.add_argument("rank", type=int, help="the new rank, 1 is the top")
    move_command.set_defaults(handler=_run_move)

    mine_command = commands.add_parser(
        "mine", parents=[common, personal], help="print your own ranked list"
    )
    mine_command.add_argument(
        "--markdown", action="store_true", help="print the shareable card"
    )
    mine_command.set_defaults(handler=_run_mine)

    board_command = commands.add_parser(
        "board", parents=[common, ballots], help="the leaderboard built from the ballots"
    )
    board_command.add_argument(
        "--write",
        action="store_true",
        help=f"write {board.LEADERBOARD_FILE} and the {board.README_FILE} board "
        "block, both relative to the current directory",
    )
    board_command.set_defaults(handler=_run_board)

    digest_command = commands.add_parser(
        "digest",
        parents=[common, ballots, patches],
        help="one short report built from the whole wishlist",
    )
    digest_command.add_argument(
        "--write",
        action="store_true",
        help=f"write {DIGEST_FILE}, relative to the current directory",
    )
    digest_command.set_defaults(handler=_run_digest)

    export_command = commands.add_parser(
        "export",
        parents=[common, ballots, patches],
        help="the wishlist as a JSON feed and an llms.txt index",
    )
    export_command.add_argument(
        "--write",
        action="store_true",
        help=f"write {JSON_FILE} and {LLMS_FILE}, both relative to the "
        "current directory",
    )
    export_command.set_defaults(handler=_run_export)

    status_command = commands.add_parser(
        "status",
        parents=[common, patches],
        help="what a GTA 6 title update has already addressed",
    )
    status_command.add_argument(
        "--since",
        metavar="YYYY-MM-DD",
        help="list only the changes recorded since that date",
    )
    status_command.set_defaults(handler=_run_status)

    recheck_command = commands.add_parser(
        "recheck",
        parents=[common],
        help="which open wishes carry evidence nobody has looked at lately",
    )
    recheck_command.add_argument(
        "--max-age",
        metavar="DAYS",
        type=int,
        default=freshness.DEFAULT_MAX_AGE,
        help="how long evidence stays fresh "
        f"(default: {freshness.DEFAULT_MAX_AGE} days)",
    )
    recheck_command.add_argument(
        "--strict", action="store_true", help="exit 1 when a wish needs another look"
    )
    recheck_command.set_defaults(handler=_run_recheck)

    reactions_command = commands.add_parser(
        "reactions",
        parents=[common, ballots],
        help="count the thumbs on the GitHub issues beside the ballots",
    )
    reactions_command.add_argument(
        "--repo",
        metavar="OWNER/NAME",
        required=True,
        help="the GitHub repository whose issues are read",
    )
    reactions_command.add_argument(
        "--json", action="store_true", help="print the counts as JSON"
    )
    reactions_command.set_defaults(handler=_run_reactions)

    return parser


def _resolve_dir(value: str | None) -> Path:
    if value:
        return Path(value)
    from_env = os.environ.get(DIR_ENV_VAR)
    if from_env:
        return Path(from_env)
    return Path(DEFAULT_DIR)


def _resolve_file(value: str | None) -> Path:
    if value:
        return Path(value)
    from_env = os.environ.get(MY_FILE_ENV_VAR)
    if from_env:
        return Path(from_env)
    return Path(DEFAULT_MY_FILE)


def _resolve_wishlists(value: str | None) -> Path:
    if value:
        return Path(value)
    from_env = os.environ.get(WISHLISTS_ENV_VAR)
    if from_env:
        return Path(from_env)
    return Path(DEFAULT_WISHLISTS)


def _resolve_updates(value: str | None) -> Path:
    if value:
        return Path(value)
    from_env = os.environ.get(UPDATES_ENV_VAR)
    if from_env:
        return Path(from_env)
    return Path(DEFAULT_UPDATES)


def _load(directory: Path) -> tuple[list[Proposal], list[str]]:
    proposals: list[Proposal] = []
    unreadable: list[str] = []
    for path in sorted(directory.glob("*.toml")):
        try:
            proposals.append(load_proposal(path))
        except tomllib.TOMLDecodeError as error:
            unreadable.append(f"{path}: not readable as TOML ({error})")
    return proposals, unreadable


def _load_updates(directory: Path) -> tuple[list[Update], list[str]]:
    updates: list[Update] = []
    unreadable: list[str] = []
    if not directory.is_dir():
        return updates, unreadable
    for path in sorted(directory.glob("*.toml")):
        try:
            updates.append(load_update(path))
        except tomllib.TOMLDecodeError as error:
            unreadable.append(f"{path}: not readable as TOML ({error})")
    return updates, unreadable


def _read_text(name: str, out: IO[str]) -> str | None:
    if name == "-":
        return sys.stdin.read()
    path = Path(name)
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        print(f"{path}: not readable ({error})", file=out)
        return None


def _run_list(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    if args.category is not None and args.category not in CATEGORIES:
        return _unknown_value("category", args.category, CATEGORIES, out)
    if args.status is not None and args.status not in STATUSES:
        return _unknown_value("status", args.status, STATUSES, out)
    if args.tag is not None and not tags.tag_key(args.tag):
        print("the tag is empty, there is nothing to keep", file=out)
        return 2

    proposals, _ = _load(directory)
    if args.tag is not None:
        proposals = list(tags.with_tag(proposals, args.tag))

    rows = [
        (str(p.id), str(p.category), str(p.status), str(p.title))
        for p in proposals
        if (args.category is None or p.category == args.category)
        and (args.status is None or p.status == args.status)
    ]
    if not rows:
        print("no proposal matches", file=out)
        return 0

    rows.sort()
    id_width = max(len(row[0]) for row in rows)
    category_width = max(len(row[1]) for row in rows)
    status_width = max(len(row[2]) for row in rows)
    for proposal_id, category, status, title in rows:
        print(
            f"{proposal_id:<{id_width}}  {category:<{category_width}}  "
            f"{status:<{status_width}}  {title}",
            file=out,
        )
    return 0


def _unknown_value(name: str, value: str, allowed: Sequence[str], out: IO[str]) -> int:
    print(f"unknown {name} {value!r}", file=out)
    print(f"known {name} values: {', '.join(allowed)}", file=out)
    return 2


def _resolve_proposal(
    proposals: Sequence[Proposal], wanted: str, out: IO[str]
) -> Proposal | None:
    by_id = {str(proposal.id): proposal for proposal in proposals}
    proposal = by_id.get(wanted)
    if proposal is not None:
        return proposal

    print(f"unknown proposal id {wanted!r}", file=out)
    known = sorted(by_id)
    closest = difflib.get_close_matches(wanted, known, n=3, cutoff=0.4)
    if closest:
        print("closest ids: " + ", ".join(closest), file=out)
    elif known:
        print("known ids: " + ", ".join(known), file=out)
    return None


def _run_show(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    proposals, _ = _load(directory)
    proposal = _resolve_proposal(proposals, args.id, out)
    if proposal is None:
        return 2

    print(str(proposal.id), file=out)
    print(str(proposal.title), file=out)
    print("", file=out)
    print(f"{'category:':<10}{proposal.category}", file=out)
    print(f"{'status:':<10}{proposal.status}", file=out)
    if proposal.tags:
        print(
            f"{'tags:':<10}" + ", ".join(str(tag) for tag in proposal.tags),
            file=out,
        )
    if proposal.not_duplicate_of:
        print(
            f"{'not dup:':<10}"
            + ", ".join(str(other) for other in proposal.not_duplicate_of),
            file=out,
        )
    if proposal.addressed_by:
        print(f"{'fixed by:':<10}{proposal.addressed_by}", file=out)
    if proposal.addressed_note:
        print(f"{'note:':<10}{proposal.addressed_note}", file=out)
    if proposal.path:
        print(f"{'file:':<10}{proposal.path}", file=out)

    for heading, text in (
        ("Problem", proposal.problem),
        ("Proposal", proposal.proposal),
    ):
        print("", file=out)
        print(heading, file=out)
        print(
            textwrap.fill(
                str(text),
                width=TEXT_WIDTH,
                initial_indent="  ",
                subsequent_indent="  ",
            ),
            file=out,
        )

    print("", file=out)
    print("Evidence", file=out)
    if not proposal.evidence:
        print("  none recorded", file=out)
    for item in proposal.evidence:
        print(f"  {item.url}  (checked {item.checked_on})", file=out)
    return 0


def _run_check(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    proposals, unreadable = _load(directory)
    updates, unreadable_updates = _load_updates(
        _resolve_updates(getattr(args, "updates", None))
    )
    problems = unreadable + unreadable_updates + validate(proposals, updates)

    for problem in problems:
        print(problem, file=out)

    duplicates = find_duplicates(proposals)
    for first, second, score in duplicates:
        print(
            f"warning: {first.id} and {second.id} look like the same wish "
            f"(similarity {score:.2f}); keep one, or declare not_duplicate_of "
            "on both sides",
            file=out,
        )

    if problems:
        return 1

    checked = f"{len(proposals)} proposals checked"
    if updates:
        label = "update" if len(updates) == 1 else "updates"
        checked += f" against {len(updates)} {label}"

    if duplicates:
        pairs = "pair" if len(duplicates) == 1 else "pairs"
        print(
            f"{checked}, no format problems, "
            f"{len(duplicates)} possible duplicate {pairs}",
            file=out,
        )
        return 1 if args.strict else 0

    print(f"{checked}, no problems", file=out)
    return 0


def _run_similar(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    proposals, _ = _load(directory)
    proposal = _resolve_proposal(proposals, args.id, out)
    if proposal is None:
        return 2

    rows = [
        (similarity(proposal, other), other)
        for other in proposals
        if other is not proposal
    ]
    rows.sort(key=lambda row: (-row[0], str(row[1].id)))

    print(f"{proposal.id}  {proposal.title}", file=out)
    print("", file=out)
    if not rows:
        print("no other proposal to compare with", file=out)
        return 0

    id_width = max(len(str(other.id)) for _, other in rows)
    for score, other in rows:
        if declared_different(proposal, other):
            note = "  (declared not a duplicate)"
        elif score >= DEFAULT_THRESHOLD:
            note = "  (possible duplicate)"
        else:
            note = ""
        print(
            f"{score:.2f}  {str(other.id):<{id_width}}  {other.title}{note}",
            file=out,
        )
    return 0


def _run_search(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    query = " ".join(args.text)
    if not terms(query):
        print("the search text is empty, there is nothing to look for", file=out)
        return 2

    proposals, _ = _load(directory)
    matches = search(proposals, query)
    if not matches:
        print(f"no wish matches {query!r}", file=out)
        return 0

    label = "wish" if len(matches) == 1 else "wishes"
    verb = "matches" if len(matches) == 1 else "match"
    print(f"{len(matches)} {label} {verb} {query!r}", file=out)

    for row in matches:
        print("", file=out)
        print(f"{row.id}  {row.category}  {row.status}  score {row.score}", file=out)
        for hit in row.hits:
            print(f"  {hit.field:<9}{hit.snippet}", file=out)
    return 0


def _run_categories(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    proposals, _ = _load(directory)
    counts = Counter(str(proposal.category) for proposal in proposals)

    names = list(CATEGORIES)
    names += sorted(name for name in counts if name not in CATEGORIES)
    width = max(len(name) for name in names)
    for name in names:
        print(f"{name:<{width}}  {counts.get(name, 0)}", file=out)
    return 0


def _run_tags(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    proposals, _ = _load(directory)
    report = tags.review_tags(proposals)

    counted = len(report.tags)
    print(
        f"{report.wishes} {_plural(report.wishes, 'wish', 'wishes')} read, "
        f"{counted} {_plural(counted, 'tag')} in use, "
        f"{len(report.untagged)} with no tag",
        file=out,
    )

    for variant in report.variants:
        print(
            "warning: "
            + ", ".join(repr(name) for name in variant)
            + " read as one tag; pick one spelling so a filter finds every wish",
            file=out,
        )

    if report.tags:
        counts = [
            f"{len(tag.wishes)} {_plural(len(tag.wishes), 'wish', 'wishes')}"
            for tag in report.tags
        ]
        name_width = max(len(tag.name) for tag in report.tags)
        count_width = max(len(text) for text in counts)

        print("", file=out)
        print("Tags", file=out)
        for tag, count in zip(report.tags, counts):
            print(
                f"  {tag.name:<{name_width}}  {count:<{count_width}}  "
                f"{', '.join(tag.categories)}",
                file=out,
            )
            for wish_id in tag.wishes:
                print(f"      {wish_id}", file=out)

    if report.untagged:
        print("", file=out)
        print("Wishes with no tag", file=out)
        for wish_id in report.untagged:
            print(f"  {wish_id}", file=out)
    return 0


def _run_sources(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    proposals, _ = _load(directory)
    report = sources.review_sources(proposals)

    hosts = len(report.sources)
    print(
        f"{report.wishes} {_plural(report.wishes, 'wish', 'wishes')} carry "
        f"{report.links} {_plural(report.links, 'link')} across "
        f"{hosts} {_plural(hosts, 'host')}, "
        f"{report.official_links} of them official",
        file=out,
    )

    for source in report.crowded:
        print(
            f"warning: {source.host} is cited by {len(source.wishes)} of the "
            f"{report.wishes} wishes; one page going quiet takes that much of "
            "the list with it",
            file=out,
        )

    if report.sources:
        counts = [
            f"{len(source.wishes)} {_plural(len(source.wishes), 'wish', 'wishes')}  "
            f"{source.links} {_plural(source.links, 'link')}"
            for source in report.sources
        ]
        host_width = max(len(source.host) for source in report.sources)
        count_width = max(len(text) for text in counts)

        print("", file=out)
        print("Hosts", file=out)
        for source, count in zip(report.sources, counts):
            mark = "  official" if source.official else ""
            print(
                f"  {source.host:<{host_width}}  {count:<{count_width}}  "
                f"{_span(source)}{mark}",
                file=out,
            )
            for wish_id in source.wishes:
                print(f"      {wish_id}", file=out)

    if report.unsourced:
        print("", file=out)
        print("Wishes with no source", file=out)
        for wish_id in report.unsourced:
            print(f"  {wish_id}", file=out)
    return 0


def _run_intake(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    text = _read_text(args.file, out)
    if text is None:
        return 2

    title, body = intake.split_issue(text)
    draft, problems = intake.parse_issue(title, body)

    print(intake.render_toml(draft), end="", file=out)
    if not problems:
        return 0

    print("", file=out)
    for problem in problems:
        print(problem, file=out)
    return 1


def _run_triage(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    text = _read_text(args.file, out)
    if text is None:
        return 2
    if not text.strip():
        print("the suggestion is empty, there is nothing to sort", file=out)
        return 2

    proposals, _ = _load(directory)
    model = OpenAICompatModel.from_env()

    if model is None:
        print(
            f"${LLM_BASE_URL_ENV} is not set, so no model was asked: the local "
            "text score ran alone and no category was chosen",
            file=out,
        )
        print("", file=out)
        _print_candidates(local_candidates(text, proposals), out)
        return 0

    try:
        result = triage(text, proposals, model)
    except TriageError as error:
        print(f"the answer was refused ({error.code}): {error}", file=out)
        return 2

    print(f"{'category:':<11}{result.category}", file=out)
    print(f"{'title:':<11}{result.title}", file=out)
    print(f"{'duplicate:':<11}{result.duplicate_of or 'none'}", file=out)
    print(
        f"{'evidence:':<11}"
        + ("needed" if result.needs_evidence else "named in the text"),
        file=out,
    )

    if result.disputed:
        print("", file=out)
        print(
            f"warning: the local score puts {result.duplicate_of} at "
            f"{result.duplicate_score:.2f}, under {DISPUTE_THRESHOLD:.2f}; read "
            "the pair before trusting either side",
            file=out,
        )

    print("", file=out)
    _print_candidates(result.candidates, out)
    return 0


def _print_candidates(candidates: Sequence[Candidate], out: IO[str]) -> None:
    print("Closest existing wishes", file=out)
    if not candidates:
        print("  none", file=out)
        return

    id_width = max(len(row.id) for row in candidates)
    for row in candidates:
        print(f"  {row.score:.2f}  {row.id:<{id_width}}  {row.title}", file=out)


def _run_pick(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    proposals, _ = _load(directory)
    proposal = _resolve_proposal(proposals, args.id, out)
    if proposal is None:
        return 2

    path = _resolve_file(getattr(args, "file", None))
    wishlist = mine.load_wishlist(path)
    if args.handle:
        wishlist = replace(wishlist, handle=args.handle)

    try:
        wishlist = mine.pick(wishlist, str(proposal.id), proposals, note=args.note)
    except mine.WishlistError as error:
        print(str(error), file=out)
        return 2

    mine.save_wishlist(path, mine.stamp(wishlist))
    print(
        f"picked {proposal.id} at rank {len(wishlist.picks)} "
        f"({len(wishlist.picks)} of {mine.MAX_PICKS})",
        file=out,
    )
    return 0


def _run_drop(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    path = _resolve_file(getattr(args, "file", None))

    try:
        wishlist = mine.drop(mine.load_wishlist(path), args.id)
    except mine.WishlistError as error:
        print(str(error), file=out)
        return 2

    mine.save_wishlist(path, mine.stamp(wishlist))
    left = "pick" if len(wishlist.picks) == 1 else "picks"
    print(f"dropped {args.id}, {len(wishlist.picks)} {left} left", file=out)
    return 0


def _run_move(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    path = _resolve_file(getattr(args, "file", None))

    try:
        wishlist = mine.move(mine.load_wishlist(path), args.id, args.rank)
    except mine.WishlistError as error:
        print(str(error), file=out)
        return 2

    mine.save_wishlist(path, mine.stamp(wishlist))
    print(f"moved {args.id} to rank {args.rank}", file=out)
    return 0


def _run_mine(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    proposals, _ = _load(directory)
    path = _resolve_file(getattr(args, "file", None))
    wishlist = mine.load_wishlist(path)

    if args.markdown:
        print(mine.render_markdown(wishlist, proposals), end="", file=out)
        return 0

    picks = sorted(wishlist.picks, key=lambda item: item.rank)
    if not picks:
        print(f"{path}: no picks yet, add one with gta7 pick <id>", file=out)
        return 0

    by_id = {str(proposal.id): proposal for proposal in proposals}
    who = f"@{wishlist.handle}" if wishlist.handle else "no handle"
    print(
        f"{who}  {len(picks)} of {mine.MAX_PICKS} picks  updated {wishlist.updated_on}",
        file=out,
    )
    print("", file=out)

    id_width = max(len(item.id) for item in picks)
    category_width = max(len(mine.category_of(by_id, item.id)) for item in picks)
    for item in picks:
        proposal = by_id.get(item.id)
        title = (
            str(proposal.title)
            if proposal is not None
            else "(not in the proposals directory)"
        )
        print(
            f"{item.rank:>2}  {item.id:<{id_width}}  "
            f"{mine.category_of(by_id, item.id):<{category_width}}  {title}",
            file=out,
        )
        if item.note:
            for line in str(item.note).splitlines():
                if line.strip():
                    print(f"      {line.strip()}", file=out)
    return 0


def _run_board(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    wishlists = _resolve_wishlists(getattr(args, "wishlists", None))
    if not wishlists.is_dir():
        print(f"{wishlists}: not a ballots directory", file=out)
        return 2

    proposals, _ = _load(directory)
    result = board.tally_board(wishlists, proposals)
    rendered = board.render_board(result, proposals)

    if not args.write:
        print(rendered, end="", file=out)
        return 0

    for ballot in result.rejected:
        print(f"warning: {ballot.path} was not counted ({ballot.reason})", file=out)

    doc = Path(board.LEADERBOARD_FILE)
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text(rendered, encoding="utf-8")
    print(f"wrote {doc}", file=out)

    readme = Path(board.README_FILE)
    text = readme.read_text(encoding="utf-8") if readme.is_file() else ""
    if board.BOARD_START not in text or board.BOARD_END not in text:
        print(f"{readme}: no {board.BOARD_START} block to replace", file=out)
        return 2

    readme.write_text(board.write_block(text, rendered), encoding="utf-8")
    print(f"replaced the board block in {readme}", file=out)
    return 0


def _run_digest(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    proposals, _ = _load(directory)
    updates, _ = _load_updates(_resolve_updates(getattr(args, "updates", None)))
    wishlists = _resolve_wishlists(getattr(args, "wishlists", None))

    result = build_digest(
        proposals, board.tally_board(wishlists, proposals), updates
    )
    rendered = render_digest_markdown(result)

    if not args.write:
        print(rendered, end="", file=out)
        return 0

    doc = Path(DIGEST_FILE)
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text(rendered, encoding="utf-8")
    print(f"wrote {doc}", file=out)
    return 0


def _run_export(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    proposals, _ = _load(directory)
    updates, _ = _load_updates(_resolve_updates(getattr(args, "updates", None)))
    wishlists = _resolve_wishlists(getattr(args, "wishlists", None))

    result = board.tally_board(wishlists, proposals)
    feed = render_json(export_json(proposals, result, updates))

    if not args.write:
        print(feed, end="", file=out)
        return 0

    for name, text in ((JSON_FILE, feed), (LLMS_FILE, export_llms_txt(proposals))):
        doc = Path(name)
        doc.parent.mkdir(parents=True, exist_ok=True)
        doc.write_text(text, encoding="utf-8")
        print(f"wrote {doc}", file=out)
    return 0


def _run_status(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    updates_dir = _resolve_updates(getattr(args, "updates", None))
    if not updates_dir.is_dir():
        print(f"{updates_dir}: not an updates directory", file=out)
        return 2

    proposals, _ = _load(directory)
    updates, unreadable = _load_updates(updates_dir)
    for problem in unreadable:
        print(problem, file=out)

    report = watch.status_report(proposals, updates)

    if args.since is None:
        _print_status(report, out)
        return 0

    moment = as_date(args.since)
    if moment is None:
        print(f"--since takes a date as YYYY-MM-DD, got {args.since!r}", file=out)
        return 2

    _print_changes(watch.filter_since(report, moment), args.since, out)
    return 0


def _run_recheck(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    if args.max_age < 0:
        print(f"--max-age takes a number of days, got {args.max_age}", file=out)
        return 2

    proposals, _ = _load(directory)
    report = freshness.review(proposals, max_age=args.max_age)

    counted = len(report.fresh) + len(report.stale) + len(report.undated)
    label = "open wish" if counted == 1 else "open wishes"
    print(
        f"{counted} {label} read against a {report.max_age} day window: "
        f"{len(report.fresh)} fresh, {len(report.stale)} to re-check, "
        f"{len(report.undated)} with no dated evidence",
        file=out,
    )
    if report.settled:
        settled = "wish" if report.settled == 1 else "wishes"
        print(f"{report.settled} addressed or declined {settled} left out", file=out)

    for heading, rows in (
        ("To re-check", report.stale),
        ("No dated evidence", report.undated),
    ):
        if not rows:
            continue
        print("", file=out)
        print(heading, file=out)
        for row in rows:
            print(f"  {row.id}  {row.category}  {row.title}", file=out)
            if row.checked_on:
                print(
                    f"      last checked {row.checked_on}, {_days(row.age)} ago",
                    file=out,
                )
            for url in row.urls:
                print(f"      {url}", file=out)

    if not report.stale and not report.undated:
        print("", file=out)
        print("Every open wish was checked inside the window.", file=out)
        return 0

    return 1 if args.strict else 0


def _run_reactions(args: argparse.Namespace, directory: Path, out: IO[str]) -> int:
    report = reactions.fetch_reactions(args.repo)
    if report.error:
        print(report.detail, file=out)
        return 2

    proposals, _ = _load(directory)
    wishlists = _resolve_wishlists(getattr(args, "wishlists", None))
    merged = reactions.merge_signal(
        board.tally_board(wishlists, proposals), report
    )

    if args.json:
        print(json.dumps(_reactions_json(args.repo, report, merged), indent=2), file=out)
        return 0

    _print_reactions(args.repo, report, merged, out)
    return 0


def _print_status(report: watch.StatusReport, out: IO[str]) -> None:
    counted = (
        len(report.still_open)
        + len(report.addressed)
        + len(report.declined)
        + len(report.unmatched)
    )
    label = "wish" if counted == 1 else "wishes"
    print(
        f"{counted} {label} tracked: {len(report.still_open)} still open, "
        f"{len(report.addressed)} addressed, {len(report.declined)} declined",
        file=out,
    )

    for row in report.unmatched:
        named = row.update_id or "no update"
        print(
            f"warning: {row.id} says it was addressed by {named}, which is not "
            "in the updates directory",
            file=out,
        )

    if report.addressed:
        print("", file=out)
        print("Addressed", file=out)
        for row in report.addressed:
            print(f"  {row.id}  {row.title}", file=out)
            print(
                f"      {row.version} ({row.update_id}), released "
                f"{row.released_on}, open {_days(row.days_open)}",
                file=out,
            )
            for line in row.note.splitlines():
                if line.strip():
                    print(f"      {line.strip()}", file=out)

    for heading, rows in (("Still open", report.still_open), ("Declined", report.declined)):
        if not rows:
            continue
        print("", file=out)
        print(heading, file=out)
        id_width = max(len(row.id) for row in rows)
        category_width = max(len(row.category) for row in rows)
        for row in rows:
            print(
                f"  {row.id:<{id_width}}  {row.category:<{category_width}}  "
                f"{_waited(row)}",
                file=out,
            )

    if not report.updates:
        print("", file=out)
        print("No GTA 6 title update is recorded yet.", file=out)


def _print_changes(
    report: watch.StatusReport, since_text: str, out: IO[str]
) -> None:
    if not report.updates:
        print(f"no GTA 6 title update recorded since {since_text}", file=out)
        return

    label = "update" if len(report.updates) == 1 else "updates"
    print(f"{len(report.updates)} {label} recorded since {since_text}", file=out)

    for update in report.updates:
        print("", file=out)
        print(
            f"{update.version}  released {watch.released_on(update)}  ({update.id})",
            file=out,
        )
        print(
            textwrap.fill(
                str(update.summary),
                width=TEXT_WIDTH,
                initial_indent="  ",
                subsequent_indent="  ",
            ),
            file=out,
        )
        for row in report.addressed:
            if row.update_id != update.id:
                continue
            print(f"  addressed {row.id}  {row.title}", file=out)
            for line in row.note.splitlines():
                if line.strip():
                    print(f"      {line.strip()}", file=out)


def _print_reactions(
    repo: str,
    report: reactions.ReactionReport,
    merged: reactions.MergedSignal,
    out: IO[str],
) -> None:
    issues = "issue" if len(report.issues) == 1 else "issues"
    pages = "page" if report.pages == 1 else "pages"
    print(
        f"{repo}: {len(report.issues)} {issues} labelled {reactions.LABEL}, "
        f"{report.pages} {pages} read",
        file=out,
    )
    if report.truncated:
        print(
            f"warning: stopped after {reactions.MAX_PAGES} pages, "
            "the issue list is longer than that",
            file=out,
        )

    print("", file=out)
    if not merged.rows:
        print("no proposal to count the reactions against", file=out)
    else:
        id_width = max(max(len(row.id) for row in merged.rows), len("wish"))
        print(
            f"{'rank':>4}  {'wish':<{id_width}}  {'points':>6}  {'picks':>5}  "
            f"{'+1':>4}  {'-1':>4}",
            file=out,
        )
        for row in merged.rows:
            print(
                f"{row.rank:>4}  {row.id:<{id_width}}  {row.points:>6}  "
                f"{row.picks:>5}  {row.thumbs_up:>4}  {row.thumbs_down:>4}",
                file=out,
            )

    if not merged.unlinked:
        return

    print("", file=out)
    print("Unlinked issues", file=out)
    for item in merged.unlinked:
        if item.proposal_id is None:
            why = "no 'Proposal:' line"
        else:
            why = f"names {item.proposal_id}, which is not a proposal id"
        print(
            f"  #{item.number}  +{item.thumbs_up} -{item.thumbs_down}  "
            f"{item.title} ({why})",
            file=out,
        )


def _reactions_json(
    repo: str, report: reactions.ReactionReport, merged: reactions.MergedSignal
) -> dict[str, Any]:
    return {
        "repo": repo,
        "issues": len(report.issues),
        "pages": report.pages,
        "truncated": report.truncated,
        "rows": [
            {
                "id": row.id,
                "title": row.title,
                "category": row.category,
                "rank": row.rank,
                "points": row.points,
                "picks": row.picks,
                "thumbs_up": row.thumbs_up,
                "thumbs_down": row.thumbs_down,
                "issues": list(row.issues),
            }
            for row in merged.rows
        ],
        "unlinked": [
            {
                "number": item.number,
                "title": item.title,
                "thumbs_up": item.thumbs_up,
                "thumbs_down": item.thumbs_down,
                "proposal_id": item.proposal_id,
            }
            for item in merged.unlinked
        ],
    }


def _waited(row: watch.Tracked) -> str:
    if not row.since:
        return "no dated evidence"
    return f"{_days(row.days_open)} since {row.since}"


def _span(source: sources.Source) -> str:
    if not source.newest:
        return "no dated evidence"
    if source.newest == source.oldest:
        return f"checked {source.newest}"
    return f"checked {source.oldest} to {source.newest}"


def _plural(count: int, singular: str, plural: str | None = None) -> str:
    if count == 1:
        return singular
    return plural if plural is not None else f"{singular}s"


def _days(count: int) -> str:
    return f"{count} day" if count == 1 else f"{count} days"


if __name__ == "__main__":
    sys.exit(main())
