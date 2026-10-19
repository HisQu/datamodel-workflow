# Public Gemini research captures

The folder label `2026-10-20` is supplied source metadata. These public shares were fetched on **2026-10-19 UTC**. Each capture records its actual UTC fetch timestamp, original share title, source URL and resolved URL. The first heading in each file is the original report title.

| ID | Public source | Topic and capture | Body characters | Citation IDs | URLs in share data |
|---|---|---|---:|---:|---:|
| GEM-001 | [zHINY1Q1Vos3](https://share.gemini.google/zHINY1Q1Vos3) | [Agentic ontology lookup](agentic-ontology-lookup.md): OWL/SHACL tool primitives, serialization, stopping rules and lookup evaluation | 46,270 | 70 | 373 |
| GEM-002 | [vRxIZeUempik](https://share.gemini.google/vRxIZeUempik) | [Local-first vector search](local-first-vector-search.md): historical Latin/German embeddings, low-memory indexes, hierarchical scopes and example selection | 66,246 | 77 | 458 |
| GEM-003 | [Md525P5ctrlX](https://share.gemini.google/Md525P5ctrlX) | [Safe versioned agent skills](safe-versioned-agent-skills.md): local confinement, tool declarations, review gates and artifact caching | 72,930 | 61 | 348 |
| GEM-004 | [pE1HdpldGPNu](https://share.gemini.google/pE1HdpldGPNu) | [Multi-provider capability discovery](multi-provider-capability-discovery.md): introspection, registries, overrides, probes and provenance | 66,795 | 69 | 355 |
| GEM-005 | [0SrT8LEgZAnY](https://share.gemini.google/0SrT8LEgZAnY) | [Efficient forkable agent sessions](efficient-forkable-agent-sessions.md): ACP sessions, prompt caching, log replay, compaction and budgets | 58,944 | 69 | 374 |

Total: **5/5 captured**, 311,185 report-body characters, 346 citation IDs and 1,908 URL occurrences across the five per-share deduplicated URL lists. URLs can recur between reports.

## Capture method

`../tools/fetch_gemini.py` adapts the existing OWL-RS public-share workflow: follow the public short link, then POST the share ID to Gemini's `ujx1Bf` batchexecute RPC. It sends no cookies, account credentials or personal contact parameters. Each request has a 30-second socket timeout, at most two attempts and a 64 MiB response limit.

The extractor decodes complete RPC frames. It requires a report node with a title, Markdown body, matching duplicated body, section headings and citation markers. It rejects ambiguous reports and missing citation IDs. It does not select the longest string: share data also contains prompts, progress text and HTML visualizations.

The decoded report body is preserved verbatim between the capture-metadata comment and `<!-- End of verbatim report body -->`. The appended citation map resolves the original `[cite: N]` markers. The final URL inventory retains URLs from all decoded share strings, including Google, gstatic, query strings and text fragments. It therefore also contains interface and visualization URLs; it is not a list of verified primary references. Separate generated HTML visualizations are not rendered into the report body.

Raw RPC responses and retrieval status files remain in ignored `../corpus/gemini-rpc/`. The trackable Markdown contains the original report body and captured URLs, so it remains useful without the raw scratch.

## Limits and review

These reports are secondary sources. Capture success means the public report and its citation mapping were retrieved, not that titles, dates, numbers, links or claims are correct. Primary-source checking is separate. No corpus entry or LIT ID is created by capture. Supplied dates and future-looking statements inside the reports remain unchanged.

The RPC schema is undocumented and may change. A failed or incomplete extraction records a failure in ignored scratch and writes no replacement report. The tool cannot recover content that the public share does not expose.

From `docs/research`, capture one share with:

```powershell
python tools/fetch_gemini.py zHINY1Q1Vos3 2026-10-20-gemini/agentic-ontology-lookup.md --source-label 2026-10-20
```

Offline re-extraction is available with `--from-raw corpus/gemini-rpc/zHINY1Q1Vos3.rpc.txt`; its metadata identifies replay mode. Re-running capture deliberately replaces the named capture file. Keep curated audits in separate notes.
