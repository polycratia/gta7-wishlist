from gta7_wishlist import Proposal, search
from gta7_wishlist.search import terms


def wish(wish_id, problem):
    return Proposal(
        id=wish_id,
        title=f"A wish called {wish_id}",
        category="missions",
        status="open",
        problem=problem,
        proposal="What the next game could do instead, at some length.",
    )


def ids(matches):
    return [match.id for match in matches]


def test_quoted_words_are_one_term():
    assert terms('"Chapter  Select" menu') == ("chapter select", "menu")


def test_unquoted_words_stay_separate_terms():
    assert terms("Chapter select chapter") == ("chapter", "select")


def test_an_unclosed_quote_is_read_as_plain_words():
    assert terms('"chapter select') == ("chapter", "select")


def test_empty_quotes_hold_no_term():
    assert terms('"" "  "') == ()
    assert search([wish("one", "Anything at all.")], '""') == ()


def test_a_phrase_only_finds_the_words_side_by_side():
    wishes = [
        wish("one", "There is no chapter select in the menu."),
        wish("two", "Players cannot select a finished chapter."),
    ]

    assert ids(search(wishes, "chapter select")) == ["one", "two"]
    assert ids(search(wishes, '"chapter select"')) == ["one"]


def test_a_phrase_and_a_word_both_have_to_match():
    wishes = [
        wish("one", "There is no chapter select in the menu."),
        wish("two", "There is no chapter select anywhere."),
    ]

    assert ids(search(wishes, '"chapter select" menu')) == ["one"]


def test_a_phrase_matches_across_a_line_break():
    wishes = [wish("one", "There is no chapter\n  select in the menu.")]

    assert ids(search(wishes, '"chapter select"')) == ["one"]


def test_the_snippet_quotes_the_whole_phrase():
    padding = "The story runs on for a long time before this. " * 4
    wishes = [wish("one", f"{padding}There is no chapter select here. {padding}")]

    (match,) = search(wishes, '"chapter select"')

    assert [hit.field for hit in match.hits] == ["problem"]
    assert "chapter select" in match.hits[0].snippet
