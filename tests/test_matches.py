from gta7_wishlist import UpdateMatch, UpdateReport, match_all, match_update
from gta7_wishlist.matches import DEFAULT_LIMIT
from gta7_wishlist.model import Proposal, Update

SUMMARY = "Adds mission replay to the pause menu for finished story missions."
CLOSE_TITLE = "Replay any finished story mission from the pause menu"


def _update(update_id="gta6-1-02", summary=SUMMARY, version="1.02"):
    return Update(
        id=update_id, version=version, released_on="2026-12-10", summary=summary
    )


def _proposal(proposal_id, title, *, status="open", addressed_by=None):
    return Proposal(
        id=proposal_id,
        title=title,
        category="missions",
        problem=title,
        proposal=title,
        status=status,
        addressed_by=addressed_by,
    )


REPLAY = _proposal(
    "mission-replay", "Ship mission replay and chapter select on day one"
)
PC = _proposal("pc-at-launch", "Announce the PC date together with the console date")


def test_the_closest_open_wish_comes_first():
    report = match_update(_update(), [PC, REPLAY])

    assert [row.id for row in report.candidates] == ["mission-replay"]
    assert isinstance(report.candidates[0], UpdateMatch)
    assert report.candidates[0].score > 0
    assert report.update_id == "gta6-1-02"
    assert report.version == "1.02"
    assert report.released_on == "2026-12-10"
    assert report.summary == SUMMARY


def test_a_wish_sharing_no_wording_is_dropped():
    report = match_update(_update(), [PC])

    assert report.candidates == ()


def test_settled_wishes_are_not_candidates():
    declined = _proposal("replay-declined", CLOSE_TITLE, status="declined")
    elsewhere = _proposal(
        "replay-elsewhere",
        CLOSE_TITLE,
        status="addressed",
        addressed_by="gta6-1-01",
    )

    report = match_update(_update(), [declined, elsewhere, REPLAY])

    assert [row.id for row in report.candidates] == ["mission-replay"]
    assert report.already == ()


def test_a_wish_pointing_at_the_update_is_kept_apart():
    recorded = _proposal(
        "replay-recorded",
        CLOSE_TITLE,
        status="addressed",
        addressed_by="gta6-1-02",
    )

    report = match_update(_update(), [recorded, REPLAY])

    assert [row.id for row in report.already] == ["replay-recorded"]
    assert report.already[0].status == "addressed"
    assert [row.id for row in report.candidates] == ["mission-replay"]


def test_limit_caps_the_candidates():
    wishes = [_proposal(f"replay-{index}", CLOSE_TITLE) for index in range(4)]

    assert len(match_update(_update(), wishes, limit=2).candidates) == 2
    assert len(match_update(_update(), wishes, limit=None).candidates) == 4


def test_the_default_limit_caps_the_candidates():
    wishes = [
        _proposal(f"replay-{index}", CLOSE_TITLE)
        for index in range(DEFAULT_LIMIT + 2)
    ]

    assert len(match_update(_update(), wishes).candidates) == DEFAULT_LIMIT


def test_an_update_without_a_summary_matches_nothing():
    report = match_update(_update(summary=""), [REPLAY, PC])

    assert report.candidates == ()
    assert report.summary == ""


def test_match_all_reports_every_update_in_the_order_given():
    reports = match_all([_update("gta6-1-01"), _update("gta6-1-02")], [REPLAY])

    assert [report.update_id for report in reports] == ["gta6-1-01", "gta6-1-02"]
    assert all(isinstance(report, UpdateReport) for report in reports)
    assert reports[0].candidates[0].id == "mission-replay"
