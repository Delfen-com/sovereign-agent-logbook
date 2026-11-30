"""Deny list: refuse an event before it is written.

A logbook line can never be removed without breaking the chain. So if some
work must never appear in a logbook (one client's work, one project, one
folder), the only safe moment to stop it is before the write.

The rules live in a plain text file of your own, never in this package:

    <logbook file>.deny      next to the logbook, e.g. logbook.jsonl.deny
    LOGBOOK_DENY=<file>      an extra rules file, e.g. one outside a shared repo

One rule per line; blank lines and lines starting with # are ignored. Three
kinds of rule, each "<kind> <value>":

    word acme             a whole word, any capitals: "Acme", "acme-team",
                          "acme_id", but not "acmeist"
    regex \bproject-x\b   a Python regular expression, any capitals
    path ~/clients/acme   any path in the event that points into this folder,
                          or a writer whose working folder is inside it

Every text in the event is checked: agent, model, action, reason, approval,
summary, run id, tags, and every argument key and value, before secrets are
masked. A refused event raises DeniedError and nothing is written.

This is a word and path check, not proof: an event that names neither the
word nor the folder gets through. See THREAT-MODEL.md.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

DENY_SUFFIX = ".deny"
DENY_ENV = "LOGBOOK_DENY"

# Something that looks like a path: starts with ~ or /, runs to whitespace or
# a quote/bracket/separator.
_PATHLIKE = re.compile(r"(?:~|/)[^\s'\",;()\[\]{}<>]*")


class DeniedError(ValueError):
    """The event matched a deny rule; nothing was written."""


@dataclass(frozen=True)
class Rule:
    kind: str  # "word", "regex" or "path"
    source: str  # file and line, for the error message
    pattern: re.Pattern[str] | None = None
    folder: Path | None = None


def _expand(folder: str) -> Path:
    return Path(os.path.expanduser(folder)).resolve()


def parse_rules(text: str, source: str) -> list[Rule]:
    """Parse a rules file. Raises ValueError on a line it does not understand."""
    rules: list[Rule] = []
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        kind, _, value = line.partition(" ")
        kind, value = kind.lower(), value.strip()
        where = f"{source} line {lineno}"
        if not value:
            raise ValueError(f"{where}: rule has no value")
        if kind == "word":
            pattern = re.compile(rf"(?<![^\W_]){re.escape(value)}(?![^\W_])", re.IGNORECASE)
            rules.append(Rule("word", where, pattern=pattern))
        elif kind == "regex":
            try:
                rules.append(Rule("regex", where, pattern=re.compile(value, re.IGNORECASE)))
            except re.error as exc:
                raise ValueError(f"{where}: not a valid regular expression ({exc})") from None
        elif kind == "path":
            rules.append(Rule("path", where, folder=_expand(value)))
        else:
            raise ValueError(f'{where}: unknown rule "{kind}" (use word, regex or path)')
    return rules


def rule_files(logbook_path: Path) -> list[Path]:
    """The rules files that apply to this logbook, in the order they are read."""
    files = [logbook_path.with_name(logbook_path.name + DENY_SUFFIX)]
    extra = os.environ.get(DENY_ENV)
    if extra:
        files.append(Path(os.path.expanduser(extra)))
    return files


def load_rules(logbook_path: Path) -> list[Rule]:
    """Read the rules for this logbook. A missing sidecar file means no rules.

    A file named in LOGBOOK_DENY that does not exist is an error: someone
    meant to protect this logbook, so writing without the rules would be wrong.
    """
    rules: list[Rule] = []
    for i, f in enumerate(rule_files(logbook_path)):
        if not f.exists():
            if i == 0:
                continue
            raise ValueError(f"{DENY_ENV} points to {f}, which does not exist; nothing written")
        rules.extend(parse_rules(f.read_text(encoding="utf-8"), str(f)))
    return rules


def _texts(record: dict[str, Any]) -> Iterator[tuple[str, str]]:
    """Yield (field name, text) for every string in the event, arguments included."""

    def walk(value: Any, name: str) -> Iterator[tuple[str, str]]:
        if isinstance(value, str):
            yield name, value
        elif isinstance(value, dict):
            for k, v in value.items():
                yield f"{name}.{k}", str(k)
                yield from walk(v, f"{name}.{k}")
        elif isinstance(value, (list, tuple)):
            for i, v in enumerate(value):
                yield from walk(v, f"{name}[{i}]")
        elif value is not None:
            yield name, str(value)

    for key, value in record.items():
        yield from walk(value, key)


def _inside(path: Path, folder: Path) -> bool:
    return path == folder or folder in path.parents


def check(record: dict[str, Any], rules: list[Rule], cwd: Path | None = None) -> None:
    """Raise DeniedError if the event matches any rule."""
    if not rules:
        return
    hits: list[str] = []
    folders = [r for r in rules if r.kind == "path"]
    patterns = [r for r in rules if r.pattern is not None]
    for field, text in _texts(record):
        for r in patterns:
            if r.pattern.search(text):  # type: ignore[union-attr]
                hits.append(f"{field} ({r.kind} rule, {r.source})")
        if folders:
            for candidate in _PATHLIKE.findall(text):
                try:
                    p = _expand(candidate)
                except (OSError, RuntimeError):
                    continue
                for r in folders:
                    if _inside(p, r.folder):  # type: ignore[arg-type]
                        hits.append(f"{field} (path rule, {r.source})")
    if folders:
        here = (cwd or Path.cwd()).resolve()
        for r in folders:
            if _inside(here, r.folder):  # type: ignore[arg-type]
                hits.append(f"working folder {here} (path rule, {r.source})")
    if hits:
        unique = list(dict.fromkeys(hits))
        raise DeniedError(
            "refused by the deny list, nothing written. Matched in: " + "; ".join(unique)
        )
