# Provider capabilities

24 LIT source records; 24 verified identities; 0 unresolved. Source support: 1 no, 7 partly, 16 yes.

Audit checked **2026-10-19**. Source clusters count once as sources. They are not unique-paper counts. All resolved notes are conservatively skimmed; no complete-paper study is asserted.

[Completed literature audit](../../literature/provider-capability-apis-and-registries.md) · [Original supplied report](../../2026-10-20-gpt6-pro/capability-discovery.md) · [Research index](../../index.md) · [Implications](../../implications-for-dmw.md) · [[00 Index]]

## Report summary and DMW comparison

The report argues for discovery adapters that know API shapes, an evidence store, explicit unknowns and overrides, scoped metadata, selective probes and recorded selection decisions. It recommends Models.dev and LiteLLM as enrichment and OpenRouter as broker evidence. It separates model, deployment, account, agent, tool and skill facts. This direction is well supported. Its exact schema, source ranking, implementation order and durability claims remain advice.

Comparison baseline: [Johannes's supplied intent](../../../sources/johannes-intent-2026-10-20.md), [capabilities CAP-1–CAP-5](../../../components/capabilities.md), [connector CN-4–CN-6](../../../components/connector.md), [threads T-4–T-5](../../../components/threads.md), [processes P-2, P-8–P-15](../../../components/processes.md), [vector search V-3–V-6](../../../components/vector-search.md), [content D-2](../../../components/content.md), and [MCP endpoint](../../../components/mcp-endpoint.md). Read alongside [ADR-0007](../../../adr/0007-thread-log-and-agent-sessions.md), [ADR-0008](../../../adr/0008-steps-and-workflows-as-pinned-definitions.md), [ADR-0015](../../../adr/0015-tools-run-on-the-hosts-connector.md), [ADR-0016](../../../adr/0016-skills-as-versioned-agent-skills.md), [ADR-0017](../../../adr/0017-capabilities-as-discovered-facts.md) and [ADR-0018](../../../adr/0018-curated-artifacts-and-local-derived-data.md). ADR-0007 is accepted; the inspected ADR-0008 and ADR-0015–0018 are proposed. This comparison does not accept them on Johannes's behalf.

## Sources

- [[openaindmodelinventory|LIT-090 — List models / Deprecations]] — documentation_cluster; skimmed; support yes.
- [[openaindmodelcatalogue|LIT-091 — Models / GPT-6.1 Sol Model]] — documentation_cluster; skimmed; support yes.
- [[openaindreasoningoutputs|LIT-092 — Reasoning models / Structured model outputs]] — documentation_cluster; skimmed; support yes.
- [[openaindratelimits|LIT-093 — Rate limits]] — documentation; skimmed; support yes.
- [[anthropicndmodels|LIT-094 — List Models]] — documentation; skimmed; support partly.
- [[anthropicndratelimits|LIT-095 — Rate limits]] — documentation; skimmed; support yes.
- [[google2026models|LIT-096 — Models]] — documentation; skimmed; support yes.
- [[googlendquotas|LIT-097 — Rate limits]] — documentation; skimmed; support yes.
- [[ollamandmodels|LIT-098 — List models / Show model details]] — documentation_cluster; skimmed; support yes.
- [[ollamandcontext|LIT-099 — Context length]] — documentation; skimmed; support yes.
- [[gwdgndsaia|LIT-100 — SAIA (API Management) / Available Models / Commercial Models]] — documentation_cluster; skimmed; support partly.
- [[modelsdevndrecords|LIT-101 — Models.dev: An open-source database of AI models]] — software_documentation_cluster; skimmed; support yes.
- [[modelsdevnddeployment|LIT-102 — LICENSE / Deploy]] — software_source_cluster; skimmed; support yes.
- [[litellmndcostmap|LIT-103 — model_prices_and_context_window.json]] — software_data_cluster; skimmed; support yes.
- [[litellmndloader|LIT-104 — get_model_cost_map.py / LICENSE]] — software_source_cluster; skimmed; support partly.
- [[jaffer2026costincident|LIT-105 — Incident Report: Invalid model cost map on main]] — incident_report; skimmed; support yes.
- [[litellmndstructured|LIT-106 — Structured Outputs (JSON Mode)]] — documentation; skimmed; support yes.
- [[openrouterndcatalogue|LIT-107 — Models]] — documentation; skimmed; support partly.
- [[openrouterndrouting|LIT-108 — Provider Routing / Models / Endpoints]] — documentation_cluster; skimmed; support yes.
- [[acpndinitialization|LIT-109 — Initialization]] — standard; skimmed; support partly.
- [[acpndsessionconfig|LIT-110 — Session Config Options]] — standard; skimmed; support partly.
- [[mcp2026discovery|LIT-111 — Tools / Versioning and Compatibility]] — standard_cluster; skimmed; support no.
- [[mcp2026deprecations|LIT-112 — Key Changes]] — standard; skimmed; support yes.
- [[rundgren2020jcs|LIT-113 — JSON Canonicalization Scheme (JCS)]] — standard; skimmed; support partly.

## Report-wide claims and evidence limits

These remain in the completed audit. Source notes retain their own exact summary and bounded claim content. The following audit section preserves the additional claim limits and failed-route evidence:

## Could not verify and inference limits

### Failed paths and recovery

- `https://docs.ollama.com/api/show` returned an internal fetch error and direct HTTP 404. The official index led to the verified LIT-098 documentation path. This is a moved/wrong documentation path, not evidence that Ollama's endpoint is fictitious.
- `https://docs.litellm.ai/docs/proxy/model_cost_map` failed and returned direct HTTP 404. The actual map, loader, incident report and structured-output docs were opened instead, LIT-103–LIT-106.
- `https://raw.githubusercontent.com/BerriAI/litellm/main/docs/my-website/blog/model_cost_map_incident/index.md` returned 404. The first-party published incident URL worked. A search found a third-party mirror, which was not used as final evidence.
- Old GWDG `/services/saia/index.html` and `/services/chat-ai/models/index.html` paths returned relocation-only pages. The `/services/ai-services/…` destinations were opened and read in LIT-100.
- `https://openrouter.ai/docs/api/api-reference/models/list-models-user` failed. The official SDK documentation was found through the official documentation index and read by direct HTTP. No private user catalogue was requested.
- `https://agentclientprotocol.com/protocol/v1/session-models` failed. The verified session-config page suffices for the named model-selector claim. No additional legacy model-selection contract is assumed.

All named substantive source identities have working evidence URLs above. Exact reconstruction of the report's tool tokens remains impossible from the supplied file. No named source is flagged as a suspected invention: the search failures were resolved or concern attempted paths, not evidence of fabricated publications. The issues are unsupported extrapolation and version mixing.

### Additional report-wide claims without a verifying study

- **C-CAP-01 — Universal absence claim. Support: not verifiable.** The opening says no universal cross-provider model-capability endpoint exists. The inspected APIs are demonstrably different, but a finite search cannot prove worldwide nonexistence. Safer wording: the inspected providers do not share one complete discovery contract.
- **C-CAP-02 — Registry ranking and independence. Support: not verifiable.** “Models.dev as primary bootstrap” and “LiteLLM as second independent registry” are recommendations. No accuracy, coverage, freshness, cross-copying or independence evaluation was supplied. Source diversity is useful; statistical independence is unproven.
- **C-CAP-03 — Five-year durability. Support: not verifiable.** The final paragraph predicts this evidence system remains functional through five years of changing providers and features. Sources support extensibility needs, not this future outcome. It is an untested DMW prediction.
- **C-CAP-04 — No code change for new model families. Support: not verifiable.** Data-driven normalization can avoid per-model code changes when schema and semantics remain known. New auth, operations, defaults, tool modes or limit semantics may require code. No longitudinal DMW test establishes the report's general prediction.
- **C-CAP-05 — Probe cost, determinism and guarantees. Support: not verifiable.** The proposed tiny probes are plausible but were not run. Generation is not necessarily deterministic. One success does not establish reliability; one generic 400, 401, 403, 429 or timeout does not prove an intrinsic capability is absent. Explicit unsupported-feature responses need their operation and account context.
- **C-CAP-06 — End-to-end snapshot and matching design. Support: not verifiable.** Multi-state capability values, conditional claims, field-specific precedence, dual hashes, immutable snapshots and configurable unknown policies are proposals, not a validated shared standard. A snapshot can reproduce DMW's recorded decision inputs. It cannot reproduce an opaque changing remote model or prove the chosen model was suitable.

## Open questions

Use the unverified claim units above to define any later experiment. No source-level yes verdict proves DMW effectiveness, safety, speed or cost. Decisions remain with Johannes.

## Completed Gemini supplement

[[Gemini Provider capabilities]] records the later report’s conclusions, corrections, complete citation map and advisory comparisons. [Authoritative source audit](../../literature/gemini/capability-discovery.md), checked 2026-10-19. Earlier cluster claims above retain their original scope and verdicts.

New audited source aliases: [[gem480-zed-agent-client-protocol|LIT-480]], [[gem481-ai-assistant-api-distributed-unlimited-media-bridge|LIT-481]], [[gem482-gwdg-kisski-chat-ai-and-saia-free-inferencing|LIT-482]], [[gem483-agent-client-protocol-acp-agentic-ai-knowledge-base|LIT-483]], [[gem484-raycast-store-models-dev|LIT-484]], [[gem485-claude-3-haiku-20240307-just-started-returning-errors-here-s-what|LIT-485]], [[gem486-vllm-environment-variables-runpod-documentation|LIT-486]], [[gem487-vllm-quirks-netclaw|LIT-487]], [[gem488-models-dev-api-routing-pricing-and-capability-checks-wavespeed-bl|LIT-488]], [[gem489-catalog-package-github-com-voocel-litellm-catalog-go-packages|LIT-489]], [[gem490-how-to-access-the-openai-api-service-through-endpoints|LIT-490]], [[gem491-openai-language-models-spice-ai-cloud-docs-spice-ai|LIT-491]], [[gem492-feature-request-machine-readable-model-capabilities-api-5-by-j-fe|LIT-492]], [[gem493-api-overview-openai-api-reference|LIT-493]], [[gem494-api-models-for-a-specific-feature-api-openai-developer-community|LIT-494]], [[gem495-issue-auto-fetch-models-fails-for-anthropic-connection-due-to-non|LIT-495]], [[gem496-environment-variables-holmesgpt-documentation|LIT-496]], [[gem497-ollama-docs-api-md-at-main-ollama-ollama-github|LIT-497]], [[gem498-pi-ollama-cloud-packages-pi|LIT-498]], [[gem499-how-to-use-ollama-apis-like-generate-chat-and-more-with-examples|LIT-499]], [[gem500-ollama-models-api-discover-amazon-bedrock-models-via-the-ollama-i|LIT-500]], [[gem501-in-depth-deploy-with-vllm-documentation|LIT-501]], [[gem502-deploying-llm-inference-on-cpus-with-red-hat-ai-inference-red-hat|LIT-502]], [[gem503-coco-ai-academic-cloud|LIT-503]], [[gem504-setting-up-aichat-with-academic-cloud-gwdg-supplied-title-only|LIT-504]], [[gem505-setting-up-your-computer-secai-llm-training|LIT-505]], [[gem506-api-usage-documentation-for-hpc|LIT-506]], [[gem507-chat-ai-documentation-for-hpc|LIT-507]], [[gem508-institutional-access-to-ai-services-documentation-for-hpc|LIT-508]], [[gem509-components-and-implementations-monapipe|LIT-509]], [[gem510-ai-toollab-llm-api-access-ag-generative-ki|LIT-510]], [[gem511-feature-request-add-support-for-agent-client-protocol-acp-issue-6|LIT-511]], [[gem512-the-agent-client-protocol-overview|LIT-512]], [[gem513-zed-acp-guide-connect-any-ai-agent-to-your-editor|LIT-513]], [[gem514-copilot-cli-acp-server-github-docs|LIT-514]], [[gem515-tracking-serve-acp-streamable-http-transport-implementation-statu|LIT-515]], [[gem516-github-agentclientprotocol-agent-client-protocol-a-protocol-for-c|LIT-516]], [[gem517-agent-client-protocol-changelog-md-at-main-agentclientprotocol-ag|LIT-517]], [[gem518-acpruntime-package-github-com-saaskit-dev-acp-runtime-go-go-packa|LIT-518]], [[gem519-docs-prompt-turn-page-lists-5-sessionupdate-variants-schema-v1-de|LIT-519]], [[gem520-calum-murray|LIT-520]], [[gem521-github-agentclientprotocol-registry-registry-of-agents-implementi|LIT-521]], [[gem522-agent-client-protocol-docs-rfds-auth-methods-mdx-at-main-agentcli|LIT-522]], [[gem523-anthropic-subscription-ai-connections-expire-after-8h-only-the-ac|LIT-523]], [[gem524-introduction-agent-client-protocol|LIT-524]], [[gem525-auto-sync-new-models-day-0-launches-litellm|LIT-525]], [[gem526-models-dev-makes-model-routing-feel-like-infrastructure|LIT-526]], [[gem527-how-model-use-has-changed-in-2025|LIT-527]], [[gem528-litellm-1-model-prices-and-context-window-json-at-litellm-interna|LIT-528]], [[gem529-bug-realtime-preview-model-prices-and-context-window-json-for-azu|LIT-529]], [[gem530-bug-on-litellm-import-an-http-request-to-model-prices-and-context|LIT-530]], [[gem531-openrouter-api-base-url-openai-compatible-endpoints|LIT-531]], [[gem532-for-ai-crawlers-text-only-openrouter|LIT-532]], [[gem533-skill|LIT-533]], [[gem534-multimodal-decisions-images-audio-and-video-in-the-openrouter-dec|LIT-534]], [[gem535-migrate-to-openrouter-in-one-prompt|LIT-535]], [[gem536-bug-anthropic-api-works-via-direct-v1-messages-call-but-openclaw|LIT-536]], [[gem537-scorecontent-ai-writer-wordpress-plugin-wordpress-org-deutsch|LIT-537]], [[gem538-llm-provider-configuration-tinymce-documentation|LIT-538]], [[gem539-vllm-serving-and-parser-contracts|LIT-539]], [[gem540-streaming-mode-with-tool-call-parser-hermes-returns-raw-text-inst|LIT-540]], [[gem541-model-deprecations|LIT-541]], [[gem542-thinking-controls-manual-budgets-and-migration|LIT-542]], [[gem543-structured-outputs|LIT-543]], [[gem544-gemini-function-and-generation-contracts|LIT-544]], [[gem545-gemini-thinking|LIT-545]], [[gem546-structured-outputs|LIT-546]], [[gem547-streamable-http-websocket-transport|LIT-547]], [[gem548-authentication|LIT-548]], [[gem549-llama-cpp-http-server-readme|LIT-549]], [[gem550-lifecycle-mcp-revision-2025-11-25|LIT-550]], [[gem551-migrate-to-the-responses-api|LIT-551]]
