# GTA 7 wishlist FAQ

Built from 3 wishes in `proposals/` and 0 counted ballots in `wishlists/`.

## Is GTA 7 announced?

No. No next Grand Theft Auto game has been announced, and nothing here is
a prediction that one is coming. This is a wishlist: it records what GTA 6
does today and what players would like the next game to do instead.

## What do players want most?

No ballots yet.

The order comes from the ballots in `wishlists/`, and none has been merged
yet, so there is nothing to rank. Send one and this answer changes.

## How do I vote?

Build your own ranked list from the shared one and send it in as a ballot.
`gta7 pick <id>` adds a wish, `gta7 move <id> <rank>` reorders your picks
and `gta7 drop <id>` removes one. Then open a pull request that adds the
file as `wishlists/<your-handle>.toml`, one file per handle, and regenerate
the leaderboard with `gta7 board --write` in the same pull request. Ranks
run 1..n with no gaps, a ballot holds at most 25 picks, and rank 1 is worth
the most points.

## Does a wish get removed when GTA 6 is patched?

No. The wish stays in `proposals/`, its status becomes `addressed`, and
`addressed_by` names the file in `updates/` that records the GTA 6 title
update that fixed it. `gta7 status` lists it under Addressed instead of
Still open, so the list keeps what changed and when it changed.

Generated from the files in this repository by `render_faq(proposals, tally_result)`.
