from gta7_wishlist import Proposal, review_tags, with_tag
from gta7_wishlist.tags import tag_key


def wish(wish_id, category="world", tags=()):
    return Proposal(
        id=wish_id,
        title=f"A wish called {wish_id}",
        category=category,
        status="open",
        problem="What GTA 6 does today, written out at some length.",
        proposal="What the next game could do instead, at some length.",
        tags=tuple(tags),
    )


def test_each_tag_carries_the_wishes_behind_it():
    report = review_tags(
        [
            wish("one", "missions", ["replay", "menus"]),
            wish("two", "world", ["menus"]),
        ]
    )

    assert report.wishes == 2
    assert [tag.name for tag in report.tags] == ["menus", "replay"]
    assert report.tags[0].wishes == ("one", "two")
    assert report.tags[0].categories == ("missions", "world")
    assert report.untagged == ()


def test_two_spellings_of_one_tag_are_grouped():
    report = review_tags(
        [
            wish("one", tags=["chapter-select"]),
            wish("two", tags=["Chapter_Select"]),
            wish("three", tags=["menus"]),
        ]
    )

    assert report.variants == (("Chapter_Select", "chapter-select"),)


def test_one_spelling_raises_no_variant():
    report = review_tags([wish("one", tags=["menus"]), wish("two", tags=["menus"])])

    assert report.variants == ()


def test_a_wish_with_no_tag_is_listed_apart():
    report = review_tags([wish("one"), wish("two", tags=["", "  "])])

    assert report.untagged == ("one", "two")
    assert report.tags == ()


def test_a_tag_written_twice_counts_once_per_wish():
    report = review_tags([wish("one", tags=["menus", "menus "])])

    assert len(report.tags) == 1
    assert report.tags[0].wishes == ("one",)


def test_with_tag_finds_the_other_spelling():
    wishes = [wish("one", tags=["missions"]), wish("two", tags=["menus"])]

    assert [found.id for found in with_tag(wishes, "Mission")] == ["one"]
    assert with_tag(wishes, "   ") == ()


def test_tag_key_ignores_case_separator_and_plural():
    assert tag_key("Chapter_Select") == "chapter-select"
    assert tag_key("missions") == "mission"
    assert tag_key("difficulties") == "difficulty"
    assert tag_key("  ") == ""
