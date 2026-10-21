# R6 · Sandboxing reviewed tool code on users' own PCs

Status: handed to Johannes to run, 2026-10-21.

Feeds: ADR-0015 (tools run on the host's connector), connector.md "As built: the Python tool
runtime" (its honest limits), Q-82 (a WASM runtime), and Johannes's statement of 2026-10-21
([verbatim](../../sources/johannes-intent-2026-10-21.md#follow-up-same-morning-verbatim)):
lightweight, industry standard, swappable later, with the toolchains such jobs need (Python,
Rust, Lua) and room to extend; containers if needed; or the way T3 Code does it.

```text
Research task: What is the current industry-standard way to run untrusted or semi-trusted code (scripts and small programs written by other people or by AI agents) on an end user's own desktop computer, cross-platform (Windows, macOS, Linux), so that the code can only read and write explicitly granted folders, has no network unless granted, cannot read the user's other files or credentials, and has resource limits, while staying lightweight and easy to install?

Background (neutral): A desktop companion process (Node.js) runs small reviewed programs on the user's PC on behalf of a web application. Programs are Python today (with native wheels such as numpy, torch and sentence-transformers for a local embedding model), JavaScript/Node, and possibly Rust and Lua later; the set of toolchains should be extensible. Each run gets an input folder, an output folder, optionally one granted project folder (read-only or read-write) and a local model folder; no secrets, no network by default; timeouts and memory limits. Today isolation relies on Node's permission model and a Python audit hook (PEP 578), which are not operating-system boundaries. Many users run Windows 11; some have Docker Desktop or WSL2, many do not. Memory on the PCs is limited, so a resident virtual machine per run is undesirable. The design must be swappable later.

Questions:
1. Which OS-level mechanisms do AI coding agents and developer tools use today to sandbox the commands and code they run on users' machines, per platform? Cover at least Anthropic Claude Code (its sandbox runtime), OpenAI Codex CLI (its sandbox modes, including its Windows sandbox), Google Gemini CLI, Cursor, VS Code / GitHub Copilot agent mode, Zed, Goose, OpenHands, and the T3 Code desktop app (how it delegates sandboxing to the agent providers), plus others of comparable weight. For each: mechanism per OS (for example Seatbelt/sandbox-exec, bubblewrap, Landlock, seccomp, Windows restricted tokens, AppContainer, Job Objects, Windows Sandbox, WSL2, containers, microVMs), what is enforced (file system, network, processes), and documented limitations or bypasses.
2. How do container-based options compare for this use on desktops: Docker Desktop, Podman (machine on Windows/macOS), Rancher Desktop, containerd/nerdctl, gVisor, Kata, Firecracker-based microVMs, Apple's container framework, WSL2 distributions? Report install burden, licence terms for organisational use, idle and per-run memory and start-up latency (with sources and measurement conditions), Windows support, and GPU access if relevant.
3. How mature are WebAssembly runtimes (Wasmtime, WasmEdge, Wasmer; WASI preview 2 / component model) for running Python (CPython/Pyodide), Rust and Lua programs with native extensions such as numpy or torch? What cannot run, and what does capability-based isolation guarantee?
4. Which cross-platform sandboxing libraries or tools exist that a Node.js process can drive (for example Anthropic's open-source sandbox runtime, nsjail, firejail, minijail, landrun, sandbox-exec wrappers, Windows AppContainer helpers), with their licences, maintenance activity and security record?
5. How do these approaches provide language toolchains (Python with pinned dependencies, Rust, Lua, Node) inside the sandbox, keep them cached between runs, and let a project add a toolchain without an administrator?
6. What do security advisories, CVEs and peer-reviewed or practitioner security analyses report about escapes from each mechanism, especially on Windows?
7. Given the constraints above, what layered designs are recommended in practice (for example OS-native sandbox by default, containers where available, WASM for pure code), and how are they abstracted so the mechanism can be swapped later?

Method and output:
- Write the whole report in English.
- Use primary sources (official documentation, source repositories, security advisories, specifications, peer-reviewed papers). Mark secondary sources such as blog posts as such.
- For every source give: authors or organisation, title, venue or site, date, DOI or URL, access date. Number sources [S1] for practice and [P1] for papers.
- Attach a source number to every factual claim and say what kind of evidence it is (documentation, specification, peer-reviewed, preprint, practitioner report).
- Memory and latency figures must come with their source and measurement conditions; say when no reliable figure exists.
- Report contradicting evidence, null results and unknowns explicitly. Do not fill gaps with assumptions.
- Deliver: a comparison table of the agent tools (question 1), a comparison table of the mechanisms per OS (questions 1 to 4) with enforcement, install burden, memory, latency, licence and maturity, a short narrative per question, open problems, and the full bibliography, also as BibTeX.
```
