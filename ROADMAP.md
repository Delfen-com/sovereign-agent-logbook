# Roadmap and decision log

What is planned, what was decided, and what was rejected — in the open.

## Planned

| Item | Why | Status |
| --- | --- | --- |
| **Anchoring with pluggable targets** — on a schedule, write the latest `(seq, hash)` (a sequence number and a 64-character hash, no content) to a place the log owner cannot edit alone. One interface, several targets: (1) a plain second place — signed email to the DPO, a ticket, a second host; (2) an eIDAS qualified timestamp, which EU law presumes accurate for its time and the data it covers (eIDAS Art. 41(2)); (3) OpenTimestamps (public, free); (4) EBSI, the EU member-state blockchain, for public-sector buyers. Will ship (1) and (2) first. Target (2) is also the second layer of the hosted version. | Closes the truncation gap in `THREAT-MODEL.md`; gives a verifiable "blockchain" answer without putting the log on a blockchain | Step 1 in 0.1.4: target (1) as a second file, run by hand. Step 2 in 0.1.5: `logbook timestamp` asks any RFC 3161 service for a stamp on the last anchor; a free service gives a time, not the qualified status. Schedule, a qualified provider and the other targets next — v0.2 |
| **Conversation fingerprinting** — optional field holding the hash of a full transcript stored elsewhere, so the logbook proves a conversation was not altered without containing it | Keeps personal data out of the audit log while still covering it | v0.2 |
| **Gateway mode** — sit between the agent and its tools so logging cannot be skipped | Closes the "agent didn't log" gap | v0.3 |
| **Refused outcome** — a new `outcome` value for a call that is refused before it runs, so a refusal gets its own row. Name and how it differs from `"escalated"` to settle in the issue; compatibility with v0.1 readers checked first | A refused call is often the first one an auditor asks about; raised on r/mcp | Before gateway mode lands |
| **Anchoring every n events** — as an option next to the time schedule | Asked on r/mcp; some setups care about event count more than time | With anchoring, if users need it |
| **Retention policy** — rotate files by month, keep the chain across files | Needed for real deployments | v0.2 |
| **MCP conformance report** — run the official MCP conformance suite in CI and publish the result | "Agnostic" should be verifiable | When the suite is stable enough to run unattended |
| **Signed container + SBOM** — sign the image, publish a software bill of materials | Reproducibility for auditors | v0.2 |
| **A2A agent card** — describe the logbook as an A2A-discoverable service | Agent-to-agent setups | v0.3 |
| **EU-hosted mirror** — candidates: self-hosted Forgejo on a Hetzner box (full control, ~€5/month), CodeFloe (Swiss, young), an EU-hosted GitLab | Platform independence that matches the sovereignty claim | Decide in week 2 |
| **Hosted version (EU)** — daily anchor sent to the customer, and, for customers who need it, sealed by an EU qualified timestamp service (eIDAS); only the fingerprint is sent, never the log's content; retention; monthly audit export | A record neither the customer's team nor Delfen can change unnoticed | Being prepared; reservations open on delfen.ai/logbook |
| **Dutch README** | Half the first audience reads Dutch first | Soon |

## Decided

| Date | Decision | Reason |
| --- | --- | --- |
| 2026-11-05 | Format is JSON Lines + SHA-256 hash chain, nothing fancier | Re-implementable in any language in an afternoon; auditors can read it with `cat` |
| 2026-11-05 | The log format is a separate, Apache-licensed spec (`SPEC.md`) | A standard is earned when other people's tools write to it |
| 2026-11-05 | Public from the first commit | Trust claims only mean something when the code is readable |
| 2026-11-05 | Python reference implementation, MCP SDK 2.x | Widest reach among people building agents today |
| 2026-11-05 | Keep an EU-hosted mirror; **not** on Codeberg (its terms are written for non-commercial free-software projects, and this project has a company behind it and a paid hosted version planned) | Do not depend on one platform, without building on a host that could reasonably ask us to leave |
| 2026-11-12 | Gateway mode makes logging required for agents behind it; the opt-in recorder mode stays for setups where nothing can sit between the agent and its tools | Both are real deployments; the threat model already says which guarantee each one gives |
| 2026-11-12 | A refused call will get its own `outcome` value in `SPEC.md` before gateway mode lands | In gateway mode the logbook sees calls that never run; leaving them out would hide the decision an auditor asks about first |
| 2026-11-30 | A deny list refuses events before writing; the rules stay in the owner's files, never in the package or the log | A line can never be removed from a chain, so work that must stay out of a log has to be stopped at the write. Found by using the logbook for our own agents |

## Rejected

| Idea | Why not |
| --- | --- |
| Storing the log **on** a blockchain | Slow, costly, and every entry becomes public and permanent — a privacy problem. Anchoring a fingerprint to one (see Planned) gives the guarantee without the cost |
| Storing the log in a database by default | A plain file is easier to audit, back up and verify independently |
| Sending logs to a Delfen-hosted service by default | The whole point is that the log stays with the owner |
