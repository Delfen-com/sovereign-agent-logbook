"""Agent receipt: a short, readable summary of a logbook, for a pull request.

Local only. Reads one logbook file, verifies the chain, prints a summary.
It sends nothing anywhere. The "fingerprint" is the seq and hash of the last
event in the whole file. There is no signature yet, so the word is not used.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .chain import iter_events, verify_file
from .store import mask_secrets

FOOTER = (
    "Made with [Delfen Logbook](https://delfen.ai/logbook)"
    " — audit trail for AI agents"
)
TARGET_KEYS = ("target", "targets", "file", "files", "path", "paths", "file_path")
MAX_TEXT = 120
MAX_LISTED = 25  # per section; the rest is counted, not listed
FLAGGED = ("refused", "escalated", "error")


def parse_time(text: str) -> datetime:
    """Parse an ISO time. A time without a zone counts as UTC."""
    dt = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _clip(value: Any) -> str:
    text = " ".join(str(value).split())
    return text if len(text) <= MAX_TEXT else text[: MAX_TEXT - 1] + "…"


def _targets(event: dict[str, Any]) -> list[str]:
    args = mask_secrets(event.get("arguments") or {})
    if not isinstance(args, dict):
        return []
    found: list[str] = []
    for key in TARGET_KEYS:
        if key not in args:
            continue
        val = args[key]
        for item in val if isinstance(val, list) else [val]:
            if isinstance(item, (str, int, float)) and str(item).strip():
                found.append(_clip(item))
    return found


def _row(event: dict[str, Any]) -> dict[str, Any]:
    return {
        "seq": event.get("seq"),
        "ts": event.get("ts"),
        "agent_id": _clip(event.get("agent_id", "")),
        "action": _clip(event.get("action", "")),
        "approval": event.get("approval"),
        "approved_by": _clip(event["approved_by"]) if event.get("approved_by") else None,
        "outcome": event.get("outcome"),
        "summary": _clip(event.get("result_summary") or event.get("reason") or ""),
    }


def build(path: Path, since: str | None = None, agent: str | None = None) -> dict[str, Any]:
    """Collect the facts for a receipt. The chain check always covers the whole file."""
    since_dt = parse_time(since) if since else None
    problems: list[str] = []
    events: list[dict[str, Any]] = []
    try:
        ok, problems = verify_file(path)
        events = [e for _, e in iter_events(path)]
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        ok = False
        problems = [f"the file could not be read as a logbook ({type(exc).__name__})"]
        # Keep whatever lines can be read, so the receipt still says something.
        events = []
        for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                events.append(json.loads(raw))
            except json.JSONDecodeError:
                continue
    events = [e for e in events if isinstance(e, dict)]

    head = events[-1] if events else None
    chosen = []
    for e in events:
        if agent and e.get("agent_id") != agent:
            continue
        if since_dt:
            try:
                if parse_time(str(e.get("ts"))) < since_dt:
                    continue
            except ValueError:
                continue
        chosen.append(e)

    return {
        "file": path.name,
        "chain_ok": ok,
        "problems": problems,
        "events_in_file": len(events),
        "head_seq": head.get("seq") if head else None,
        "head_hash": head.get("hash") if head else None,
        "filter": {"since": since, "agent": agent},
        "events_in_receipt": len(chosen),
        "actions": dict(sorted(Counter(str(e.get("action")) for e in chosen).items())),
        "approved_by_person": [_row(e) for e in chosen if e.get("approval") == "human"],
        "flagged": [_row(e) for e in chosen if e.get("outcome") in FLAGGED],
        "targets": sorted({t for e in chosen for t in _targets(e)}),
        "check_command": f"logbook --path {path.name} verify",
    }


def _code(text: Any) -> str:
    """Inline code, so text from the log cannot become a link or a mention."""
    return "`" + str(text).replace("`", "'") + "`"


def _listing(rows: list[dict[str, Any]], kind: str) -> list[str]:
    if not rows:
        return ["None."]
    out = []
    for r in rows[:MAX_LISTED]:
        who = f", approved by {_code(r['approved_by'])}" if kind == "approval" and r["approved_by"] else ""
        label = r["outcome"] if kind == "flagged" else "approved"
        out.append(
            f"- {_code(r['ts'])} #{r['seq']} {_code(r['action'])} — {label}{who}"
            + (f": {_code(r['summary'])}" if r["summary"] else "")
        )
    if len(rows) > MAX_LISTED:
        out.append(f"- … and {len(rows) - MAX_LISTED} more (see the logbook file).")
    return out


def to_markdown(r: dict[str, Any]) -> str:
    f = r["filter"]
    scope = [f"file {_code(r['file'])}"]
    if f["agent"]:
        scope.append(f"agent {_code(f['agent'])}")
    if f["since"]:
        scope.append(f"since {_code(f['since'])}")
    lines = ["## Agent receipt", "", ", ".join(scope), ""]
    if r["chain_ok"]:
        lines.append(f"**Chain: OK** — {r['events_in_file']} events in the file, none altered.")
    else:
        lines.append(f"**Chain: BROKEN** — {len(r['problems'])} problem(s):")
        lines += [f"- {_clip(p)}" for p in r["problems"][:MAX_LISTED]]
    lines.append("")
    if r["head_hash"]:
        lines += [
            f"Fingerprint (last event of the file): seq {r['head_seq']}, hash {_code(r['head_hash'])}",
            f"Check it yourself: {_code(r['check_command'])}",
        ]
    else:
        lines.append("The logbook has no events.")
    lines += ["", f"### Actions ({r['events_in_receipt']} events)"]
    if r["actions"]:
        lines += [f"- {_code(a)}: {n}" for a, n in r["actions"].items()]
    else:
        lines.append("None.")
    lines += ["", f"### Approved by a person ({len(r['approved_by_person'])})"]
    lines += _listing(r["approved_by_person"], "approval")
    lines += ["", f"### Refused, escalated or failed ({len(r['flagged'])})"]
    lines += _listing(r["flagged"], "flagged")
    lines += ["", "### Targets named in the events"]
    lines += [f"- {_code(t)}" for t in r["targets"][:MAX_LISTED]] or ["None."]
    if len(r["targets"]) > MAX_LISTED:
        lines.append(f"- … and {len(r['targets']) - MAX_LISTED} more.")
    lines += ["", "---", FOOTER, ""]
    return "\n".join(lines)


def render(path: Path, fmt: str = "markdown", since: str | None = None,
           agent: str | None = None) -> str:
    data = build(path, since=since, agent=agent)
    if fmt == "json":
        data["footer"] = FOOTER
        return json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    return to_markdown(data)
