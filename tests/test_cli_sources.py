import io
from pathlib import Path

from gta7_wishlist import load_all
from gta7_wishlist.cli import main
from gta7_wishlist.sources import review_sources

PROPOSALS_DIR = Path(__file__).resolve().parent.parent / "proposals"

NO_EVIDENCE = """id = "no-evidence-at-all"
title = "Let the radio keep playing when a cutscene starts"
category = "world"
status = "open"
problem = "In GTA 6 the radio cuts out whenever a cutscene begins, and the song restarts."
proposal = "Keep the current station playing under cutscenes so a song is never lost."
"""


def run(*argv, directory=PROPOSALS_DIR):
    out = io.StringIO()
    code = main(["--dir", str(directory), *argv], out=out)
    return code, out.getvalue()


def write_proposal(directory, proposal_id, url):
    body = f"""id = "{proposal_id}"
title = "The wish that is called {proposal_id}"
category = "world"
status = "open"
problem = "What GTA 6 does today, written out at some length for the format."
proposal = "What the next game could do instead, written out at some length."

[[evidence]]
url = "{url}"
checked_on = "2026-11-22"
"""
    (directory / f"{proposal_id}.toml").write_text(body, encoding="utf-8")


def test_sources_groups_the_shipped_evidence_by_host():
    code, output = run("sources")

    assert code == 0
    assert output.startswith("3 wishes carry 4 links across 4 hosts, 0 of them official")
    assert "g2a.com" in output
    assert "mission-replay" in output
    assert "checked 2026-11-22" in output
    assert "warning:" not in output


def test_sources_names_a_wish_with_no_evidence(tmp_path):
    (tmp_path / "no-evidence-at-all.toml").write_text(NO_EVIDENCE, encoding="utf-8")

    code, output = run("sources", directory=tmp_path)

    assert code == 0
    assert "Wishes with no source" in output
    assert "no-evidence-at-all" in output


def test_sources_warns_when_one_host_carries_the_list(tmp_path):
    write_proposal(tmp_path, "first-wish", "https://one.example/a")
    write_proposal(tmp_path, "second-wish", "https://one.example/b")

    code, output = run("sources", directory=tmp_path)

    assert code == 0
    assert "warning: one.example is cited by 2 of the 2 wishes" in output


def test_sources_marks_an_official_host(tmp_path):
    write_proposal(
        tmp_path, "official-wish", "https://www.rockstargames.com/newswire/article/x"
    )

    code, output = run("sources", directory=tmp_path)

    assert code == 0
    assert "1 of them official" in output
    assert output.strip().splitlines()[-2].endswith("official")


def test_a_host_carrying_half_the_list_is_called_out(tmp_path):
    write_proposal(tmp_path, "first-wish", "https://one.example/a")
    write_proposal(tmp_path, "second-wish", "https://one.example/b")
    write_proposal(tmp_path, "third-wish", "https://two.example/c")

    report = review_sources(load_all(tmp_path))

    assert [source.host for source in report.crowded] == ["one.example"]


def test_the_shipped_wishes_lean_on_no_single_host():
    assert review_sources(load_all(PROPOSALS_DIR)).crowded == ()
