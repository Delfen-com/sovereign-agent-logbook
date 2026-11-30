"""The deny list: matching events are refused before anything is written."""

import json

import pytest

from sovereign_agent_logbook import DeniedError, Event, Logbook
from sovereign_agent_logbook.cli import main
from sovereign_agent_logbook.deny import parse_rules


@pytest.fixture(autouse=True)
def _no_env_rules(monkeypatch):
    monkeypatch.delenv("LOGBOOK_DENY", raising=False)


def _book(tmp_path, rules: str) -> Logbook:
    path = tmp_path / "log.jsonl"
    (tmp_path / "log.jsonl.deny").write_text(rules, encoding="utf-8")
    return Logbook(path)


def _ev(**kw) -> Event:
    base = dict(agent_id="agent", model="m", action="act")
    base.update(kw)
    return Event(**base)


def test_no_rules_file_means_no_rules(tmp_path):
    lb = Logbook(tmp_path / "log.jsonl")
    assert lb.append(_ev(reason="anything at all"))["seq"] == 1


@pytest.mark.parametrize("text", ["for Acme", "ACME deck", "claude-acme-session", "(acme)"])
def test_word_rule_matches_whole_word_any_capitals(tmp_path, text):
    lb = _book(tmp_path, "# client\nword acme\n")
    with pytest.raises(DeniedError):
        lb.append(_ev(reason=text))


@pytest.mark.parametrize("text", ["acmeist", "pacme", "nothing here"])
def test_word_rule_ignores_longer_words(tmp_path, text):
    lb = _book(tmp_path, "word acme\n")
    assert lb.append(_ev(reason=text))["seq"] == 1


def test_every_field_and_argument_is_checked(tmp_path):
    lb = _book(tmp_path, "word acme\n")
    cases = [
        dict(agent_id="acme-bot"), dict(model="acme"), dict(action="acme.commit"),
        dict(approved_by="Acme lead"), dict(approval_rule="acme rule"),
        dict(result_summary="done for Acme"), dict(run_id="acme-1"), dict(tags=["acme"]),
        dict(arguments={"client": "Acme"}), dict(arguments={"acme_id": "7"}),
        dict(arguments={"nested": {"list": ["x", "acme"]}}),
    ]
    for kw in cases:
        with pytest.raises(DeniedError):
            lb.append(_ev(**kw))
    assert lb.path.read_text(encoding="utf-8") == ""


def test_secret_values_are_checked_before_masking(tmp_path):
    lb = _book(tmp_path, "word acme\n")
    with pytest.raises(DeniedError):
        lb.append(_ev(arguments={"api_key": "acme-key-123"}))


def test_regex_rule(tmp_path):
    lb = _book(tmp_path, r"regex \bproject[- ]x\b" + "\n")
    with pytest.raises(DeniedError):
        lb.append(_ev(reason="work on Project X"))
    assert lb.append(_ev(reason="project y"))["seq"] == 1


def test_path_rule_matches_paths_inside_the_folder(tmp_path):
    client = tmp_path / "clients" / "acme"
    client.mkdir(parents=True)
    lb = _book(tmp_path, f"path {client}\n")
    with pytest.raises(DeniedError):
        lb.append(_ev(arguments={"repo": str(client / "repo")}))
    with pytest.raises(DeniedError):
        lb.append(_ev(result_summary=f"wrote {client}/notes.md"))
    assert lb.append(_ev(arguments={"repo": str(tmp_path / "clients" / "other")}))["seq"] == 1


def test_path_rule_expands_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "Client-Work").mkdir()
    lb = _book(tmp_path, "path ~/Client-Work\n")
    with pytest.raises(DeniedError):
        lb.append(_ev(arguments={"repo": "~/Client-Work"}))


def test_path_rule_refuses_a_writer_working_inside_the_folder(tmp_path, monkeypatch):
    client = tmp_path / "acme"
    client.mkdir()
    lb = _book(tmp_path, f"path {client}\n")
    monkeypatch.chdir(client)
    with pytest.raises(DeniedError, match="working folder"):
        lb.append(_ev())


def test_refusal_leaves_the_chain_intact(tmp_path):
    lb = _book(tmp_path, "word acme\n")
    lb.append(_ev(reason="first"))
    with pytest.raises(DeniedError):
        lb.append(_ev(reason="acme"))
    lb.append(_ev(reason="second"))
    res = lb.verify()
    assert res.ok and res.events == 2


def test_rules_are_read_on_every_append(tmp_path):
    lb = Logbook(tmp_path / "log.jsonl")
    lb.append(_ev(reason="acme"))
    (tmp_path / "log.jsonl.deny").write_text("word acme\n", encoding="utf-8")
    with pytest.raises(DeniedError):
        lb.append(_ev(reason="acme"))


def test_extra_rules_file_from_environment(tmp_path, monkeypatch):
    extra = tmp_path / "private.deny"
    extra.write_text("word acme\n", encoding="utf-8")
    monkeypatch.setenv("LOGBOOK_DENY", str(extra))
    lb = Logbook(tmp_path / "log.jsonl")
    with pytest.raises(DeniedError):
        lb.append(_ev(reason="Acme"))


def test_missing_environment_rules_file_refuses(tmp_path, monkeypatch):
    monkeypatch.setenv("LOGBOOK_DENY", str(tmp_path / "missing.deny"))
    lb = Logbook(tmp_path / "log.jsonl")
    with pytest.raises(ValueError, match="does not exist"):
        lb.append(_ev())
    assert lb.path.read_text(encoding="utf-8") == ""


@pytest.mark.parametrize("bad", ["word", "colour red", "regex ("])
def test_bad_rule_lines_are_errors(bad):
    with pytest.raises(ValueError, match="line 1"):
        parse_rules(bad, "rules")


def test_cli_log_refuses_and_writes_nothing(tmp_path, capsys):
    path = tmp_path / "log.jsonl"
    (tmp_path / "log.jsonl.deny").write_text("word acme\n", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        main(["--path", str(path), "log", "--agent", "a", "--model", "m",
              "--action", "commit", "--summary", "for Acme"])
    assert exc.value.code != 0
    assert "deny list" in capsys.readouterr().err
    assert not path.exists() or path.read_text(encoding="utf-8") == ""
    assert main(["--path", str(path), "log", "--agent", "a", "--model", "m",
                 "--action", "commit"]) == 0
    assert json.loads(capsys.readouterr().out)["seq"] == 1


def test_mcp_tool_refuses(tmp_path, monkeypatch):
    server = pytest.importorskip("sovereign_agent_logbook.server")
    (tmp_path / "log.jsonl.deny").write_text("word acme\n", encoding="utf-8")
    monkeypatch.setattr(server, "_logbook", Logbook(tmp_path / "log.jsonl"))
    with pytest.raises(DeniedError):
        server.log_event(agent_id="a", model="m", action="x", reason="Acme")
