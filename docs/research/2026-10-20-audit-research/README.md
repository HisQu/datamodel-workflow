# Audit research AR-1 and AR-2 (2026-10-20)

These two reports answer the research tasks set in the
[architecture audit](../../architecture-audit-2026-10-20.md). The audit calls them R-1 and R-2.
They are filed here as **AR-1** and **AR-2** so they don't clash with the R1 to R3 tasks in
[tasks/](../tasks/).

| ID | Question | Original (unchanged) | Feeds |
|---|---|---|---|
| AR-1 | May consumer subscriptions (Claude Pro/Max, ChatGPT Plus/Pro, Google AI Pro/Ultra) and KISSKI/SAIA keys be driven programmatically, and may one person's access serve other people's prompts in a shared team chat? | [ar1-consumer-ai-terms.md](ar1-consumer-ai-terms.md) | C-3, Q-19, Q-42, audit D-5 and AUD-59 |
| AR-2 | How does the 2023–2026 literature evaluate LLM-assisted ontology engineering, and how should two versions of one modelling workflow be compared? | [ar2-llm-ontology-evaluation.md](ar2-llm-ontology-evaluation.md) | audit AUD-58, Johannes's starter-example decision, R3 related work |

- **Run by:** Johannes, browser-based deep research. The tool and model are not stated.
- **Language:** German.
- **Capture:** 2026-10-20. Both files are byte-identical to the attachments he gave the audit thread (checked with `cmp`).
- **Citation markers:** `cite…`/`file…` tokens are the research tool's internal source references. They are kept as delivered.

**Status:** filed only. Not done yet: the citation audit, LIT IDs in `papers.toml`, and IMP
entries (steps 2–4 of `.claude/skills/research-task/SKILL.md`). Until then, quote these
reports as unaudited. In particular, AR-1 marks several conclusions as **[Inference]**.
The audit's summary of what they mean for DMW is in
[architecture-audit-2026-10-20.md §9](../../architecture-audit-2026-10-20.md#9-research-results-ar-1-and-ar-2).
