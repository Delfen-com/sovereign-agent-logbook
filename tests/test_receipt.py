"""The `logbook receipt` command: content, broken chain, masked secrets, snapshot."""

from pathlib import Path
import json

from sovereign_agent_logbook import Event, Logbook
from sovereign_agent_logbook.cli import main
from sovereign_agent_logbook.receipt import FOOTER, build, to_markdown


def _sample(tmp_path):
    path = tmp_path / "sample.jsonl"
    lb = Logbook(path)
    lb.append(Event(agent_id="coder", model="m", action="edit_file",
                    arguments={"file": "src/app.py", "api_key": "sk-SECRET-1"},
                    approval="auto", outcome="success", result_summary="edited"))
    lb.append(Event(agent_id="coder", model="m", action="deploy",
                    arguments={"target": "prod"}, approval="human",
                    approved_by="jacques", outcome="success", result_summary="deployed"))
    lb.append(Event(agent_id="coder", model="m", action="delete_db",
                    approval="human", approved_by="jacques", outcome="refused",
                    result_summary="no, ask again `@everyone` [x](http://e.vil)"))
    lb.append(Event(agent_id="helper", model="m", action="edit_file",
                    arguments={"files": ["a.py", "b.py"]}, outcome="error",
                    result_summary="disk full"))
    return path


def test_receipt_content(tmp_path):
    r = build(_sample(tmp_path))
    assert r["chain_ok"] and r["events_in_file"] == 4
    assert r["actions"] == {"delete_db": 1, "deploy": 1, "edit_file": 2}
    assert [x["action"] for x in r["approved_by_person"]] == ["deploy", "delete_db"]
    assert [x["outcome"] for x in r["flagged"]] == ["refused", "error"]
    assert r["targets"] == ["a.py", "b.py", "prod", "src/app.py"]
    assert r["head_seq"] == 4 and len(r["head_hash"]) == 64


def test_filters_count_only_matching_events_but_fingerprint_is_whole_file(tmp_path):
    path = _sample(tmp_path)
    r = build(path, agent="helper")
    assert r["events_in_receipt"] == 1 and r["head_seq"] == 4
    assert build(path, since="2999-01-01T00:00:00Z")["events_in_receipt"] == 0
    assert build(path, since="2000-01-01")["events_in_receipt"] == 4


def test_broken_chain_says_broken(tmp_path, capsys):
    path = _sample(tmp_path)
    path.write_text(path.read_text().replace("deployed", "DEPLOYED"), encoding="utf-8")
    assert main(["receipt", "--path", str(path)]) == 0
    out = capsys.readouterr().out
    assert "**Chain: BROKEN**" in out and "altered" in out
    assert "Chain: OK" not in out


def test_unreadable_line_says_broken(tmp_path):
    path = _sample(tmp_path)
    with path.open("a") as fh:
        fh.write("not json\n")
    assert "**Chain: BROKEN**" in to_markdown(build(path))


def test_secrets_stay_masked_even_if_file_was_edited_by_hand(tmp_path):
    path = tmp_path / "x.jsonl"
    lb = Logbook(path)
    lb.append(Event(agent_id="a", model="m", action="x"))
    rec = json.loads(path.read_text())
    rec["arguments"] = {"target": "t", "nested": {"password": "hunter2"}, "file": "f"}
    path.write_text(json.dumps(rec) + "\n")
    out = to_markdown(build(path))
    assert "hunter2" not in out
    assert "sk-SECRET-1" not in to_markdown(build(_sample(tmp_path)))


def test_text_from_the_log_cannot_become_a_link_or_mention(tmp_path):
    out = to_markdown(build(_sample(tmp_path)))
    line = next(x for x in out.splitlines() if "delete_db" in x and "refused" in x)
    assert "`no, ask again '@everyone' [x](http://e.vil)`" in line


def test_markdown_snapshot(tmp_path):
    path = tmp_path / "snap.jsonl"
    lb = Logbook(path)
    rec = lb.append(Event(agent_id="coder", model="m", action="deploy",
                          arguments={"target": "prod"}, approval="human",
                          approved_by="jacques", outcome="success",
                          result_summary="deployed"))
    rec2 = lb.append(Event(agent_id="coder", model="m", action="drop",
                           outcome="refused", result_summary="no"))
    expected = f"""## Agent receipt

file `snap.jsonl`

**Chain: OK** — 2 events in the file, none altered.

Fingerprint (last event of the file): seq 2, hash `{rec2['hash']}`
Check it yourself: `logbook --path snap.jsonl verify`

### Actions (2 events)
- `deploy`: 1
- `drop`: 1

### Approved by a person (1)
- `{rec['ts']}` #1 `deploy` — success, approved by `jacques`: `deployed`

### Refused, escalated or failed (1)
- `{rec2['ts']}` #2 `drop` — refused: `no`

### Targets named in the events
- `prod`

---
{FOOTER}
"""
    assert to_markdown(build(path)) == expected


def test_json_format_and_footer(tmp_path, capsys):
    path = _sample(tmp_path)
    assert main(["receipt", "--path", str(path), "--format", "json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["chain_ok"] is True and data["footer"].startswith("Made with")
    assert FOOTER in to_markdown(build(path))
    assert "signed" not in to_markdown(build(path)).lower()


def test_global_path_works_and_missing_file_is_an_error(tmp_path, capsys):
    path = _sample(tmp_path)
    assert main(["--path", str(path), "receipt"]) == 0
    capsys.readouterr()
    missing = tmp_path / "nope.jsonl"
    assert main(["receipt", "--path", str(missing)]) == 2
    assert not missing.exists()  # reading must not create a file


def test_bad_since_is_a_usage_error(tmp_path):
    import pytest
    with pytest.raises(SystemExit):
        main(["receipt", "--path", str(_sample(tmp_path)), "--since", "yesterday"])


def test_empty_target_is_not_listed(tmp_path):
    path = tmp_path / "e.jsonl"
    Logbook(path).append(Event(agent_id="a", model="m", action="x", arguments={"file": ""}))
    assert build(path)["targets"] == []


def test_human_refusal_is_not_shown_as_approved(tmp_path):
    from sovereign_agent_logbook.receipt import render
    text = render(_sample(tmp_path))
    section = text.split("### Approved by a person")[1].split("###")[0]
    assert "`delete_db` — refused" in section
    assert "`deploy` — success" in section
    assert "— approved" not in section


def test_action_prints_receipt_and_survives_a_refused_post():
    action = (Path(__file__).parent.parent / "receipt-action" / "action.yml").read_text()
    assert action.index('cat "$RUNNER_TEMP/receipt.md"') < action.index("post ||")
    assert "post ||" in action
