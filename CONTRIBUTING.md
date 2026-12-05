# Contributing

This is a list of things players want in the next Grand Theft Auto, and every
wish has to be grounded in what GTA 6 does today. That is the one hard rule: a
wish without evidence is a fantasy, and a list of fantasies is not worth
reading.

[docs/faq.md](docs/faq.md) holds the short answers - whether GTA 7 is announced,
what players want most, how voting works. This file is the long version.

## Two ways to add a wish

**A pull request.** Add one file at `proposals/<id>.toml` in the format the
README documents. The id is kebab-case and matches the file name without the
`.toml` suffix, and one wish lives in one file.

**An issue.** You do not have to touch a TOML file to be heard. Open an issue,
put the wish in the issue title, and use the body format below; a maintainer
reads it into a proposal draft with `gta7 intake`.

Either way the wish needs evidence, and either way it is scored against the
wishes that already exist before it is merged.

## File a wish without writing TOML

Open an issue, put the wish in the issue title, and copy this into the body:

```markdown
### What GTA 6 does today

What the game does now, and why it gets in the way. Two or three sentences.

### What the next game should do

What you want instead. One wish per issue.

### Category

world

### Evidence

https://example.com/a-public-page-that-shows-this checked 2026-11-28
```

Notes on that body:

- Keep the four headings. They are matched without case and a trailing colon is
  ignored, so `### category:` is read as `### Category`.
- The category is one of: missions, world, online, controls, performance,
  platforms, progression, accessibility, other.
- Evidence is one link per line, public and `https`, optionally followed by
  `checked YYYY-MM-DD`. Without a date, the day the draft is made is used.
- Only official or clearly published sources. No leaks, no datamined content.
- One wish per issue. Anything that needs the word "and" twice is two wishes.
- Write about the behaviour, not about the people who made it.

## Turn an issue into a proposal

Save the issue with the title on the first line and the body under it, then
read it into a draft (`pip install -e .` first):

```console
$ gta7 intake issue.md
# proposals/keep-the-radio-playing-under-cutscenes.toml

id = "keep-the-radio-playing-under-cutscenes"
title = "Keep the radio playing under cutscenes"
category = "world"
status = "open"
problem = "In GTA 6 the radio cuts out whenever a cutscene begins, and the song restarts from the top afterwards."
proposal = "Keep the current station playing under cutscenes, so a song is never lost to a two-minute conversation."

[[evidence]]
url = "https://www.rockstargames.com/gta-vi"
checked_on = "2026-11-20"
```

`gta7 intake -` reads the issue from standard input instead. The problems are
printed under the draft and the command exits 1 when there is at least one: a
missing section, a category outside the list, or evidence without a public
`https` link. Nothing missing is filled in by guessing, so a gap stays visible
in the draft:

```console
$ gta7 intake issue.md
...
the issue has no '### Evidence' section
$ echo $?
1
```

The same from Python:

```python
from gta7_wishlist import parse_issue, render_toml

draft, problems = parse_issue(title, body)
print(render_toml(draft))
```

Everything in an issue is untrusted text. HTML comments and tags are removed,
the text reaches the file only as escaped TOML strings, and a line that reads
like an instruction is data like any other line.

Save a clean draft as `proposals/<id>.toml`, where the id is the one in the
first line of the output.

## What counts as evidence

Evidence is a public page that shows how GTA 6 behaves today: an official
Rockstar Games page or newswire post, a platform store page, the patch notes of
a title update, or a published article or video that documents the behaviour.
One link is enough, and a second helps when two sources disagree on a detail.

What does not count:

- Leaks, and anything from a build that is not released.
- Datamined files: extracted scripts, unused assets, strings pulled out of the
  game data.
- Private screenshots of other people - a direct message, a closed channel,
  somebody's unpublished clip. If a reader cannot open it, it is not evidence.
- A page that holds only an opinion about the game, with nothing in it about
  what the game actually does.

Every url has to be public and `https`, and `checked_on` is the day you last
looked at the page. For a file in `updates/`, only official sources count: a
Rockstar Games newswire post or the patch notes on a platform store page.

## How duplicates are handled

Two people filing the same wish split the votes, so a near-duplicate is closed
instead of merged. Score your wish against the ones that exist first:

```console
$ gta7 similar mission-replay
0.54  replay-finished-missions  Replay finished story missions from a menu  (possible duplicate)
```

`gta7 check` compares every pair and prints a warning at or above `0.45`, and
`gta7 check --strict` turns that warning into a failure. When an existing wish
scores close, edit that file instead of adding a second one: a sentence added to
the wish that already exists keeps the votes it has.

Two wishes that read alike but ask for different things declare each other with
`not_duplicate_of`, and the declaration has to exist on both sides or
`gta7 check` reports it as a problem.

## Add your ballot

Your own ranked list is your ballot. Build it with `gta7 pick`, `gta7 move` and
`gta7 drop`, then open a pull request that adds it as
`wishlists/<your-handle>.toml`. The file name is your GitHub handle and there is
one file per handle: nothing proves a handle belongs to a player, so this is a
poll of the people who sent a file, not a measurement of what every GTA 6
player wants.

Ranks run `1..n` with no gaps and no repeats, a ballot holds at most 25 picks,
and rank 1 is worth 25 points down to 1 point for rank 25. One gap, one repeat,
or a handle that does not match the file name rejects the whole file.

## Thumbs on an issue

A thumbs up on an issue is a second signal, reported beside the ballots and
never mixed into the ranking. For those counts to reach a wish, the issue has
to name it on one line of its body:

```markdown
Proposal: mission-replay
```

`gta7 reactions --repo owner/name` reads every issue labelled `proposal` and
prints the counts next to the standings; an issue without that line, or with an
id that is not in `proposals/`, is listed as unlinked.

## Before you open a pull request

Run these from the repository root, after `pip install -e .`:

```console
$ gta7 check --strict
$ pytest -q
$ gta7 board --write
$ gta7 export --write
```

- `gta7 check --strict` reports every format problem and fails on a possible
  duplicate pair.
- `pytest -q` runs the tests, including the ones that compare the generated
  documents against the committed copies.
- `gta7 board --write` rewrites `docs/leaderboard.md` and the board block in
  the README.
- `gta7 export --write` rewrites `data/wishlist.json` and `llms.txt`.

A ballot or a title update also changes the generated reports, so run
`gta7 digest --write` and rewrite `docs/faq.md` with `render_faq()` when the
counts behind `docs/digest.md` or `docs/faq.md` change.
