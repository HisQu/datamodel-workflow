# Original Sessions caching and compaction

[[00 Index]] · [[Sessions caching and compaction]] · [[Gemini Sessions caching and compaction]]

[Supplied original report](../../2026-10-20-gpt6-pro/session-efficiency.md)

Checked 2026-10-19. The 2026-10-20 directory is a supplied source label. These authored audits independently resolve original attributions; opaque original citation markers do not recover an original browser snapshot.

## Conclusions

Canonical history, native session state and provider caches have separate authority and cost. Capability-gated restore can avoid replay, but arbitrary-boundary forks and cache hits are not portable guarantees. Summary and savings proposals need DMW evaluation.

## Audits and corrections

[Completed authored audit: agent-sessions-caching-and-compaction](../../literature/agent-sessions-caching-and-compaction.md)

The central design is sound advice and already largely present in DMW: keep the canonical log, native session state and provider prompt cache separate. Resume can avoid client history replay. It does not guarantee a provider cache hit or eliminate billed history. Generic ACP forking still does not guarantee a fork at an arbitrary DMW entry. A portable summary is a proposed context aid, not an exact replacement for history.

All verified external URLs below were opened and their relevant evidence read. Repository files were fetched from public upstream repositories, without opening local session data or credentials. Corporate documentation authors are named as organisations where no individual byline exists. RFD handles are preserved where a full personal name was not established. Living documentation has no inferred publication year: its retrieval date is explicit. Related pages are documented clusters and count as one source entry. The report's opaque citation markers cannot identify an original URL or revision by themselves. Independent matches do not recover those original snapshots.

**Source counts:** 23 entries, LIT-120–LIT-142. Verified source identities with at least one working primary URL: **22**. Unresolved original source identity: **1**. Entry support verdicts: **yes 21; partly 1; no 0; not verifiable 1**. A yes verdict supports the stated bounded claim, not the report's whole architecture or predictions.

**Report claim counts:** 50 non-overlapping claim bundles, SC-01–SC-50 below. **Yes 39; partly 5; no 0; not verifiable 6.** Repeated assertions in the original report count once. A bundle contains closely related assertions with one verdict; different evidential strength is separated. Supplementary current-source findings and advice are labelled separately and are not added to this denominator. Calculations can be correct even when deployment savings are untested.

## Counting and source provenance

23 original source records. Independent report-claim denominator: 50; yes 39, partly 5, no 0, not verifiable 6. The vector report combines 40 embedding/index claims and 16 normalization claims from its two non-overlapping audits. These claim units are separate from source-bundle verdicts.

[[acp2026resume|LIT-120]], [[acp2025fork|LIT-121]], [[acp2026usage|LIT-122]], [[acp2026v2sessions|LIT-123]], [[acp2026compaction|LIT-124]], [[anthropicndcodelifecycle|LIT-125]], [[anthropicndcompacthooks|LIT-126]], [[anthropicndsdksessions|LIT-127]], [[openaindappserver|LIT-128]], [[openai2026codexsource|LIT-129]], [[opencodendcontext|LIT-130]], [[opencode2026acpsource|LIT-131]], [[t3code2026acpruntime|LIT-132]], [[t3code2026claudefork|LIT-133]], [[anthropicndpromptcache|LIT-134]], [[openaindpromptcache|LIT-135]], [[openaindcompaction|LIT-136]], [[openaindagentstate|LIT-137]], [[google2026developercache|LIT-138]], [[googlecloud2026cache|LIT-139]], [[liu2024middle|LIT-140]], [[jiang2024longllmlingua|LIT-141]], [[codexndstartupunresolved|LIT-142]]

Later claim attributions and corrections are preserved in the linked Gemini note and appended source-note sections. They do not replace these original claims.

[Research index](../../index.md) · [Implications for DMW](../../implications-for-dmw.md)
