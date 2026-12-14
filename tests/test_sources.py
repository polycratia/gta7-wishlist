from pathlib import Path

from gta7_wishlist import load_all
from gta7_wishlist.model import Evidence, Proposal
from gta7_wishlist.sources import host_of, is_official, review_sources

PROPOSALS_DIR = Path(__file__).resolve().parent.parent / "proposals"


def wish(proposal_id, *evidence):
    return Proposal(
        id=proposal_id,
        title=f"The wish called {proposal_id}",
        category="world",
        status="open",
        problem="What GTA 6 does today, written out at some length.",
        proposal="What the next game could do instead, at some length.",
        evidence=tuple(
            Evidence(url=url, checked_on=checked_on) for url, checked_on in evidence
        ),
    )


def test_host_drops_the_scheme_and_the_www():
    assert host_of("https://www.rockstargames.com/gta-vi") == "rockstargames.com"
    assert host_of("rockstargames.com") == "rockstargames.com"
    assert host_of("") == ""


def test_official_hosts_are_told_apart():
    assert is_official("https://www.rockstargames.com/newswire") is True
    assert is_official("store.playstation.com") is True
    assert is_official("rockstargames.com.example.com") is False
    assert is_official("") is False


def test_one_host_collects_every_wish_that_cites_it():
    report = review_sources(
        [
            wish("first", ("https://www.example.com/a", "2026-11-20")),
            wish("second", ("https://example.com/b", "2026-12-01")),
        ]
    )

    assert len(report.sources) == 1
    source = report.sources[0]
    assert source.host == "example.com"
    assert source.wishes == ("first", "second")
    assert source.links == 2
    assert source.newest == "2026-12-01"
    assert source.oldest == "2026-11-20"
    assert report.links == 2
    assert report.official_links == 0


def test_the_widest_host_comes_first():
    report = review_sources(
        [
            wish("first", ("https://one.example/a", "2026-11-20")),
            wish("second", ("https://two.example/b", "2026-11-20")),
            wish("third", ("https://two.example/c", "2026-11-20")),
        ]
    )

    assert [source.host for source in report.sources] == ["two.example", "one.example"]


def test_an_official_link_is_counted_apart():
    report = review_sources(
        [
            wish(
                "patched",
                ("https://www.rockstargames.com/newswire/article/x", "2026-12-01"),
                ("https://www.example.com/write-up", "2026-12-01"),
            )
        ]
    )

    assert report.links == 2
    assert report.official_links == 1
    assert [source.official for source in report.sources] == [False, True] or [
        source.official for source in report.sources
    ] == [True, False]


def test_a_wish_with_no_evidence_is_kept_apart():
    report = review_sources([wish("nothing-to-read")])

    assert report.sources == ()
    assert report.wishes == 1
    assert report.unsourced == ("nothing-to-read",)


def test_the_shipped_wishes_lean_on_four_hosts():
    report = review_sources(load_all(PROPOSALS_DIR))

    assert report.wishes == 3
    assert report.links == 4
    assert report.unsourced == ()
    assert [source.host for source in report.sources] == [
        "g2a.com",
        "pcgamer.com",
        "pcguide.com",
        "redbull.com",
    ]
    assert report.official_links == 0
