import io
import json
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from gta7_wishlist import fetch_reactions, merge_signal
from gta7_wishlist import reactions as reactions_module
from gta7_wishlist.cli import main
from gta7_wishlist.reactions import (
    MAX_PAGES,
    RATE_LIMITED,
    TIMEOUT,
    IssueReactions,
    ReactionReport,
    first_url,
)
from gta7_wishlist.tally import Report, Standing

PROPOSALS_DIR = Path(__file__).resolve().parent.parent / "proposals"
REPO = "polycratia/gta7-wishlist"
FIRST = first_url(REPO)
SECOND = f"{FIRST}&page=2"
LINKED_BODY = "Replay is gone from the pause menu.\n\nProposal: mission-replay\n"
OTHER_BODY = "Still nothing for PC.\n\nProposal: pc-at-launch\n"


def issue(number, title, body="", up=0, down=0):
    return {
        "number": number,
        "title": title,
        "body": body,
        "reactions": {"+1": up, "-1": down, "total_count": up + down},
    }


def page(issues, link=None):
    headers = (("Link", link),) if link else ()
    return 200, headers, json.dumps(issues)


class Pages:
    def __init__(self, pages):
        self.pages = pages
        self.urls = []

    def __call__(self, url, headers):
        self.urls.append(url)
        return self.pages[url]


class Endless:
    def __init__(self):
        self.calls = 0

    def __call__(self, url, headers):
        self.calls += 1
        body = json.dumps(
            [issue(self.calls, "Wish", LINKED_BODY, up=1)]
        )
        link = f'<{FIRST}&page={self.calls + 1}>; rel="next"'
        return 200, (("Link", link),), body


def standings(*ids):
    return Report(
        standings=tuple(
            Standing(
                id=proposal_id,
                title=f"Wish about {proposal_id}",
                category="missions",
                rank=rank,
                points=26 - rank,
                picks=1,
                first_places=0,
            )
            for rank, proposal_id in enumerate(ids, start=1)
        )
    )


def write_ballot(directory, handle, picks):
    lines = [f'handle = "{handle}"', 'updated_on = "2026-11-25"']
    for proposal_id, rank in picks:
        lines += ["", "[[picks]]", f'id = "{proposal_id}"', f"rank = {rank}"]
    (directory / f"{handle}.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(*argv, wishlists):
    out = io.StringIO()
    code = main(
        [
            "--dir",
            str(PROPOSALS_DIR),
            "reactions",
            "--repo",
            REPO,
            "--wishlists",
            str(wishlists),
            *argv,
        ],
        out=out,
    )
    return code, out.getvalue()


def test_the_first_page_asks_for_the_labelled_issues():
    assert FIRST.endswith("/issues?labels=proposal&state=all&per_page=100")
    assert FIRST.startswith(f"https://api.github.com/repos/{REPO}")


def test_two_pages_are_followed_and_the_thumbs_are_counted():
    transport = Pages(
        {
            FIRST: page(
                [
                    issue(7, "Replay the missions", LINKED_BODY, up=12, down=1),
                    issue(8, "PC date please", OTHER_BODY, up=4),
                ],
                link=f'<{SECOND}>; rel="next", <{SECOND}>; rel="last"',
            ),
            SECOND: page([issue(9, "Bring back the stunt plane", "No link here.", up=7)]),
        }
    )

    report = fetch_reactions(REPO, transport)

    assert transport.urls == [FIRST, SECOND]
    assert report.error == ""
    assert report.pages == 2
    assert report.truncated is False
    assert [item.number for item in report.issues] == [7, 8, 9]
    assert report.issues[0].proposal_id == "mission-replay"
    assert report.issues[0].thumbs_up == 12
    assert report.issues[0].thumbs_down == 1
    assert report.issues[2].proposal_id is None


def test_an_issue_without_a_proposal_line_is_listed_as_unlinked():
    transport = Pages(
        {
            FIRST: page(
                [
                    issue(7, "Replay the missions", LINKED_BODY, up=12),
                    issue(41, "Bring back the stunt plane", "No link here.", up=7),
                ]
            )
        }
    )

    merged = merge_signal(standings("mission-replay"), fetch_reactions(REPO, transport))

    assert merged.rows[0].thumbs_up == 12
    assert merged.rows[0].issues == (7,)
    assert [item.number for item in merged.unlinked] == [41]
    assert merged.unlinked[0].proposal_id is None


def test_an_issue_naming_an_unknown_wish_is_unlinked_too():
    merged = merge_signal(
        standings("mission-replay"),
        (IssueReactions(number=3, title="Flying cars", thumbs_up=5, thumbs_down=0, proposal_id="flying-cars"),),
    )

    assert merged.rows[0].thumbs_up == 0
    assert [item.number for item in merged.unlinked] == [3]


def test_reactions_sit_beside_the_rank_without_changing_it():
    merged = merge_signal(
        standings("mission-replay", "pc-at-launch"),
        (
            IssueReactions(number=1, title="a", thumbs_up=0, thumbs_down=0, proposal_id="mission-replay"),
            IssueReactions(number=2, title="b", thumbs_up=90, thumbs_down=0, proposal_id="pc-at-launch"),
            IssueReactions(number=3, title="c", thumbs_up=9, thumbs_down=2, proposal_id="pc-at-launch"),
        ),
    )

    assert [row.id for row in merged.rows] == ["mission-replay", "pc-at-launch"]
    assert [row.rank for row in merged.rows] == [1, 2]
    assert merged.rows[1].thumbs_up == 99
    assert merged.rows[1].thumbs_down == 2
    assert merged.rows[1].issues == (2, 3)
    assert merged.unlinked == ()


def test_a_rate_limited_answer_stops_with_the_reset_time():
    reset = 1796000000
    transport = Pages(
        {
            FIRST: (
                429,
                (
                    ("X-RateLimit-Remaining", "0"),
                    ("X-RateLimit-Reset", str(reset)),
                ),
                "",
            )
        }
    )

    report = fetch_reactions(REPO, transport)

    assert transport.urls == [FIRST]
    assert report.error == RATE_LIMITED
    assert report.reset_at == datetime.fromtimestamp(
        reset, timezone.utc
    ).isoformat(timespec="seconds")
    assert "rate limit" in report.detail
    assert report.issues == ()


def test_a_forbidden_answer_without_a_rate_limit_header_is_not_rate_limited():
    transport = Pages({FIRST: (403, (), "")})

    report = fetch_reactions(REPO, transport)

    assert report.error == "HTTP_403"


def test_pagination_stops_after_ten_pages():
    transport = Endless()

    report = fetch_reactions(REPO, transport)

    assert transport.calls == MAX_PAGES
    assert report.pages == MAX_PAGES
    assert len(report.issues) == MAX_PAGES
    assert report.truncated is True


def test_a_next_link_off_the_api_host_is_ignored():
    transport = Pages(
        {FIRST: page([issue(7, "Replay", LINKED_BODY)], link='<https://example.com/x>; rel="next"')}
    )

    report = fetch_reactions(REPO, transport)

    assert transport.urls == [FIRST]
    assert report.pages == 1


def test_the_token_is_sent_as_a_bearer_header_and_never_printed(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "ghp-not-a-real-token")
    seen = {}

    def fake_urlopen(request, timeout=None):
        seen["headers"] = dict(request.headers)
        seen["timeout"] = timeout
        raise urllib.error.HTTPError(
            request.full_url, 500, "Internal Server Error", {}, None
        )

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    report = fetch_reactions(REPO)

    assert seen["headers"]["Authorization"] == "Bearer ghp-not-a-real-token"
    assert seen["timeout"] == TIMEOUT
    assert report.error == "HTTP_500"
    assert "ghp-not-a-real-token" not in report.detail
    assert "Bearer" not in report.detail


def test_a_repository_that_is_not_owner_name_is_refused_before_any_request():
    def never(url, headers):
        raise AssertionError("no request should be made")

    report = fetch_reactions("not a repo", never)

    assert report.error == "BAD_REPO"
    assert report.pages == 0
    assert "owner/name" in report.detail


def fixed(monkeypatch, report):
    monkeypatch.setattr(
        reactions_module, "fetch_reactions", lambda repo, transport=None: report
    )


def test_reactions_prints_the_counts_beside_the_ballots(monkeypatch, tmp_path):
    write_ballot(tmp_path, "sandy", [("mission-replay", 1), ("pc-at-launch", 2)])
    fixed(
        monkeypatch,
        ReactionReport(
            issues=(
                IssueReactions(7, "Replay the missions", 12, 1, "mission-replay"),
                IssueReactions(41, "Bring back the stunt plane", 7, 0),
            ),
            pages=1,
        ),
    )

    code, output = run(wishlists=tmp_path)

    assert code == 0
    assert "2 issues labelled proposal, 1 page read" in output
    assert "mission-replay" in output
    assert "12" in output
    assert "Unlinked issues" in output
    assert "#41" in output
    assert "no 'Proposal:' line" in output


def test_reactions_json_keeps_the_ballot_rank(monkeypatch, tmp_path):
    write_ballot(tmp_path, "sandy", [("mission-replay", 1), ("pc-at-launch", 2)])
    fixed(
        monkeypatch,
        ReactionReport(
            issues=(
                IssueReactions(7, "Replay the missions", 12, 1, "mission-replay"),
                IssueReactions(41, "Bring back the stunt plane", 7, 0),
            ),
            pages=1,
        ),
    )

    code, output = run("--json", wishlists=tmp_path)
    payload = json.loads(output)

    assert code == 0
    assert payload["repo"] == REPO
    assert payload["rows"][0]["id"] == "mission-replay"
    assert payload["rows"][0]["rank"] == 1
    assert payload["rows"][0]["points"] == 25
    assert payload["rows"][0]["thumbs_up"] == 12
    assert payload["unlinked"][0]["number"] == 41
    assert payload["unlinked"][0]["proposal_id"] is None


def test_reactions_with_a_bad_repository_exits_2(tmp_path):
    out = io.StringIO()
    code = main(
        ["--dir", str(PROPOSALS_DIR), "reactions", "--repo", "not a repo"], out=out
    )

    assert code == 2
    assert "owner/name" in out.getvalue()
