# Original Skills MCP and sandboxing

[[00 Index]] · [[Skills MCP and sandboxing]] · [[Gemini Skills MCP and sandboxing]]

[Supplied original report](../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md)

Checked 2026-10-19. The 2026-10-20 directory is a supplied source label. These authored audits independently resolve original attributions; opaque original citation markers do not recover an original browser snapshot.

## Conclusions

Portable skill packaging and progressive disclosure are documented. Discovery, permission annotations, Node restrictions, Wasm host authority and OS containment are different boundaries. Review and test the actual workload; no reviewed tool is proven universally safe.

## Audits and corrections

[Completed authored audit: agent-skills-mcp-and-sandboxing](../../literature/agent-skills-mcp-and-sandboxing.md)

The report separates portable skill instructions, versioned executable tools and locally enforced execution rights. It recommends Deno for new JavaScript/TypeScript tools, Wasmtime/WASI for stricter isolation, and native CPython with a pinned environment for compatibility. It proposes platform-specific OS layers, a connector broker that retains secrets, schema validation, digest-bound review, local content-addressed storage, lazy loading and selective result caching. Its main factual foundations are sound. Its rankings, exact deployment stack and predicted DMW benefits remain untested. The exact MCP revision and Deno broker are verified, rather than guessed or dismissed as future inventions. [LIT-065](../../literature/agent-skills-mcp-and-sandboxing.md#lit-065--exact-mcp-2026-07-28-revision), [LIT-072](../../literature/agent-skills-mcp-and-sandboxing.md#lit-072--deno-permission-broker-protocol)

DMW already separates reviewed process items, connector execution and recorded results. Its current proposal deliberately uses Node subprocess restrictions with review as the principal trust decision. It does not claim an OS sandbox. The report proposes a stronger execution boundary and a different artifact format. This audit does not accept those changes. [P-2 to P-6](../../../components/processes.md#p-2--tools-are-versioned-items-one-script-with-a-declared-interface), [ADR-0015](../../../adr/0015-tools-run-on-the-hosts-connector.md)

Johannes's intent favors local execution, small skills, versioned processes, control over folder access and reuse of the v1 embedding flow. His source record is labelled 2026-10-20; it is treated here as supplied design intent. In particular, new sandbox tiers should not force replacement of the sentence-transformers path or a provider-only embedding route. [Intent](../../../sources/johannes-intent-2026-10-20.md), [Vector design](../../../components/vector-search.md)

## Counting and source provenance

29 original source records. Independent report-claim denominator: 58; yes 43, partly 10, no 0, not verifiable 5. The vector report combines 40 embedding/index claims and 16 normalization claims from its two non-overlapping audits. These claim units are separate from source-bundle verdicts.

[[agentskillsndformat|LIT-060]], [[anthropicndcodeskills|LIT-061]], [[anthropicndagentskills|LIT-062]], [[openaindbuildskills|LIT-063]], [[microsoftndvscodeskills|LIT-064]], [[mcp2026revision|LIT-065]], [[mcp2026toolrevisions|LIT-066]], [[mcp2026security|LIT-067]], [[wright2022jsonschema|LIT-068]], [[mcp2026typescript|LIT-069]], [[mcpndpython|LIT-070]], [[deno2026permissions|LIT-071]], [[denondbroker|LIT-072]], [[denondrun|LIT-073]], [[nodendpermissions26|LIT-074]], [[wasmtimendsecurity|LIT-075]], [[wasindinterfaces|LIT-076]], [[pyodidendcompatibility|LIT-077]], [[bubblewrapndisolation|LIT-078]], [[linuxndlandlock|LIT-079]], [[microsoft2025appcontainer|LIT-080]], [[microsoftndjobs|LIT-081]], [[applendsandbox|LIT-082]], [[astral2026uvlock|LIT-083]], [[dockerndrootless|LIT-084]], [[node2025permissions24|LIT-085]], [[quinn2020sandboxexec|LIT-086]], [[alexander2026skillsextension|LIT-087]], [[linuxndseccomp|LIT-088]]

Later claim attributions and corrections are preserved in the linked Gemini note and appended source-note sections. They do not replace these original claims.

[Research index](../../index.md) · [Implications for DMW](../../implications-for-dmw.md)
