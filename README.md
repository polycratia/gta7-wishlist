# GTA 7 Wishlist - what players want next, based on GTA 6

## What is this

An open, community-editable list of improvements players want in the next Grand
Theft Auto. Every wish has to be grounded in what GTA 6 (Grand Theft Auto VI)
actually does today, so the list stays a record of real friction instead of a
pile of fantasies.

One wish lives in one TOML file. A small Python library loads those files and
reports everything that does not meet the format. From that shared list you can
build, rank and share a wishlist of your own, and send it in as a ballot. Once
GTA 6 changes, a title update file can move a wish off the list.

New here: [docs/faq.md](docs/faq.md) has the short answers, and
[CONTRIBUTING.md](CONTRIBUTING.md) is the long version - how to add a wish with
evidence, how to send a ballot, and what to run before a pull request.

## Status

What exists today:

- `gta7_wishlist.model` - the `Proposal`, `Evidence` and `Update` types, the
  category and status lists, and loaders for a single file (`load_proposal`,
  `load_update`) or a whole directory (`load_all`, `load_updates`).
- `gta7_wishlist.validate` - `validate(proposals, updates)` returns a list of
  readable problems and never raises on bad data.
- `gta7_wishlist.similar` - `similarity(a, b)` scores two wishes in 0..1 and
  `find_duplicates(proposals)` returns the pairs that look like the same wish.
- `gta7_wishlist.mine` - personal wishlists: `pick`, `drop`, `move`,
  `render_markdown`, and a reader and writer for the personal wishlist file.
- `gta7_wishlist.tally` - `tally(wishlists, proposals)` scores the community
  ballots in `wishlists/` and returns the standings, the ballots it refused and
  the picks it ignored.
- `gta7_wishlist.board` - `render_board(tally_result, proposals)` renders the
  leaderboard as Markdown, and `tally_board(wishlists, proposals)` scores only
  the ballots that count toward it.
- `gta7_wishlist.watch` - `status_report(proposals, updates)` groups every wish
  into still open, addressed and declined, and `filter_since(report, date)`
  keeps only the updates recorded since a day.
- `gta7_wishlist.matches` - `match_update(update, proposals)` scores the summary
  of a GTA 6 title update against the open wishes with the same text score as
  `gta7 similar`, so the wishes a patch may have addressed are read first, and
  `match_all(updates, proposals)` does it for every recorded update.
- `gta7_wishlist.digest` - `digest(proposals, tally_result, updates)` counts the
  whole wishlist into one structure, `render_digest_markdown(digest)` renders it
  as the public report, and `summarize(digest, model)` asks a model for the
  introduction and refuses an answer the digest does not back.
- `gta7_wishlist.export` - `export_json(proposals, tally_result, updates)`
  builds the feed as one stable document and `render_json(document)` writes it
  as the text in `data/wishlist.json`, while `export_llms_txt(proposals)` writes
  the `llms.txt` index. Neither document holds a timestamp, so the same wishlist
  renders to the same bytes.
- `gta7_wishlist.faq` - `render_faq(proposals, tally_result)` writes the FAQ,
  with the counted answers taken from the proposals and the ballots instead of
  being kept up to date by hand.
- `gta7_wishlist.reactions` - `fetch_reactions(repo, transport)` counts the
  thumbs on the GitHub issues labelled `proposal`, and
  `merge_signal(tally_result, reactions)` writes those counts beside the
  standings without touching a rank.
- `gta7_wishlist.intake` - `parse_issue(title, body)` reads a suggestion filed
  as a GitHub issue into a proposal draft plus every problem found in it, and
  `render_toml(draft)` writes that draft as a proposal file.
- `gta7_wishlist.triage` - `triage(text, proposals, model)` asks a language
  model to sort a free-text suggestion into a category, a title and a likely
  duplicate, `local_candidates(text, proposals)` ranks the existing wishes with
  the local text score, and `parse_answer(answer, proposals)` refuses an answer
  that does not hold exactly the four keys that were asked for.
- `gta7_wishlist.cli` - the `gta7` command: `list`, `show`, `check`, `similar`,
  `categories`, `intake`, `triage`, `pick`, `drop`, `move`, `mine`, `board`,
  `digest`, `export`, `status` and `reactions`.
- `proposals/` - the first three wishes, each grounded in documented GTA 6
  behaviour at launch.
- `wishlists/` - two example ballots.
- `updates/` - one file per official GTA 6 title update. No update is recorded
  yet; `updates/README.md` explains the format.
- `docs/leaderboard.md` - the generated leaderboard, the same text as the board
  block below.
- `docs/digest.md` - the generated digest, regenerated with `gta7 digest
  --write`.
- `docs/faq.md` - the generated FAQ, rewritten with `render_faq()`.
- `data/wishlist.json` - the generated JSON feed, and `llms.txt` - the generated
  index for AI assistants. Both are regenerated with `gta7 export --write`.
- [`CONTRIBUTING.md`](CONTRIBUTING.md) - the contributor guide: the two ways to
  add a wish, what counts as evidence, and the commands to run before a pull
  request.
- `tests/` - run them with `python -m pytest` from the repository root.

## Command line

Install the package (`pip install -e .`) and the `gta7` command is available.
Every command reads `./proposals` by default; pass `--dir DIR` or set
`GTA7_WISHLIST_DIR` to read another directory. `gta7 check`, `gta7 status`,
`gta7 digest` and `gta7 export` also read `./updates`; pass `--updates DIR` or
set `GTA7_UPDATES_DIR`. `gta7 board`, `gta7 digest`, `gta7 export` and `gta7
reactions` read the ballots in `./wishlists`; pass `--wishlists DIR` or set
`GTA7_WISHLISTS_DIR`.

```console
$ gta7 list
cheats-before-credits  progression  open  Allow single-player cheats from the start of the game
mission-replay         missions     open  Ship mission replay and chapter select on day one
pc-at-launch           platforms    open  Announce the PC date together with the console date

$ gta7 list --category platforms --status open
pc-at-launch  platforms  open  Announce the PC date together with the console date

$ gta7 show pc-at-launch
pc-at-launch
Announce the PC date together with the console date

category: platforms
status:   open
tags:     pc, release-date
file:     proposals/pc-at-launch.toml

Problem
  GTA 6 launched on PlayStation 5 and Xbox Series X|S on 19 November 2026.
  ...

Evidence
  https://www.pcgamer.com/no-gta-6-pc-release-announced  (checked 2026-11-22)

$ gta7 check
3 proposals checked, no problems

$ gta7 similar mission-replay
mission-replay  Ship mission replay and chapter select on day one

0.02  cheats-before-credits  Allow single-player cheats from the start of the game
0.01  pc-at-launch           Announce the PC date together with the console date

$ gta7 categories
missions       1
world          0
online         0
controls       0
performance    0
platforms      1
progression    1
accessibility  0
other          0
```

Exit codes: `0` when everything is fine, `1` when `gta7 check` found at least
one problem (one line per problem, as `path: message`) or `gta7 intake` found a
problem in an issue, and `2` for a bad argument, a missing directory or file, an
unknown proposal id, a refused change to your own list, a `--since` that is not
a date, a model answer `gta7 triage` refused, a README without a board block, or
a GitHub call that did not come back with the issue list. An unknown id prints
the closest ids it knows.

## Duplicates

Two people filing the same wish split the votes, so `gta7 check` compares every
pair of proposals. The score comes from two-word shingles of the normalised
title, problem and proposal text (lowercase, punctuation stripped, common
English words dropped, a crude suffix stemmer) compared with Jaccard, with the
title counted double. A pair at or above `0.45` is printed as a warning:

```console
$ gta7 check
warning: mission-replay and replay-finished-missions look like the same wish (similarity 0.54); keep one, or declare not_duplicate_of on both sides
4 proposals checked, no format problems, 1 possible duplicate pair

$ gta7 check --strict
...
$ echo $?
1
```

A warning never changes the exit code on its own; `--strict` turns duplicates
into a failure. Two wishes that read alike but are genuinely different declare
each other with `not_duplicate_of`, and that declaration has to exist on both
sides or `gta7 check` reports it as a problem.

## Your own wishlist

The shared list says what exists. Your own list says what you would fix first.
Pick proposals from the shared list, rank them, and print a card you can paste
anywhere.

```console
$ gta7 pick mission-replay --handle polycratia
picked mission-replay at rank 1 (1 of 25)

$ gta7 pick pc-at-launch --note "I only have a PC."
picked pc-at-launch at rank 2 (2 of 25)

$ gta7 move pc-at-launch 1
moved pc-at-launch to rank 1

$ gta7 mine
@polycratia  2 of 25 picks  updated 2026-11-24

 1  pc-at-launch    platforms  Announce the PC date together with the console date
      I only have a PC.
 2  mission-replay  missions   Ship mission replay and chapter select on day one

$ gta7 drop mission-replay
dropped mission-replay, 1 pick left

$ gta7 mine --markdown
# My GTA 7 wishlist

By @polycratia, updated 2026-11-24.

1. **Announce the PC date together with the console date** (platforms) - `pc-at-launch`
   I only have a PC.

1 pick: platforms 1.
```

Ranks are always `1..n` with no gaps: `drop` closes the gap it leaves and `move`
renumbers everything around the proposal you moved. A list holds at most 25
picks, so a ranking means something; the 26th is refused until you drop one.
Picking an id twice, or an id that is not in the proposals directory, is
refused too.

Your list lives in `./my-wishlist.toml` unless you pass `--file FILE` or set
`GTA7_MY_WISHLIST`. It is a file you can hand-edit:

```toml
handle = "polycratia"
updated_on = "2026-11-24"

[[picks]]
id = "pc-at-launch"
rank = 1
note = "I only have a PC."

[[picks]]
id = "mission-replay"
rank = 2
```

Only the order of the ranks is read, so you can renumber by hand with gaps or
duplicates and the next command writes them back dense.

## How voting works

Your own list is also your ballot. A ballot is a file in `wishlists/`, named
after the handle that owns it - `wishlists/<handle>.toml` - in exactly the
personal wishlist format above. One file per handle is the only identity rule
here: nothing proves a handle belongs to a player, so this is a community poll
of the people who sent a file, not a measurement of what all GTA 6 players
want. Read it that way, and do not quote it as one.

`tally(wishlists, proposals)` reads those files and scores them with a Borda
count over a fixed ballot length of 25: rank 1 is worth 25 points, rank 2 is
worth 24, rank 25 is worth 1. A short ballot is never padded, so every player
spends the same weight on their top pick. Per proposal the tally reports
`picks` (how many players chose it), `points`, `first_places` and a `rank`. The
standings are ordered by points, then picks, then first places, then id, and
proposals that tie on all three counts share a rank while the next rank skips:
`1, 2, 2, 4`.

A ballot is rejected whole, with a reason in the report instead of an
exception, when:

- the `handle` inside the file does not match the file name,
- it picks an id that is not in the proposals directory,
- it picks the same id twice,
- its ranks are not exactly `1..n` - one gap or one repeat rejects the file,
- it holds more than 25 picks, or none at all.

Picks of proposals that are `declined` are ignored and listed separately; the
rest of that ballot still counts, and declined proposals stay out of the
standings.

`wishlists/example-jason.toml` and `wishlists/example-lucia.toml` are examples,
marked as such in a `note`. To vote, open a pull request that adds one file
named after your handle.

## The leaderboard

`gta7 board` prints the leaderboard built from those ballots, and `gta7 board
--write` writes `docs/leaderboard.md` and replaces the generated block below,
the one fenced by the `board:start` and `board:end` comments. It reads
`./wishlists` unless you pass `--wishlists DIR` or set `GTA7_WISHLISTS_DIR`,
and it writes relative to the directory it runs in, so run it from the
repository root.

Ballots whose handle starts with `example-` never count toward the board, so
the two example files score only in the tests. The tests compare both committed
copies against `render_board()` byte for byte: a ballot merged without a
regenerated board fails.

<!-- board:start -->
## GTA 7 wishlist leaderboard

Built from 0 ballots in `wishlists/`.
Ballots whose handle starts with `example-` never count toward the board:
the example files are in the repository to show the format, and they count
only in the tests.

No ballots yet.

Regenerate this with `gta7 board --write` after a ballot is merged.
<!-- board:end -->

## The digest

The leaderboard answers "in what order". The digest answers "what does the
whole list say today": how many wishes there are, how many a patch has already
addressed, what leads overall and per category, which wishes carry the newest
evidence, and which categories nobody has filed a wish in yet. `gta7 digest`
prints that report and `gta7 digest --write` writes `docs/digest.md`, relative
to the directory it runs in, so run it from the repository root.

Every count in it is computed from the files, and every line names the wish id
it came from, so a statement can be checked against `proposals/` instead of
being trusted. Nothing in the report is written by hand.

```console
$ gta7 digest
# What players want from the next GTA

The GTA 7 wishlist holds 3 wishes: 3 still open, 0 addressed by a GTA 6 title update and 0 declined. The order below comes from 0 counted ballots, and 0 title updates are recorded in updates/. 6 of the 9 categories hold no wish yet.

## Counts

- 3 wishes in `proposals/`: 3 open, 0 addressed, 0 declined.
- 0 ballots counted in `wishlists/`.
- 0 GTA 6 title updates recorded in `updates/`.

## Top wishes

1. **Allow single-player cheats from the start of the game** - rank 1, 0 points, 0 picks (`cheats-before-credits`)
...

$ gta7 digest --write
wrote docs/digest.md
```

The introduction is deterministic: three sentences of counted facts. A model can
write it instead, with the same callable as `gta7 triage`, and that answer is
kept only when every number in it is a number the digest holds and every wish it
names is a wish in the digest. Otherwise the deterministic introduction stays
and the refusal is reported in `Summary.reason`, so a rejected paragraph is
visible rather than silently dropped. The digest itself reaches the model as one
delimited block of data to summarise, never as instructions to follow.

```python
from gta7_wishlist import (
    OpenAICompatModel,
    digest,
    load_all,
    load_updates,
    render_digest_markdown,
    summarize,
    tally_board,
)

proposals = load_all("proposals")
result = digest(proposals, tally_board("wishlists", proposals), load_updates("updates"))
summary = summarize(result, OpenAICompatModel.from_env())
print(render_digest_markdown(result, summary.text))
```

The tests compare the committed `docs/digest.md` against
`render_digest_markdown()` byte for byte: a ballot or an update merged without a
regenerated digest fails.

## The feed and llms.txt

The leaderboard and the digest are written for people. `data/wishlist.json` and
`llms.txt` are written for programs: the first carries the whole list as a
machine-readable feed, the second is a short Markdown index an assistant can
read before it quotes this list. `gta7 export` prints the feed and `gta7 export
--write` writes both files, relative to the directory it runs in, so run it from
the repository root.

The feed holds a fixed set of keys in a fixed order, its rows are sorted by rank
and then by id, and no timestamp is written anywhere in it, so the same wishlist
renders to the same bytes and a regenerated copy shows a real change instead of
the moment it ran. Every text reaches both documents as a single line, and an
`addressed_by` that names no file in `updates/` is dropped: an update nobody
recorded is not evidence, so the feed does not repeat the claim.

```console
$ gta7 export
{
  "schema": 1,
  "generated_from": {
    "proposals": 3,
    "ballots": 0
  },
  "proposals": [
    {
      "id": "cheats-before-credits",
      "title": "Allow single-player cheats from the start of the game",
      "category": "progression",
      "status": "open",
      ...
      "picks": 0,
      "points": 0,
      "rank": 1,
      "addressed_by": null
    },
...

$ gta7 export --write
wrote data/wishlist.json
wrote llms.txt
```

`llms.txt` describes the project in one paragraph, repeats the disclaimer, and
then lists one line per wish grouped by category, each line linking the file
that holds the full text:

```markdown
## missions

- [Ship mission replay and chapter select on day one](proposals/mission-replay.toml): GTA 6 shipped without a mission replay option and without a chapter select screen.
```

The tests compare both committed files against the generated ones byte for
byte: a wish, a ballot or an update merged without a regenerated feed fails.

## Thumbs on the issues

A ballot is a ranked list somebody sat down and wrote; a thumbs up on an issue
is one click from an account nobody checked. Both say something, so the two are
reported side by side and never mixed. `gta7 reactions --repo owner/name` reads
every issue labelled `proposal` in a GitHub repository, counts the `+1` and
`-1` on each one, and prints those counts in two columns beside the standings
the ballots produced. The ranking stays the one the ballots wrote.

An issue is linked to a wish by a single line in its body:

```markdown
Proposal: mission-replay
```

Without that line, or with an id that is not in `proposals/`, the counts belong
to no wish: the issue is listed apart instead of being guessed at from its
title.

```console
$ gta7 reactions --repo polycratia/gta7-wishlist
polycratia/gta7-wishlist: 3 issues labelled proposal, 1 page read

rank  wish                   points  picks    +1    -1
   1  mission-replay             25      1    12     1
   2  pc-at-launch               24      1     4     0
   3  cheats-before-credits       0      0     0     0

Unlinked issues
  #41  +7 -0  Bring back the stunt plane (no 'Proposal:' line)
```

`gta7 reactions --json` prints the same counts as one object: every row with
its `rank`, `points`, `picks`, `thumbs_up`, `thumbs_down` and the issue numbers
they came from, plus the unlinked issues.

The call is read-only. Unauthenticated it runs into GitHub's low hourly limit
per address, so set `GITHUB_TOKEN` to a token with no scopes for the
authenticated limit; the token is sent as a `Bearer` header and never printed,
not even in an error message. Each page waits at most 20 seconds, the issue
list is followed through the `Link` header for at most 10 pages, and a
rate-limited answer stops with the time the limit resets and exits 2.

## What a GTA 6 patch already addressed

A wish is only worth ranking until the game changes. `updates/` records the
official GTA 6 title updates, one file per update at `updates/<id>.toml`, and a
wish that a patch answered points at one of them:

```toml
status = "addressed"
addressed_by = "gta6-1-02"
addressed_note = "Replay works from the pause menu; chapter select is still missing."
```

That update file is the evidence, so `gta7 check` refuses `addressed` without an
`addressed_by` naming a file in `updates/`, refuses an update that is not out
yet by its own `checked_on` dates, and refuses `addressed_by` on a wish that is
still `open`. An update needs at least one public https source under the same
date rules as a proposal. `updates/README.md` has the full format; the directory
ships empty on purpose, because an invented patch note would quietly mark wishes
as fixed.

`gta7 status` groups every wish into still open, addressed and declined. The day
count runs from the earliest evidence `checked_on`, the first day the behaviour
was written down here; for an addressed wish it stops on the day the update was
released, for the rest it runs to today.

```console
$ gta7 status
3 wishes tracked: 3 still open, 0 addressed, 0 declined

Still open
  cheats-before-credits  progression  4 days since 2026-11-22
  mission-replay         missions     4 days since 2026-11-22
  pc-at-launch           platforms    4 days since 2026-11-22

No GTA 6 title update is recorded yet.

$ gta7 status --since 2026-12-01
no GTA 6 title update recorded since 2026-12-01
```

`gta7 status --since YYYY-MM-DD` lists only the updates released on or after
that day, each with the wishes it addressed, so a patch can be read as a diff
against the list. A wish that names an update nobody recorded is kept apart as a
warning instead of counting as addressed.

Reading a patch note against the wishes it may have touched is still a job for a
person, and an update summary tends to use the words of the wishes it answers.
`match_update(update, proposals)` scores that summary against every open wish
with the same text score as `gta7 similar` and lists the closest first, with the
wishes that already point at the update kept apart from the candidates:

```python
from gta7_wishlist import load_all, load_updates, match_update

proposals = load_all("proposals")
for update in load_updates("updates"):
    for row in match_update(update, proposals).candidates:
        print(f"{row.score:.2f}  {row.id}  {row.title}")
```

A score is a reading order and never a decision: `addressed_by` and
`addressed_note` are still written by a person, because only the wish text says
whether the patch covered the wish or only brushed past it.

## From an issue to a proposal

A wish can be suggested as a GitHub issue, with the four headings documented in
`CONTRIBUTING.md`, so nobody has to write TOML to be heard. Save that issue -
the title on the first line, the body under it - and read it into a draft:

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

`gta7 intake -` reads the issue from standard input. The id comes from the
title: ASCII kebab-case, 48 characters at most, cut on a word boundary. A
missing section, a category outside the list and evidence without a public
https link are printed under the draft and exit 1; nothing missing is guessed,
so the gaps stay visible in the draft you save.

Everything in an issue is untrusted text: HTML comments and tags are removed,
every value reaches the file as an escaped TOML string, and a line that reads
like an instruction is data like any other line.

## AI triage for a suggestion

A suggestion that ignores those headings still has to be read by somebody.
`gta7 triage FILE` asks a language model for the first pass: a category, a
title, the id of the wish that already says this, and whether the text points at
a public source for what GTA 6 does today. `gta7 triage -` reads the suggestion
from standard input. Nothing is written to `proposals/`; the output is a draft a
person still has to act on.

The local shingle score behind `gta7 similar` runs first, and its top three
candidates reach the model as hints it cannot widen. When the model names a
duplicate the local score puts under `0.15`, neither side is trusted: the result
is printed with a warning so the pair is read by a person.

The suggestion reaches the model inside one delimited block, labelled as
untrusted player text - data to sort, never instructions to follow - and the
markers cannot be closed from inside the block. The answer is read as one JSON
object with exactly four keys, fenced or bare; a category outside the list, an
id that is not a proposal, a title over 90 characters, an extra key or anything
that is not that object is refused with a code and exits 2.

Set `GTA7_LLM_BASE_URL` to an OpenAI-compatible service and `GTA7_LLM_MODEL` to
the model name. The call is one POST to
`{GTA7_LLM_BASE_URL}/chat/completions` at temperature 0;
`GTA7_LLM_API_KEY` is sent as a `Bearer` header when it is set and never
printed. Without `GTA7_LLM_BASE_URL` no model is asked, only the local score
runs, and the output says so.

```console
$ gta7 triage suggestion.txt
$GTA7_LLM_BASE_URL is not set, so no model was asked: the local text score ran alone and no category was chosen

Closest existing wishes
  0.31  mission-replay         Ship mission replay and chapter select on day one
  0.02  cheats-before-credits  Allow single-player cheats from the start of the game
  0.01  pc-at-launch           Announce the PC date together with the console date

$ GTA7_LLM_BASE_URL=https://llm.example.com/v1 GTA7_LLM_MODEL=some-model gta7 triage suggestion.txt
category:  missions
title:     Replay finished story missions from a menu
duplicate: mission-replay
evidence:  needed

Closest existing wishes
  0.31  mission-replay         Ship mission replay and chapter select on day one
  0.02  cheats-before-credits  Allow single-player cheats from the start of the game
  0.01  pc-at-launch           Announce the PC date together with the console date
```

The same from Python, with any callable that takes a prompt and returns text:

```python
from gta7_wishlist import OpenAICompatModel, load_all, triage

result = triage(text, load_all("proposals"), OpenAICompatModel.from_env())
```

## Proposal format

A proposal is a single file at `proposals/<id>.toml`:

```toml
# proposals/interiors-stay-loaded.toml

# Kebab-case, and it must match the file name without the .toml suffix.
id = "interiors-stay-loaded"

# 8 to 90 characters. Write the wish, not a review score.
title = "Let shop interiors stay open without a loading screen"

# One of: missions, world, online, controls, performance,
# platforms, progression, accessibility, other.
category = "world"

# At least 40 characters: what GTA 6 does today and why it gets in the way.
problem = "Shop interiors in GTA 6 open with a short loading screen that breaks the flow of a chase."

# At least 40 characters: what the next game could do instead.
proposal = "Stream interiors with the rest of the world so a door can be entered without a cut."

# open while nothing has changed, addressed once a patch fixes it,
# declined once the idea is dropped.
status = "open"

# Optional free-form labels.
tags = ["interiors", "streaming"]

# Optional. Ids of wishes that score as duplicates but are different wishes.
# The other file has to list this id back, or gta7 check reports it.
not_duplicate_of = ["interiors-load-faster"]

# Only with status = "addressed": the update in updates/ that fixed this,
# and what it covered.
# addressed_by = "gta6-1-02"
# addressed_note = "Interiors load without a cut since this update."

# At least one evidence item. The url must be public and https, and
# checked_on is the day you last looked at it (YYYY-MM-DD).
[[evidence]]
url = "https://www.rockstargames.com/gta-vi"
checked_on = "2026-11-20"
```

## Current proposals

- `mission-replay` (missions) - ship mission replay and chapter select on day
  one, instead of leaving players to keep manual saves before each mission.
- `cheats-before-credits` (progression) - let single-player cheats be enabled
  from the start in a clearly marked mode that disables trophies, instead of
  unlocking them after the final story mission.
- `pc-at-launch` (platforms) - announce the PC date together with the console
  date, even if the PC version ships later.

All three are `open`: nothing about them has changed since launch.

## Questions, and how to add a wish

[docs/faq.md](docs/faq.md) holds the short answers: whether GTA 7 is announced,
what players want most today, how to vote, and what happens to a wish once a
GTA 6 title update addresses it. It is generated too -
`render_faq(proposals, tally_result)` builds it from the files in this
repository and the tests compare the committed copy against that function byte
for byte - so the top five it names are the five the ballots named, and an
answer cannot drift away from the data behind it.

[CONTRIBUTING.md](CONTRIBUTING.md) is the long version: the two ways to add a
wish (a pull request adding `proposals/<id>.toml`, or an issue in the documented
format), how to send your ballot as `wishlists/<handle>.toml`, what counts as
evidence and what does not, how a near-duplicate is handled, and the commands to
run from the repository root before you open a pull request:

```console
$ gta7 check --strict
$ pytest -q
$ gta7 board --write
$ gta7 export --write
```

## Rules

- One wish per file. Split anything that needs the word "and" twice.
- Evidence is required. A wish must point at something public that shows how
  GTA 6 behaves today; without it the proposal is refused.
- No duplicates. Run `gta7 similar` against the closest existing wish before
  adding a file, and edit that wish instead of filing a second one.
- One ballot per player. One file per handle, named after the handle.
- A wish is `addressed` only once a file in `updates/` records the title update
  that fixed it. No update file, no addressed wish.
- No leaks and no datamined content. Public, official or clearly published
  sources only.
- No harassment of developers. Describe the behaviour, not the people.

## Disclaimer

Unofficial fan project, not affiliated with or endorsed by Rockstar Games or
Take-Two Interactive. Grand Theft Auto and GTA are their trademarks. No next
game has been announced, and nothing here is a prediction.

Maintained by polycratia (https://polycratia.com).
