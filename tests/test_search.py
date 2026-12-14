from gta7_wishlist import Proposal, search
from gta7_wishlist.search import ELLIPSIS, SNIPPET_WIDTH, terms

LONG_PROBLEM = (
    "The radio in GTA 6 cuts out as soon as a cutscene begins and the song "
    "restarts from the top afterwards, which makes a long drive with the "
    "needle word somewhere in the middle of a very long paragraph of text "
    "hard to read in one line."
)


def wish(
    proposal_id,
    title,
    problem="A problem written out at length so it reads like one.",
    proposal="A proposal.",
    tags=(),
):
    return Proposal(
        id=proposal_id,
        title=title,
        category="world",
        problem=problem,
        proposal=proposal,
        status="open",
        tags=tuple(tags),
    )


def test_terms_lowercases_splits_and_drops_repeats():
    assert terms("  Mission   REPLAY mission ") == ("mission", "replay")


def test_terms_of_a_blank_query_is_empty():
    assert terms("   ") == ()


def test_a_blank_query_matches_nothing():
    assert search([wish("a-wish", "A title")], "   ") == ()


def test_every_term_has_to_be_found():
    wishes = [wish("radio-under-cutscenes", "Keep the radio playing under cutscenes")]

    assert [row.id for row in search(wishes, "radio cutscenes")] == [
        "radio-under-cutscenes"
    ]
    assert search(wishes, "radio helicopter") == ()


def test_a_title_hit_outranks_a_body_hit():
    wishes = [
        wish("in-the-body", "Something else", problem="The radio is the problem."),
        wish("in-the-title", "The radio keeps playing"),
    ]

    assert [row.id for row in search(wishes, "radio")] == [
        "in-the-title",
        "in-the-body",
    ]


def test_tags_are_searched():
    wishes = [wish("tagged", "A title that says nothing", tags=("chapter-select",))]

    assert [row.id for row in search(wishes, "chapter")] == ["tagged"]


def test_the_search_is_case_insensitive():
    wishes = [wish("pc-at-launch", "Announce the PC date")]

    assert [row.id for row in search(wishes, "pc")] == ["pc-at-launch"]


def test_a_short_field_is_quoted_whole():
    hits = search([wish("short", "Keep the radio playing")], "radio")[0].hits

    assert [hit.field for hit in hits] == ["title"]
    assert hits[0].snippet == "Keep the radio playing"


def test_a_hit_names_the_field_and_quotes_the_text_around_it():
    wishes = [wish("long", "A title that says nothing", problem=LONG_PROBLEM)]

    hits = search(wishes, "needle")[0].hits

    assert [hit.field for hit in hits] == ["problem"]
    assert "needle" in hits[0].snippet
    assert hits[0].snippet.startswith(ELLIPSIS)
    assert hits[0].snippet.endswith(ELLIPSIS)
    assert len(hits[0].snippet) <= SNIPPET_WIDTH + 2 * len(ELLIPSIS)
