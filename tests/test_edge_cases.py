"""Edge cases and failure modes of the reports added most recently."""

from datetime import date

from gta7_wishlist import (
    Evidence,
    Proposal,
    Update,
    filter_since,
    review,
    review_tags,
    search,
    status_report,
    with_tag,
)
from gta7_wishlist.search import ELLIPSIS, SNIPPET_WIDTH
from gta7_wishlist.sources import host_of, is_official, review_sources
from gta7_wishlist.tags import tag_key

TODAY = date(2026, 12, 13)

LONG_START = (
    "Needle is the first word of a problem that keeps running well past the "
    "width of one snippet, so the quote has to be cut somewhere after it."
)


def wish(
    wish_id,
    *,
    title=None,
    category="world",
    status="open",
    problem="What GTA 6 does today, written out at some length.",
    proposal="What the next game could do instead, at some length.",
    tags=(),
    evidence=(),
    addressed_by=None,
):
    return Proposal(
        id=wish_id,
        title=f"The wish called {wish_id}" if title is None else title,
        category=category,
        status=status,
        problem=problem,
        proposal=proposal,
        tags=tuple(tags),
        addressed_by=addressed_by,
        evidence=tuple(
            Evidence(url=url, checked_on=checked_on) for url, checked_on in evidence
        ),
    )


def update(update_id="gta6-1-02", version="1.02", released_on="2026-12-10"):
    return Update(
        id=update_id,
        version=version,
        released_on=released_on,
        summary="Adds mission replay to the pause menu for finished missions.",
        evidence=(
            Evidence(
                url="https://www.rockstargames.com/newswire/article/update",
                checked_on="2026-12-11",
            ),
        ),
    )


def test_a_negative_window_is_read_as_zero():
    assert review([], max_age=-5, today=TODAY).max_age == 0


def test_evidence_checked_in_the_future_is_never_aged_below_zero():
    report = review(
        [wish("ahead", evidence=(("https://example.com/a", "2027-02-01"),))],
        today=TODAY,
    )

    assert [row.id for row in report.fresh] == ["ahead"]
    assert report.fresh[0].checked_on == "2027-02-01"
    assert report.fresh[0].age == 0


def test_a_wish_with_no_evidence_has_no_date_to_age():
    report = review([wish("nothing-to-read")], today=TODAY)

    assert [row.id for row in report.undated] == ["nothing-to-read"]
    assert report.undated[0].urls == ()


def test_an_unreadable_date_beside_a_readable_one_is_ignored():
    report = review(
        [
            wish(
                "one",
                evidence=(
                    ("https://example.com/a", "soon"),
                    ("https://example.com/b", "2026-12-01"),
                ),
            )
        ],
        today=TODAY,
    )

    assert report.fresh[0].checked_on == "2026-12-01"
    assert report.fresh[0].urls == (
        "https://example.com/a",
        "https://example.com/b",
    )


def test_an_empty_url_is_left_out_of_the_re_check_list():
    report = review(
        [
            wish(
                "one",
                evidence=(("", "2026-01-01"), ("https://example.com/b", "2026-01-02")),
            )
        ],
        max_age=7,
        today=TODAY,
    )

    assert [row.id for row in report.stale] == ["one"]
    assert report.stale[0].urls == ("https://example.com/b",)


def test_a_status_that_is_not_a_word_counts_as_settled():
    report = review([wish("odd", status=None)], today=TODAY)

    assert report.settled == 1
    assert report.fresh == ()
    assert report.undated == ()


def test_two_wishes_checked_on_one_day_are_ordered_by_id():
    proposals = [
        wish("beta", evidence=(("https://example.com/b", "2026-12-01"),)),
        wish("alpha", evidence=(("https://example.com/a", "2026-12-01"),)),
    ]

    report = review(proposals, today=TODAY)

    assert [row.id for row in report.fresh] == ["alpha", "beta"]


def test_a_query_against_no_wish_finds_nothing():
    assert search([], "radio") == ()


def test_the_terms_can_be_spread_across_fields():
    wishes = [wish("spread", title="Keep the radio playing", tags=("cutscenes",))]

    assert [row.id for row in search(wishes, "radio cutscenes")] == ["spread"]


def test_each_field_that_holds_the_term_is_quoted_once():
    wishes = [
        wish(
            "everywhere",
            title="The radio wish",
            tags=("radio",),
            problem="The radio stops in GTA 6, written out at some length.",
            proposal="Keep the radio playing, written out at some length.",
        )
    ]

    match = search(wishes, "radio")[0]

    assert [hit.field for hit in match.hits] == [
        "title",
        "tags",
        "problem",
        "proposal",
    ]
    assert match.score == 7
    assert match.status == "open"


def test_a_hit_at_the_start_is_quoted_without_a_leading_ellipsis():
    hits = search([wish("long-problem", problem=LONG_START)], "needle")[0].hits

    assert [hit.field for hit in hits] == ["problem"]
    assert hits[0].snippet.startswith("Needle")
    assert hits[0].snippet.endswith(ELLIPSIS)
    assert len(hits[0].snippet) <= SNIPPET_WIDTH + len(ELLIPSIS)


def test_a_snippet_folds_the_whitespace_it_quotes():
    hits = search([wish("spaced", title="Keep   the\nradio playing")], "radio")[0].hits

    assert hits[0].snippet == "Keep the radio playing"


def test_two_wishes_with_the_same_score_are_ordered_by_id():
    wishes = [
        wish("beta", title="The radio wish"),
        wish("alpha", title="The radio wish"),
    ]

    assert [row.id for row in search(wishes, "radio")] == ["alpha", "beta"]


def test_host_of_survives_a_url_it_cannot_parse():
    assert host_of("https://[") == ""
    assert host_of(None) == ""
    assert host_of("   ") == ""


def test_host_of_drops_a_trailing_dot_and_the_case():
    assert host_of("https://EXAMPLE.com./page") == "example.com"
    assert host_of("www.example.com/page") == "example.com"


def test_a_console_store_subdomain_is_official_and_a_lookalike_is_not():
    assert is_official("https://store.playstation.com/en-us/concept/x") is True
    assert is_official("https://www.xbox.com/games") is True
    assert is_official("https://notrockstargames.com/newswire") is False


def test_one_wish_citing_a_host_twice_is_counted_once():
    report = review_sources(
        [
            wish(
                "double",
                evidence=(
                    ("https://example.com/a", "2026-11-20"),
                    ("https://example.com/b", "2026-12-01"),
                ),
            )
        ]
    )

    assert report.sources[0].wishes == ("double",)
    assert report.sources[0].links == 2
    assert report.crowded == ()


def test_evidence_without_a_host_leaves_the_wish_unsourced():
    report = review_sources([wish("blank", evidence=(("", "2026-11-20"),))])

    assert report.sources == ()
    assert report.unsourced == ("blank",)


def test_a_host_with_no_readable_date_reports_no_day():
    report = review_sources(
        [wish("undated", evidence=(("https://example.com/a", "soon"),))]
    )

    assert report.sources[0].newest == ""
    assert report.sources[0].oldest == ""


def test_a_host_cited_by_one_of_two_wishes_is_not_crowded():
    report = review_sources(
        [
            wish("first", evidence=(("https://one.example/a", "2026-11-20"),)),
            wish("second", evidence=(("https://two.example/b", "2026-11-20"),)),
        ]
    )

    assert report.crowded == ()


def test_tag_key_leaves_a_short_word_and_a_double_s_alone():
    assert tag_key("abs") == "abs"
    assert tag_key("progress") == "progress"
    assert tag_key(None) == ""
    assert tag_key(7) == ""


def test_a_tag_that_is_not_text_is_dropped():
    report = review_tags([wish("one", tags=(5, "menus")), wish("two", tags=(None,))])

    assert [tag.name for tag in report.tags] == ["menus"]
    assert report.untagged == ("two",)


def test_the_widest_tag_comes_first_then_the_name():
    report = review_tags(
        [
            wish("one", tags=("menus", "replay")),
            wish("two", tags=("menus",)),
            wish("three", tags=("menus", "audio")),
        ]
    )

    assert [tag.name for tag in report.tags] == ["menus", "audio", "replay"]
    assert report.tags[0].wishes == ("one", "three", "two")


def test_two_spellings_stay_two_tags_while_the_variant_is_reported():
    report = review_tags(
        [wish("one", tags=("chapter-select",)), wish("two", tags=("Chapter Select",))]
    )

    assert [tag.name for tag in report.tags] == ["Chapter Select", "chapter-select"]
    assert report.variants == (("Chapter Select", "chapter-select"),)


def test_a_tag_on_a_wish_without_a_category_lists_no_category():
    report = review_tags([wish("one", category="", tags=("menus",))])

    assert report.tags[0].categories == ()


def test_with_tag_matches_the_singular_and_the_plural():
    assert [found.id for found in with_tag([wish("one", tags=("menu",))], "menus")] == [
        "one"
    ]
    assert with_tag([], "menus") == ()


def test_filter_since_without_a_readable_date_keeps_nothing():
    report = status_report(
        [
            wish(
                "replayed",
                status="addressed",
                addressed_by="gta6-1-02",
                evidence=(("https://example.com/a", "2026-11-22"),),
            )
        ],
        [update()],
        today=TODAY,
    )

    assert [row.id for row in report.addressed] == ["replayed"]

    narrowed = filter_since(report, "soon")

    assert narrowed.addressed == ()
    assert narrowed.updates == ()


def test_the_release_day_itself_is_inside_the_window():
    report = status_report(
        [
            wish("still-open", evidence=(("https://example.com/a", "2026-11-22"),)),
            wish(
                "replayed",
                status="addressed",
                addressed_by="gta6-1-02",
                evidence=(("https://example.com/b", "2026-11-22"),),
            ),
        ],
        [update()],
        today=TODAY,
    )

    on_the_day = filter_since(report, date(2026, 12, 10))
    the_day_after = filter_since(report, "2026-12-11")

    assert [row.id for row in on_the_day.addressed] == ["replayed"]
    assert [item.id for item in on_the_day.updates] == ["gta6-1-02"]
    assert on_the_day.still_open == ()
    assert the_day_after.addressed == ()
    assert the_day_after.updates == ()


def test_an_update_older_than_the_evidence_leaves_no_negative_count():
    report = status_report(
        [
            wish(
                "early",
                status="addressed",
                addressed_by="gta6-1-01",
                evidence=(("https://example.com/a", "2026-12-01"),),
            )
        ],
        [update("gta6-1-01", "1.01", "2026-11-01")],
        today=TODAY,
    )

    assert report.addressed[0].released_on == "2026-11-01"
    assert report.addressed[0].days_open == 0


def test_an_update_without_a_text_id_matches_no_wish():
    report = status_report(
        [
            wish(
                "claimed",
                status="addressed",
                addressed_by="102",
                evidence=(("https://example.com/a", "2026-11-22"),),
            )
        ],
        [update(102)],
        today=TODAY,
    )

    assert [row.id for row in report.unmatched] == ["claimed"]
    assert report.addressed == ()
    assert len(report.updates) == 1
