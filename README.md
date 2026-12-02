# Sovereign Agent Logbook

<!-- mcp-name: io.github.Delfen-com/sovereign-agent-logbook -->

**Every AI agent needs a logbook. Yours should stay in Europe.**

An open-source, tamper-evident logbook for AI agents. It records each
action, tool call and human approval your agent logs in an append-only,
hash-chained file on **your own server**. Each entry says who, what, why,
approved by whom and with what outcome. It works with **any model**
(Mistral, GPT-NL, Llama, Claude, GPT…) because it speaks the open [Model
Context Protocol](https://modelcontextprotocol.io).

[![CI](https://github.com/Delfen-com/sovereign-agent-logbook/actions/workflows/ci.yml/badge.svg)](https://github.com/Delfen-com/sovereign-agent-logbook/actions/workflows/ci.yml)
![Licence: Apache-2.0](https://img.shields.io/badge/licence-Apache--2.0-blue)
[![Delfen-com/sovereign-agent-logbook MCP server](https://glama.ai/mcp/servers/Delfen-com/sovereign-agent-logbook/badges/score.svg)](https://glama.ai/mcp/servers/Delfen-com/sovereign-agent-logbook)
![Status: v0.1 — early, working, tests passing](https://img.shields.io/badge/status-v0.1%20early-orange)

> **v0.1 is a working skeleton, not a finished product.** It logs, chains,
> masks secrets, verifies and exports, and every claim on this page has a
> test behind it. What it does not do yet is listed honestly in
> [ROADMAP.md](ROADMAP.md).

<a href="https://youtu.be/kTrgOtNLA98"><img src="https://img.youtube.com/vi/kTrgOtNLA98/maxresdefault.jpg" width="480" alt="Video: Sovereign Agent Logbook, what it is for and how it works (3:22)"></a>

**Two short videos.** [What it is for and how it works](https://youtu.be/kTrgOtNLA98)
(3:22, no technical terms) and [a demo of detecting a changed log
entry](https://youtu.be/d-2gCpmOu-4) (1:50, real terminal output from
version 0.1.3, including the case it does not catch). Both are in English
with subtitles; the narration uses an AI voice.

**Follow the build.** Get the release notes by email at
[delfen.ai/logbook](https://delfen.ai/logbook) (a few mails a year, plus the
weekly Delfen CTO update; unsubscribe any time). Found a hole in the threat
model, or an event field that does not fit your agents? Open an
[issue](https://github.com/Delfen-com/sovereign-agent-logbook/issues). If the
logbook is useful to you, a star helps other people find it.

## Why

The EU AI Act requires providers and deployers of high-risk AI systems to
keep logs and keep a human able to intervene (Articles 12, 14 and 26(6)).
Those duties were due on 2 August 2026, or 2 August 2027 for AI built into
regulated products. That changed with the Digital Omnibus on AI (Regulation
(EU) 2026/1744, in force 27 July 2026). It moved them to 2 December 2027 for
most high-risk systems and 2 August 2028 for AI built into regulated
products. The clock moved; it did not stop. Reporting serious incidents
(Article 73) sits in a different chapter of the Act, outside that
postponement; check its timing for your system. The logbook gives you a
verified timeline of the agent's logged actions to report from.

Autonomous agents make those duties harder. One task is ten tool calls, and
when something goes wrong nobody can reconstruct which call did what, on
whose approval.

Most tools for this live inside a US cloud platform or are built for one
model vendor. If you run a sovereign setup — an open-weight model on your
own hardware — there is nothing small and neutral to drop in. This is that
thing.

## What you get

- **A tamper-evident log.** Each event carries the hash of the previous one.
  Change, insert, remove or reorder a line and `logbook verify` tells you
  exactly where. ([How, in one file of about 140 lines](src/sovereign_agent_logbook/chain.py))
- **Any model, any host, or no cloud at all.** Four MCP tools:
  `log_event`, `verify_logbook`, `recent_events`, `export_logbook`.
- **Secrets masked before writing.** Keys that look like passwords, tokens,
  API keys, IBANs or BSNs are replaced with `***masked***` before hashing.
- **No outbound network, proven by a public test.** The test blocks outbound
  socket connections in the Python runtime and still completes a full write,
  verify and export cycle. A second test asserts that the logbook core imports
  no HTTP client.
  ([tests/test_no_network.py](tests/test_no_network.py))
- **Audit-ready export.** JSON and CSV your DPO or auditor can read without
  this tool.
- **An open format.** [SPEC.md](SPEC.md) is the log format, separate from
  the code, Apache-licensed, so other tools can write it too.
- **A Skills pack** that teaches any agent when to log, what to write and
  when to stop and ask a human. ([skills/sovereign-agent-logbook/SKILL.md](skills/sovereign-agent-logbook/SKILL.md))

## Five-minute install

Needs Python 3.11 or newer. On an older Python, pip reports that it cannot
find the package; check with `python3 --version`. The Python that ships
with macOS is 3.9.

```bash
pip install sovereign-agent-logbook
```

Point your MCP-capable agent host at the server over stdio. For Claude
Desktop / Claude Code, Cursor, Continue, or any host with an `mcpServers`
block:

```json
{
  "mcpServers": {
    "logbook": {
      "command": "sovereign-agent-logbook",
      "env": { "LOGBOOK_PATH": "/var/lib/logbook/agent.jsonl" }
    }
  }
}
```

**Installed once for the whole machine?** Then every agent host on it starts
the same server, and a fixed path sends every project's actions to one file.
Put `{project}` in the path to give each project its own file:

```json
"env": { "LOGBOOK_PATH": "~/logbooks/{project}.jsonl" }
```

`{project}` is the name of the folder the agent works in (the nearest folder
with a `.git` in it). `{cwd}` is that working folder itself. Most hosts start
the server in the project folder; the `logbook://about` resource shows which
file is in use. We added this after a session on one project wrote into
another project's log on our own machine.

Or run it as a service on your own box with Docker:

```bash
docker build -t sovereign-agent-logbook .
docker run -d --name logbook \
  -p 127.0.0.1:8765:8765 \
  -v logbook-data:/data \
  sovereign-agent-logbook
# MCP endpoint: http://127.0.0.1:8765/mcp   (put TLS in front for anything beyond localhost)
```

Then, at any time, as a human:

```bash
logbook --path /var/lib/logbook/agent.jsonl verify
logbook --path /var/lib/logbook/agent.jsonl export --format csv > audit.csv
logbook --path /var/lib/logbook/agent.jsonl tail --limit 10
```

From a script, cron job or CI pipeline that does not speak MCP, write an
event with `logbook log`:

```bash
logbook --path /var/lib/logbook/backup.jsonl log \
  --agent nightly-backup --model none --action dump_database \
  --approval auto --approval-rule "runbook 4" \
  --outcome success --summary "dump written" --arg target=db1
```

When a call is refused and does not run, log it with `--outcome refused`.
A refusal by a person also takes `--approval human --approved-by <name>`;
a refusal by a rule takes `--approval auto --approval-rule "<rule>"`.
`escalated` means the call was handed to a human to decide, not refused.

If an entry turns out to be wrong, do not edit the file: that breaks the
chain, and `verify` will say so. Append a correction that points to the
wrong entry by its `seq`:

```bash
logbook --path /var/lib/logbook/backup.jsonl log \
  --agent nightly-backup --model none --action dump_database \
  --outcome error --corrects 41 \
  --summary "entry 41 said success; the dump had not run"
```

The wrong entry stays visible and the correction says what was wrong. We
learned this from our own agents: one logged a push as done before it had
run.

### Keeping work out of a logbook

Some work must never appear in a given logbook, for example one client's
work in a log that goes to a shared repository. A written line can never be
removed without breaking the chain, so the only safe moment is before the
write. Put the rules in a file next to the logbook, named after it with
`.deny` added (`logbook.jsonl.deny`), or name an extra rules file in
`LOGBOOK_DENY`, for example one kept outside the shared repository:

```text
# One rule per line. Lines starting with # are comments.
# A whole word, any capitals: matches "Acme", "acme-team", "acme_id", not "acmeist"
word acme
# A regular expression, any capitals
regex \bproject[- ]x\b
# Any path in the event inside this folder, or a writer working inside it
path ~/clients/acme
```

Every text in the event is checked (agent, model, action, reason, approval,
summary, run id, tags, and every argument key and value) before secrets are
masked. A match refuses the event and writes nothing; `logbook log` exits
with an error, the MCP tool returns one, and `Logbook.append` raises
`DeniedError`. The rules are read on every write, so a change applies at
once. A file named in `LOGBOOK_DENY` that does not exist is an error, not
"no rules". This is a word and path check, not proof: an event that names
neither the word nor the folder gets through. We added it after a session
working for one client logged two entries in a log that later had to be
shared, and those entries could only be left in place.

Deleting the last lines of a file cannot be seen from the file alone. To
catch it, write an anchor to a second place the log owner does not edit
alone (another host, a ticket, an email). An anchor is one line with the
file name, the last `seq`, its hash and the time. It holds no event content.

```bash
logbook --path /var/lib/logbook/backup.jsonl anchor --to /mnt/other-host/anchors.jsonl
# ... later, after the last line of the file was deleted:
logbook --path /var/lib/logbook/backup.jsonl verify --anchor /mnt/other-host/anchors.jsonl
# BROKEN — 40 events, 1 problem(s):
#   - truncated: anchor at seq 41, file ends at seq 40
```

`anchor` also prints the line, so you can paste it into a ticket or mail it.
`verify --anchor` fails if an anchored event is missing (truncated) or has a
different hash (rewritten). It ignores anchor lines for other file names.
If no anchor line matches the file name (for example the file was renamed),
nothing was checked, so it fails too. `verify --anchor` finds anchors by the
log file's name, so a renamed copy needs its anchor lines renamed too. When it passes, it says how many
anchors it checked: `OK — 145 events, chain intact, 3 anchors checked`.

### Optional: a time stamp from an outside service

An anchor says what the log looked like; it does not prove when. An outside
time stamp service (RFC 3161) can sign "this fingerprint existed at this
time". This is optional and separate from the logbook core: the only network
call in the package is the one `timestamp` makes, to the address you give it.

```bash
logbook timestamp --anchor anchors.jsonl --tsa http://timestamp.digicert.com
# stamped: anchors.jsonl.3.tsr
logbook timestamp-verify --anchor anchors.jsonl
# OK — anchor line 3 matches the token, stamped 20261127051000Z;
#   signature checked by OpenSSL against /etc/ssl/cert.pem
```

`timestamp` sends the SHA-256 of the last anchor line, and nothing else. No
log content, file name or event goes out. The signed answer is saved next to
the anchor file as `<anchor file>.<line number>.tsr`. `timestamp-verify`
fails if that line was changed after it was stamped, or if no token exists.

If the `openssl` command is installed, `timestamp-verify` also uses it to
check the service's signature. By default its trust store is the file named in
`SSL_CERT_FILE`, or else the `cert.pem` of the installed OpenSSL (falling
back to the one Python uses). That is enough for a service whose certificate
authority is already in that store, such as DigiCert. A service with its own
certificate authority, such as FreeTSA (https://freetsa.org/tsr), needs that
authority's certificate (`--ca-file`):

```bash
logbook timestamp-verify --anchor anchors.jsonl --ca-file cacert.pem
# OK — anchor line 3 matches the token, stamped 20261127051000Z;
#   signature checked by OpenSSL against cacert.pem
```

`logbook timestamp` asks the service to put its own certificate in the
token. If a token lacks it, also pass the service's certificate with
`--untrusted`.

`timestamp-verify` fails if the signature does not match, for example
because the token file was damaged. Without OpenSSL, or without a trust
store, it still checks the fingerprint. The result then says
`signature NOT checked`. `--no-signature`
skips the signature check on purpose.

A free service gives a trustworthy time. It does not give the legal
"qualified" status under eIDAS (EU rules on electronic signatures and time
stamps). That needs a qualified provider, which is not built in yet.

Several processes on one machine may append to the same file: writes take a
file lock (POSIX). Writers on different machines, for example agents that
sync the file through git, should each keep their own file, because two
copies appended separately fork the chain.

## Agent receipt

`logbook receipt` prints a short summary of a logbook, made to be pasted into
a pull request. It shows the count per action, the actions a person decided on (approved or refused),
the ones that were refused, escalated or failed, the files or targets named
in the events, and whether the hash chain is intact.

```bash
logbook receipt --path logbook.jsonl [--since 2026-11-30T09:00:00Z] [--agent NAME] [--format markdown|json]
```

It reads one local file and sends nothing anywhere. The fingerprint is the
seq and hash of the last event in the whole file, even when `--since` or
`--agent` narrow the counts. Anyone can check it with
`logbook --path logbook.jsonl verify`. The receipt says "fingerprint" and not
"signed", because there is no signature yet. Secret values are masked by
field name (under `arguments`); a secret typed into `--summary` or `--reason`
is shown as written. A
broken chain prints `Chain: BROKEN` and the receipt still exits with 0; a
missing file exits with 2.

### Put a receipt on every pull request

The composite Action in `receipt-action/` runs `logbook receipt` and posts one
comment on the pull request. On later runs it updates that same comment. It
uses only the workflow's own `GITHUB_TOKEN`.

```yaml
name: Agent receipt
on: pull_request
permissions:
  contents: read
  pull-requests: write
jobs:
  receipt:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      # Option 1: the logbook file is committed in the repository.
      # Option 2: the agent's run uploaded it as an artifact; download it first:
      # - uses: actions/download-artifact@v4
      #   with: { name: logbook, path: . }
      - uses: Delfen-com/sovereign-agent-logbook/receipt-action@main
        with:
          logbook: logbook.jsonl
```

The Action always prints the receipt in the job log. Pull requests from forks
get a read-only token, so the comment cannot be posted there; the step then
prints a note and does not fail the job. Pin the action to a tag or commit,
and set `package-spec` to a version, for repeatable runs. By default
`package-spec` installs the latest release from PyPI; until a release that
contains `logbook receipt` is published, set it to
`git+https://github.com/Delfen-com/sovereign-agent-logbook@main`.

### Give the receipt content: a Claude Code hook

Receipts show what was logged. This hook logs one event after every tool call
in Claude Code. Put it in `.claude/settings.json` (needs `jq`):

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "*",
        "hooks": [
          {
            "type": "command",
            "command": "IN=$(cat); logbook --path logbook.jsonl log --agent claude-code --model claude --action \"$(echo \"$IN\" | jq -r .tool_name)\" --arg \"file=$(echo \"$IN\" | jq -r '.tool_input.file_path // empty')\" --approval auto --approval-rule 'Claude Code permission settings' --outcome success"
          }
        ]
      }
    ]
  }
}
```

The hook cannot see whether you clicked "allow", so it records `approval=auto`.
Only the file path is logged, never the command text. To record a human
approval, log it with `--approval human --approved-by NAME` from your own
approval step. The hook command was run here with sample input; it has not
been run inside a live Claude Code session.

## What an event looks like

```json
{"spec":"0.1","seq":42,"id":"…","ts":"2026-11-05T20:41:03.123456+00:00",
 "prev_hash":"9f2c…","hash":"3a1b…",
 "agent_id":"invoice-bot","model":"mistral-small-4",
 "action":"pay_invoice","arguments":{"amount":1250,"iban":"***masked***"},
 "reason":"Invoice 2026-118 matches PO 4471 and is under the auto-approval limit",
 "approval":"auto","approved_by":null,"approval_rule":"pay-under-2000-matched-po",
 "outcome":"success","result_summary":"Paid via bank API, ref 88213",
 "run_id":"task-7f3e","tags":["finance"]}
```

Field meanings are normative in [SPEC.md](SPEC.md). Every call to
`log_event` needs `agent_id`, `model` and `action`; the logbook rejects a
call without them. `model` is required on purpose: an auditor needs to see
which model version took each action.

## Trust: no black box

| What we promise | How you can check it yourself |
| --- | --- |
| Tamper-evident | Edit any line of a logbook file, run `logbook verify` |
| No outbound network | `tests/test_no_network.py`; the Dockerfile adds no network tooling |
| Tests are public and run on every change | The CI badge above links to every run |
| We say what it does **not** protect against | [THREAT-MODEL.md](THREAT-MODEL.md) |
| We say which AI Act articles it helps with, and which it does not | [docs/ai-act-mapping.md](docs/ai-act-mapping.md) |
| The format outlives the software | [SPEC.md](SPEC.md), Apache-2.0 |
| Security issues have a process | [SECURITY.md](SECURITY.md) |
| Decisions are recorded | [ROADMAP.md](ROADMAP.md), [CHANGELOG.md](CHANGELOG.md) |

## Not tied to one platform

GitHub is where most developers look, so this is the working repository.
An identical mirror on EU-hosted infrastructure is planned so that the code
never depends on a single platform; the target is being chosen and will be
recorded in [ROADMAP.md](ROADMAP.md). Until then, `git clone` gives you a
complete copy — that is the point of git.

## Hosted version

If you would rather not run a server, a hosted version on EU-only
infrastructure (Hetzner, Germany / Scaleway, France) with retention
policies, a monthly audit export and a daily anchor is planned. Every day,
the latest `seq` and hash would be signed and sent to the customer.
Customers who need it can have it sealed by an EU qualified timestamp
service (eIDAS). Only this fingerprint leaves the server, never the log's
content. So neither the customer's team nor Delfen could shorten or rewrite
the record unnoticed.

Terms as offered on [delfen.ai/logbook](https://delfen.ai/logbook):
€29 per month excluding VAT, 30-day free trial, cancel any time; if the
hosted version is not live by the end of a trial, the trial is cancelled
rather than charged.

## Licence

Apache License 2.0. Built in the Netherlands by [Delfen](https://delfen.ai).
Contributions welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
