# ADR-0046: The connector sets up the PC from what reviewed tools name by digest

- Status: accepted by the orchestrator on Johannes's delegation of 19 Nov 15:27; he may reverse
  ([his words](../sources/johannes-intent-2026-10-27-frontend.md), "Stop reinventing components; and
  the reviews have skills for their size", 19 Nov 15:27: "take them for me if you find industry
  leading reasearch grounded ways to do that")
- Date: 2026-11-19 (drafted 2026-11-15 as R3)
- Deciders: the orchestrator, on Johannes's delegation
- Requirements: FR-CONN-1, FR-CONN-3, NFR-10; connector.md H-2; ADR-0015, ADR-0018, ADR-0036,
  RE-2. Issues #203, #207, #208; also #205, #206, #212, #214.

## Context

Johannes, 13 Nov 19:58 ([source](../sources/johannes-intent-2026-10-27-frontend.md)):
> Important is that we make sure ownership is clear. The connector should be responsible for connecting the PC and setting it up. I would go so far to argue it needs to be able to pull files and setup libraries but we can't release new versions for any library or file source. We need to design this more generally, so that we can actually have computer use full capabilities anyone could need of the DMW, and have their ability to lever the potential of llms as if on their local sub

On 12 Nov, connector 0.1.10 lacked the `embedding` wheel and a step blamed the internet. The tester
needed a log, a TOML edit, a self-built wheel, and had to tell two processes apart (#206, #207).
Johannes, 12 Nov 13:59: "the update button needs to be in the App, not only in the connector!"
12 Nov 15:00: "the connector should solve the shitty pytorch version problems, is that possible?"

What already works without a release: the server sends tool files, the SDK and inputs by digest,
and the connector caches them by digest. Embedding weights come once per PC at a pinned revision.
Third-party packages come from PyPI and PyTorch's index, with hashes required. What still needs a
release: first-party wheels that are on no public index (`embedding`; RE-2).

The practice this record follows: artefacts addressed and checked by digest (pip's hash-checking
mode, lock files, npm's integrity field); known-good versions pinned by a release; a capability
probed on the machine, with a safe fallback.

## Ownership

| Who | Owns |
|---|---|
| Connector | connecting the PC (pairing, one process, restart, its own updates); setting it up: uv, Python, tool environments, supplies fetched and checked by digest, the graphics-card probe and the checked card environment, the bundled agent programs; the sandbox; the local log with raw text |
| Server | relays tool files and supplies (bytes only DMW has); the reason codes of every failure, which the web app words (NFR-5); the app's controls; never names a local path, URL or program file |
| Library item (tool) | declares what it needs, reviewed with it: packages, first-party supplies with digests, embedding model and revision |
| Project | which library version its Runs use; nothing about a PC's setup |
| PC owner | consents to each tool version, which covers its digests; bundled or own agent program; the two approval settings (#205); limits and `torch_backend`. Their own agent install is never touched (27 Oct) |

## Options (how a tool gets what it needs without a release per library or file source)

1. **Carry it in the release (today).** Rejected by his words: every wheel bump is a release, and
   a release built without the wheel broke testers (#206).
2. **Everything by digest from the DMW server.** The server would mirror every byte, PyPI
   packages, PyTorch builds and weights included. Rejected: card builds with NVIDIA's libraries
   run to gigabytes, and mirroring them is redistribution, a licence question. A digest gives
   integrity wherever the bytes come from. Kept from it: an approved digest decides.
3. **Digests in the reviewed tool; bytes from where they live (taken).** The tool names by digest
   every supply that no public index has. The server serves only those. PyPI, PyTorch's index and
   Hugging Face stay the sources for the rest.
4. **Build or fetch anything, private sources by the person's credentials.** Rejected: breaks H-2.
5. **A container image per tool.** Rejected: not native or memory-light; Docker or WSL on Windows.

## Decision

**D-1 Supplies.** A tool's `dmw-tool` header may list `[[supplies]]`: `kind` (`python_wheel`),
`name`, `version`, `file` (a wheel's name carries its platform tags: one entry per platform where
wheels differ), `sha256`, `size_bytes`. The server keeps supply files by digest in one folder
(`threads.connector_hub.supply_folder`, filled at deploy from `tool_wheels.toml`). It names this
run's supplies in the tool turn, behind the feature `tool_supplies/1`. A connector without that
feature gets `connector_outdated` for such a tool.
In the ToolRunner's prepare step, before uv, the connector fetches the supplies through its
file-set reader into its bounded digest cache (`FileCache`; no second cache). It checks each one
against the digest in the approved tool text, which it reads itself. It hands the wheels to uv as
it hands the carried ones today. A missing or wrong supply fails before the tool's time starts.
Fail-closed stays: a first-party name without a supply never reaches a public index. Only once
connectors that fetch supplies are in use does the server refuse a tool that pins a package of
`tool_wheels.toml` without its supply, and the release stops carrying wheels. Earlier, that
refusal would refuse every stored tool version while connectors still carry the wheel.
`kind = "file"` (a supply that is not a wheel) is not built: no tool needs one yet.

**D-2 Trust.** A digest is reviewed with the tool, in the library's change review, and approved
with it, as consent to that tool version. Admission binds the approved reference to the bytes:
the reference must end in the tool text's blob ID, so a compromised server cannot reuse an approved
reference for other text. Built in the connector-safety package, before any supply.
Inherited (ADR-0015): the server relays "automatic" approval and web answers, so a compromised
server can still run a tool unasked.
H-2 holds for tool environments: wheels only, installing runs no code, no SSH or Git variables.
Setup does run supply code unconfined (the embedding-model fetch), so digests come only from the
approved file, and D-3's card check runs under the launcher.
Third-party packages keep today's trust (index, hashes at resolve time, `--exclude-newer`). Agent
programs run unconfined with the person's sign-in, so only a release pins them.

**D-3 Graphics card (#208).** The connector probes card and driver once per start, bounded, and
keeps the result in memory. The PC's page in the app shows it.
Tool environments keep today's `torch_backend = "auto"`, so PyTorch's build for the PC's card.
A card environment counts as ready only once `import torch` and a card check pass in it, under the
launcher, before the tool's time starts. Otherwise the CPU environment runs and the step says so.
`torch_backend = "cpu"` opts a PC out.
Real memory is the limit already (98c21e300). A thread cap per step (#207) is built in the
connector-safety package.

**D-4 Failure text.** As agreed on 15 Nov, a Run shows only DMW's wording of a cause. The
connector sends reason codes and checked fields (stage, exit code, declared package and version,
limit), never the agent's or the tool's words. The PC's log keeps the raw text.
*Amended 2 Dec* (Johannes, 17:22, on D-4: "Redacted and bounded (Recommended)", recorded in
`docs/sources/johannes-intent-2026-10-27-frontend.md`): a failed agent turn also carries the
agent's own words in `details.agent_message`, redacted by the connector and the server and
bounded; the tool's words stay out.
"Copy diagnostics" in the app copies structured facts only: versions, programs, the probe,
supplies and reason codes. A raw tail shows only on the connector's own page. This supersedes
#207's box "from the log: … stderr".

**D-5 Agent program button (#203 part 2).** The app's page of the PC shows each agent's program
(bundled or own, its version, the tested version). It offers "Use the tested program": the
connector downloads the bundled program the release pins, checks it, and switches to it. Only the
PC owner may press it. A step that failed because of the program offers it too. Updating the
person's own install is not offered: it would break the 27 Oct decision. Newer tested programs
come only with a connector release; there is no separately signed update list.

**D-6 One connector on Linux (#207).** The app's update control needs a tray (`updates/1`). Linux
runs a systemd user service (`Restart=on-failure`), which, where installed, is the only runner:
`pair` and `run` hand over to it. A restart from the app (`restart/1`, PC owner only) or
`dmw-connector restart` makes the lock holder exit for systemd to start it again. Without systemd,
the command starts it. Either way it names any other process. Not checked: a Linux tray; how the
tester got two processes.

## Compatibility

Within `dmw-connector/1`, fields are only added, always optional, and both sides ignore unknown
fields. The server sends a PC a command only under a feature that PC listed. Otherwise it answers
`update_needed` (a control in the app) or `connector_outdated` (a tool turn). Connectors in the
field update on their own schedule, so each slice proves both directions: an older connector
against the new server, and a new connector against the older server.

## Consequences

- One release brings D-1's connector side. After it, a library or file-source change is a library
  change and a deploy. A wheel bump changes the tool files that pin it: new tool versions and new
  consent, as intended.
- **Stored formats:**
  - S-1 `dmw-tool/1` gains optional `[[supplies]]`.
  - S-2 a tool's graphics-card declaration: **not built.** Today's automatic choice stays for every
    tool; a card environment counts only after its check passes, and the CPU environment is the
    fallback. Known cost, unmeasured: on a PC with a card, embed-units and vector-query share an
    environment that downloads PyTorch's card build and never uses it. A declaration waits for that
    measurement.
  - S-3 the wire's `tool_run.start` names supplies, inside `input_digest`.
  - S-4 `dmw-run/1` names the folder of `file` supplies: **not built**, until a tool needs a supply
    that is not a wheel.
  - S-5 `tool-consent.json` requests and library offers show the supplies.
  - S-6 the PC's environment key `dmw-python-environment/2` becomes `/3`: supply digests replace
    `carried_wheels`, so environments build once more.
  - S-7 a stored probe record on the PC: **not built**: the probe is cheap and repeats at each start.
  - S-8 the server's supply folder and its setting.
  - S-9 a failed turn drops `agent_message`; stored entries keep theirs.
  - S-10 the PC's report gains the probe, the programs and their versions.
  - S-11 the release stops carrying `tool-wheels/`.
  `request.json` (the SDK's) does not change.
- Acceptance needs the shipped connectors, not a source run (#206, #208): Windows and Linux, with
  and without a card; the CPU fallback; a substituted supply and a reused reference refused. The
  fleet has no Windows PC without a card, no Linux PC with one, and no Mac. Its one Windows PC
  with a card is Johannes's own, without a test role. What no fleet PC can show is reported as
  unproven.
- macOS stays unproven: no Mac on the fleet. That covers the memory reader, the probe (Apple's
  graphics aren't CUDA), launchd as the one runner, and supplies. Whether one `embedding` wheel
  fits every system is not checked.
- Left out: drivers (never administrator rights), a third-party lock, Q-83, W2-2, #210.
  "Computer use full capabilities" asks more (desktop agents, local LLMs, other runtimes), each
  with its own owner.

## Answers to the draft's questions (the orchestrator, on his delegation)

1. Who keeps supply bytes: the DMW server, first-party only; public sources stay.
2. Newer tested agent programs without a release: not now; a program runs with the person's
   sign-in, outside the sandbox.
3. Third-party packages: keep resolving on the PC.
4. "as if on their local sub": open, and his to answer. It decides what "computer use full
   capabilities" adds after this record; nothing here depends on it.

## Build slices

Built in this order in package `connector-setup`. Sizes are estimates in product lines, tests not
counted.

| Cut | What | Owner | Size | Ships by |
|---|---|---|---|---|
| 0 | Approvals bound to bytes, failure text, thread cap: the accepted connector-safety package merged | connector | ±40 | release |
| 1 | Agent program in the app, "Use the tested program" (D-5, S-10 programs) | connector agentPrograms; server hub and route; web | 250 | deploy + release |
| 6 | Copy diagnostics (D-4) | web | 40 | deploy |
| 2 | Probe, checked card environment, CPU fallback (D-3, S-10 probe) | connector tools/python; server report; web | 250 | deploy + release |
| 3 | Supplies, server (D-1, S-1, S-3, S-8) | server content/process, connector_hub | 190 | deploy |
| 4 | Supplies, connector (D-1, S-5, S-6) | connector tools/python, fileSets, consent | +150/−20 | release |
| 5 | One process, restart (D-6) | connector packaging, cli, runtime; server; web | 180 | deploy + release |
| 7 | The release carries no wheels; the server refuses a first-party pin without its supply (S-11) | connector release build; server | +20/−60 | release + deploy, once cut 4 is in use |

## As built

- Cut 1: until the single runner (cut 5), two connectors on one PC can overwrite each other's
  settings in connector.toml. The answer a person gets is still true for the connector that answered.
- Cut 1: "Use the tested program" applies to new sessions, as every agent setting does; a session
  already open keeps its program until its Thread ends. The answer says so.
