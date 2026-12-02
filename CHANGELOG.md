# Changelog

## Unreleased

- Deny list: a logbook can refuse an event before it is written. Rules
  (`word`, `regex`, `path`) live in `<logbook file>.deny` next to the
  logbook and, optionally, in a file named in `LOGBOOK_DENY`. Every text in
  the event is checked, arguments included and before masking; a match
  writes nothing and raises `DeniedError` (`logbook log` exits with an
  error, the MCP tool returns one). Without a rules file nothing changes.
  SPEC §2 "Refusing to write" and a README section
- Agent receipt: `logbook receipt --path FILE [--since TIME] [--agent NAME]
  [--format markdown|json]` prints a summary for a pull request: actions,
  decisions by a person (approved or refused), refused/escalated/failed events, targets, and the
  chain check with the fingerprint of the last event. Local only. A composite
  GitHub Action in `receipt-action/` posts it as one comment and updates it
  on later runs. The README has a Claude Code hook example.

## 0.1.6 — 2026-11-30

`logbook timestamp-verify` now checks the time stamp service's signature as
well as the fingerprint. `logbook verify` still accepts logbooks written by
0.1.3, 0.1.4 and 0.1.5.

- `logbook timestamp-verify` now also checks the time stamp service's
  signature, using the `openssl` command when it is installed. Until now it
  only checked that the token covered the anchor line, so a token file
  damaged outside the fingerprint still passed. New options: `--ca-file` for
  a service with its own certificate authority, `--untrusted` for a token
  that does not carry the service's own certificate, and `--no-signature` to
  skip the check. Tokens from a service with its own certificate authority,
  for example FreeTSA, now fail without `--ca-file`. Without OpenSSL it still
  checks the fingerprint, and the result says `signature NOT checked`

## 0.1.5 — 2026-11-30

Anchors, step 2: the last line of an anchor file can now get a time stamp
from an outside service. A log can also record that an action was refused.
Logbooks written by 0.1.3 and 0.1.4 verify as before.

- Optional time stamp for an anchor: `logbook timestamp --anchor FILE --tsa URL`
  sends the SHA-256 of the last anchor line to an RFC 3161 time stamp service
  and stores the signed answer next to the anchor file.
  `logbook timestamp-verify --anchor FILE` fails if that anchor line was
  changed after stamping. It uses only the standard library, is loaded only
  by these two commands, and sends nothing but the fingerprint. A free
  service gives a time stamp, not the legal "qualified" status. The README
  shows the `openssl ts -verify` command that checks the service's signature
- New `outcome` value `refused`: the call did not run because a person or a
  rule said no. `logbook log --outcome refused` and the MCP `log_event` tool
  accept it. SPEC §2 explains how it differs from `escalated`
- A test now checks that logbooks written by the released 0.1.3 and 0.1.4
  packages still verify

## 0.1.4 — 2026-11-23

Anchors, step 1: a way to notice that the last lines of a logbook were
deleted, or that the whole file was rewritten. Files written by 0.1.3 verify
the same way; `verify` without `--anchor` behaves as before.

- Anchors, step 1: `logbook anchor --to FILE` appends the latest `seq` and
  hash (no event content) to an anchor file and prints the line.
  `logbook verify --anchor FILE` then reports a truncated or rewritten file
  and exits 1. SPEC §3 "Anchors" has the line format
- The `chain.py` docstring now says what verify detects: an edited line
  fails its own hash; an inserted, deleted or reordered line breaks the link
  after it; deleted last lines need an anchor
- `verify --anchor` now fails when no anchor line matches the file name
  (for example a renamed copy), because nothing was checked. A pass says how
  many anchors were checked
- README, ROADMAP and THREAT-MODEL describe the planned hosted version's
  daily anchor: sent to the customer and, where needed, sealed by an EU
  qualified timestamp service. Nothing of the hosted version ships in this
  release

## 0.1.3 — 2026-11-16

Two more fixes found by using the logbook for Delfen's own agents. Files
written by 0.1.2 verify the same way; events without the new field are
written exactly as before.

- Per-project log paths: `LOGBOOK_PATH` and `logbook --path` accept
  `{project}` (the project folder's name, found by its `.git`) and `{cwd}`.
  One machine-wide install with `~/logbooks/{project}.jsonl` keeps each
  project in its own file. `logbook://about` shows the resolved path
- Corrections: an optional `corrects` field points to an earlier event that
  a new event corrects. `logbook log --corrects SEQ` and the MCP tool's
  `corrects` argument set it; a value that does not point to an earlier
  event is refused. Events without it are written exactly as before, so
  existing files and readers are unaffected
- SPEC §2 "Corrections" and a README section on correcting an entry

## 0.1.2 — 2026-11-14

Fixes found by using the logbook for Delfen's own agents. No change to the
log format: files written by 0.1.1 verify the same way.

- `logbook log`: write one event from the command line, for scripts, cron
  jobs, CI and agents without MCP. It masks secrets the same way as the MCP
  tool
- Appends take an exclusive file lock (POSIX), so several processes on one
  machine can write to the same file without forking the chain. A new test
  runs four processes in parallel
- README: how to log without MCP, and why writers on different machines
  should each keep their own file
- Skill metadata for ClawHub (`metadata.openclaw`) and
  `glama.json`

## 0.1.1 — 2026-11-08

First release on PyPI and in the official MCP registry. No change to the
logbook's behaviour or format.

- Release workflow: tests, then publish to PyPI with trusted publishing (no
  stored password), then publish `server.json` to the MCP registry with
  GitHub OIDC
- `server.json` describing the server for the MCP registry
- README: registry ownership line; narrower claims on logged actions, the
  no-network test and the AI Act dates (pull request #1)

## 0.1.0 — 2026-11-05

First public release. A working skeleton:

- Append-only JSON Lines logbook with SHA-256 hash chain (`SPEC.md` v0.1)
- Tamper detection for altered, inserted, removed and reordered lines
- Secret masking before hashing
- MCP server with four tools (`log_event`, `verify_logbook`, `recent_events`, `export_logbook`), stdio and HTTP transports
- CLI: `logbook verify | export | tail`
- Skills pack for agents
- Threat model, AI Act mapping, security policy
- Public test suite including a zero-network proof; CI on Python 3.11–3.13 and a container build
