from datetime import date

from gta7_wishlist import Evidence, Proposal, review

TODAY = date(2026, 12, 13)


def wish(proposal_id, *checked_on, status="open"):
    return Proposal(
        id=proposal_id,
        title=f"The {proposal_id} wish",
        category="world",
        problem="What GTA 6 does today, written out at some length.",
        proposal="What the next game could do instead, written out.",
        status=status,
        evidence=tuple(
            Evidence(url=f"https://example.com/{moment}", checked_on=moment)
            for moment in checked_on
        ),
    )


def test_the_newest_evidence_date_is_the_one_counted():
    report = review([wish("one", "2026-06-01", "2026-12-01")], today=TODAY)

    assert [row.checked_on for row in report.fresh] == ["2026-12-01"]
    assert report.fresh[0].age == 12


def test_the_window_edge_is_still_fresh_and_one_day_past_it_is_not():
    report = review(
        [wish("inside", "2026-12-03"), wish("outside", "2026-12-02")],
        max_age=10,
        today=TODAY,
    )

    assert [row.id for row in report.fresh] == ["inside"]
    assert [row.id for row in report.stale] == ["outside"]


def test_evidence_without_a_readable_date_is_kept_apart():
    report = review([wish("undated", "soon")], today=TODAY)

    assert [row.id for row in report.undated] == ["undated"]
    assert report.undated[0].checked_on == ""
    assert report.undated[0].age == 0


def test_addressed_and_declined_wishes_are_left_out():
    proposals = [
        wish("open-one", "2026-12-01"),
        wish("addressed-one", "2026-01-01", status="addressed"),
        wish("declined-one", "2026-01-01", status="declined"),
    ]

    report = review(proposals, today=TODAY)

    assert report.settled == 2
    assert [row.id for row in report.fresh] == ["open-one"]
    assert report.stale == ()


def test_the_oldest_wish_is_reported_first():
    proposals = [wish("newer", "2026-10-01"), wish("older", "2026-02-01")]

    report = review(proposals, max_age=7, today=TODAY)

    assert [row.id for row in report.stale] == ["older", "newer"]


def test_every_evidence_url_is_listed_for_a_re_check():
    report = review(
        [wish("two-urls", "2026-01-01", "2026-02-01")], max_age=7, today=TODAY
    )

    assert report.stale[0].urls == (
        "https://example.com/2026-01-01",
        "https://example.com/2026-02-01",
    )


def test_the_window_is_reported_back():
    assert review([], max_age=30, today=TODAY).max_age == 30
