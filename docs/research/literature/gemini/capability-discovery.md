# Multi-provider capability discovery: citation and claim audit

## Scope, date and method

Audited [the assigned captured report](../../2026-10-20-gemini/multi-provider-capability-discovery.md) in full. Read [the earlier capability audit](../provider-capability-apis-and-registries.md), including all LIT-090–LIT-113 records. Relevant ACP, skills, schema and embedding records in the other original literature clusters were checked for identity reuse. This is an independent audit of the captured report's new claims. The original reports and audits are unchanged.

**Actual checked date: 2026-10-19.** Work began at 11:09:17 UTC / 13:09:17 Europe/Berlin, UTC+02:00, from the machine clocks. The report folder and supplied intent/spec proposals are labelled 2026-10-20. Those labels are not the verification date. No future event was treated as completed because of the label. Dates on fetched living pages describe those pages, not immutable historical snapshots.

All 69 citation-map URLs were opened. Direct public HTTP retrieval was batched; relevant text, schemas, examples and issue histories were read. Search snippets were discovery aids only. Large GitHub file wrappers were followed to raw files. Model catalogs were parsed in memory. Public, unauthenticated model inventories were read; no inference request, private account request, login, credential file, secret, database or personal record was accessed. No external code was executed. The captured manifest schema was checked in memory with Python jsonschema; no fixture or downloaded text was saved.

The mandatory citation universe is the report's **Captured citation map**, IDs 1–69. Its later **URLs in the public share data** is a capture payload inventory. It contains favicon URLs, highlight variants, navigation and uncited discovery material. Those 355 capture URLs are not 355 cited references and are not counted as such. Operational API URLs and the illustrative schema URI in the report body are distinguished from literature citations. Supplementary primary evidence below covers the named RFC, JSON Schema, llama.cpp and request-contract details.

A working URL and verified identity do not establish a claim. Each source record has an attribution verdict, while the separate claim ledger counts distinct report assertions once. "Partly" identifies bounded support plus an overstatement or missing qualification. "Not verifiable" means inaccessible evidence, an untested prediction or a policy proposal without validating evidence. It is not a synonym for false. Software documentation without a reliable publication date is explicitly undated living documentation, retrieved 2026-10-19. Public author handles are retained where full names were not established. No DOI is asserted for software pages. RFC 8785 has its real DOI.

## Auditable counts

| Denominator | Total | Identity with a working substantive evidence URL | Unresolved identity | Yes | Partly | No | Not verifiable |
|---|---:|---:|---:|---:|---:|---:|---:|
| Citation source identities, after merging 22/69 | 68 | 67 | 1 | 11 | 53 | 2 | 2 |
| Supplementary primary source records | 24 | 24 | 0 | 2 | 21 | 1 | 0 |
| All source records in this audit | 92 | 91 | 1 | 13 | 74 | 3 | 2 |
| Distinct report claim units, GEM-CL-CAP-01–81 | 81 | n/a | n/a | 21 | 27 | 23 | 10 |

Source-record verdicts count source attributions, not additional independent report claims. They must not be added to the 81-claim denominator. Multiple sources can support or fail to support the same claim. The 81 ledger rows are mutually exclusive counting units; repeated report statements and table repetitions are counted once.

**Citation URL checks:** 69/69 exact supplied URLs attempted. 68/69 returned readable substantive content or a readable wrapper with the underlying raw source recovered. One, citation 29, returned HTTP 402/Bot Check and remains unread. Citation 22 and its query-view variant 69 are two checked URLs for one document identity. The 69 coverage rows have verdicts yes 11, partly 54, no 2, not verifiable 2. These URL-row counts differ from identity counts only because 22/69 share one partly supported source.

**ID allocation:** 72 new identities use LIT-480–LIT-551, including unresolved LIT-504. Twenty records reuse existing exact-source identities. LIT-552–LIT-579 remain unused here. Identity reuse does not import the earlier claim verdict. Twenty-five advisory recommendations use GEM-REC-CAP-01–25.

## Citation coverage table

Every supplied citation ID appears below. "Read" means relevant substantive evidence, not merely HTTP 200. Canonical primary links identify evidence used to constrain the cited source's attribution. The cited secondary source retains its own LIT ID.

| Citation ID | Exact supplied URL | Source identity and canonical primary resolution | Open/check outcome | Attribution verdict |
|---|---|---|---|---|
| 1 | <https://zed.dev/acp> | LIT-480; [primary/project source](https://zed.dev/acp) | HTTP 200; relevant text/schema read | yes |
| 2 | <https://dumbarr.com/api/ai/> | LIT-481; [primary evidence](https://developers.openai.com/api/reference/resources/models/methods/list) LIT-090, LIT-096, LIT-493 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 3 | <https://freeinferencing.com/provider/gwdg_saia/> | LIT-482; [primary evidence](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html) LIT-100, LIT-507, LIT-508 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 4 | <https://agentic-ai.readthedocs.io/en/latest/Standards/agent-client-protocol/> | LIT-483; [primary evidence](https://agentclientprotocol.com/protocol/v1/initialization) LIT-109, LIT-120, LIT-547 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 5 | <https://www.raycast.com/carlesandres/models-dev> | LIT-484; [primary evidence](https://github.com/anomalyco/models.dev) LIT-101 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 6 | <https://platform.claude.com/docs/en/api/models/list> | LIT-094; [primary/project source](https://platform.claude.com/docs/en/api/models/list) | HTTP 200; relevant text/schema read | partly |
| 7 | <https://dev.to/flarecanary/claude-3-haiku-20240307-just-started-returning-errors-heres-what-happened-57he> | LIT-485; [primary evidence](https://platform.claude.com/docs/en/about-claude/model-deprecations) LIT-541, LIT-542 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 8 | <https://docs.runpod.io/serverless/vllm/environment-variables> | LIT-486; [primary evidence](https://docs.vllm.ai/en/latest/serving/online_serving/) LIT-539 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 9 | <https://netclaw.dev/troubleshooting/vllm/> | LIT-487; [primary evidence](https://docs.vllm.ai/en/latest/serving/online_serving/) LIT-539, LIT-540, LIT-549 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 10 | <https://wavespeed.ai/blog/ai-api-pricing/models-dev-api-guide/> | LIT-488; [primary evidence](https://github.com/anomalyco/models.dev) LIT-101 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 11 | <https://pkg.go.dev/github.com/voocel/litellm/catalog> | LIT-489; [primary evidence](https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json) LIT-103 | HTTP 200; relevant cited text read; primary evidence checked | yes |
| 12 | <https://developers.openai.com/api/reference/resources/models/methods/list> | LIT-090; [primary/project source](https://developers.openai.com/api/reference/resources/models/methods/list) | HTTP 200; relevant text/schema read | partly |
| 13 | <https://docs.ollama.com/api-reference/show-model-details> | LIT-098; [primary evidence](https://docs.ollama.com/context-length) LIT-099 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 14 | <https://ai.google.dev/api/models> | LIT-096; [primary evidence](https://ai.google.dev/gemini-api/docs/thinking) LIT-545, LIT-546 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 15 | <https://www.educative.io/answers/how-to-access-the-openai-api-service-through-endpoints> | LIT-490; [primary evidence](https://developers.openai.com/api/reference/resources/models/methods/list) LIT-090, LIT-493 | HTTP 200; relevant cited text read; primary evidence checked | yes |
| 16 | <https://spice.ai/docs/building-blocks/model-providers/openai> | LIT-491; [primary evidence](https://developers.openai.com/api/docs/guides/reasoning) LIT-092, LIT-493 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 17 | <https://community.openai.com/t/feature-request-machine-readable-model-capabilities-api/1398256/5> | LIT-492; [primary evidence](https://developers.openai.com/api/reference/resources/models/methods/list) LIT-090 | HTTP 200; relevant cited text read; primary evidence checked | not verifiable |
| 18 | <https://developers.openai.com/api/reference/overview> | LIT-493; [primary evidence](https://developers.openai.com/api/reference/resources/models/methods/list) LIT-090, LIT-092 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 19 | <https://community.openai.com/t/api-models-for-a-specific-feature/1128474> | LIT-494; [primary evidence](https://developers.openai.com/api/reference/resources/models/methods/list) LIT-090 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 20 | <https://github.com/open-webui/open-webui/issues/18929> | LIT-495; [primary evidence](https://platform.claude.com/docs/en/api/models/list) LIT-094 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 21 | <https://holmesgpt.dev/0.40.0/reference/environment-variables/> | LIT-496; [primary evidence](https://ai.google.dev/gemini-api/docs/function-calling) LIT-544 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 22 | <https://github.com/ollama/ollama/blob/main/docs/api.md> | LIT-497; [primary evidence](https://docs.ollama.com/api-reference/show-model-details) LIT-098, LIT-099 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 23 | <https://pi.dev/packages/pi-ollama-cloud> | LIT-498; [primary evidence](https://docs.ollama.com/api-reference/show-model-details) LIT-098, LIT-099 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 24 | <https://geshan.com.np/blog/2025/02/ollama-api/> | LIT-499; [primary evidence](https://docs.ollama.com/api-reference/show-model-details) LIT-098, LIT-497 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 25 | <https://stdapi.ai/api_ollama_models/> | LIT-500; [primary/project source](https://stdapi.ai/api_ollama_models/) | HTTP 200; relevant text/schema read | yes |
| 26 | <https://docs.verda.com/containers/tutorials/deploy-with-vllm-indepth/> | LIT-501; [primary evidence](https://docs.vllm.ai/en/latest/serving/online_serving/) LIT-539 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 27 | <https://next.redhat.com/2026/10/06/deploying-llm-inference-on-cpu-with-red-hat-ai-inference/> | LIT-502; [primary evidence](https://docs.vllm.ai/en/latest/serving/online_serving/) LIT-539 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 28 | <https://academiccloud.de/services/cocoai/> | LIT-503; [primary evidence](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html) LIT-100 | HTTP 200; relevant cited text read; primary evidence checked | yes |
| 29 | <https://forum.dokuwiki.org/d/25728-setting-up-aichat-with-academic-cloud-gwdg> | LIT-504; [primary evidence](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html) LIT-100 | HTTP 402; Bot Check only; body unread | not verifiable |
| 30 | <https://scads.github.io/secai_llm_training/00_setup/readme.html> | LIT-505; [primary evidence](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html) LIT-100 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 31 | <https://docs.hpc.gwdg.de/services/ai-services/arcana/api-usage/index.html> | LIT-506; [primary/project source](https://docs.hpc.gwdg.de/services/ai-services/arcana/api-usage/index.html) | HTTP 200; relevant text/schema read | yes |
| 32 | <https://docs.hpc.gwdg.de/services/ai-services/chat-ai/index.html> | LIT-507; [primary evidence](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html) LIT-100 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 33 | <https://docs.hpc.gwdg.de/start_here/using_ai_services/contracts_ai/index.html> | LIT-508; [primary evidence](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html) LIT-100 | HTTP 200; relevant cited text read; primary evidence checked | yes |
| 34 | <https://textplus.pages.gwdg.de/collections/mona-pipe/getting_started/component_overview/> | LIT-509; [primary evidence](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html) LIT-100 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 35 | <https://gki.studiumdigitale.uni-frankfurt.de/ai-toollab-2-0/ai-toollab-llm-api-access/?lang=en> | LIT-510; [primary evidence](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html) LIT-100 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 36 | <https://github.com/anthropics/claude-code/issues/6686> | LIT-511; [primary evidence](https://agentclientprotocol.com/protocol/v1/initialization) LIT-109, LIT-516 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 37 | <https://www.philschmid.de/acp-overview> | LIT-512; [primary evidence](https://github.com/agentclientprotocol/agent-client-protocol) LIT-516, LIT-547 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 38 | <https://www.kimi.ai/resources/zed-acp> | LIT-513; [primary evidence](https://github.com/agentclientprotocol/agent-client-protocol) LIT-516 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 39 | <https://docs.github.com/en/copilot/reference/copilot-cli-reference/acp-server> | LIT-514; [primary evidence](https://raw.githubusercontent.com/agentclientprotocol/agent-client-protocol/main/docs/rfds/streamable-http-websocket-transport.mdx) LIT-547 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 40 | <https://github.com/QwenLM/qwen-code/issues/4782> | LIT-515; [primary evidence](https://raw.githubusercontent.com/agentclientprotocol/agent-client-protocol/main/docs/rfds/streamable-http-websocket-transport.mdx) LIT-547 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 41 | <https://github.com/agentclientprotocol/agent-client-protocol> | LIT-516; [primary/project source](https://github.com/agentclientprotocol/agent-client-protocol) | HTTP 200; relevant text/schema read | partly |
| 42 | <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/protocol/v1/session-setup.mdx> | LIT-120; [primary/project source](https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/protocol/v1/session-setup.mdx) | HTTP 200; relevant text/schema read | partly |
| 43 | <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/CHANGELOG.md> | LIT-517; [primary evidence](https://agentclientprotocol.com/protocol/v1/initialization) LIT-109, LIT-522 | HTTP 200; relevant cited text read; primary evidence checked | yes |
| 44 | <https://pkg.go.dev/github.com/saaskit-dev/acp-runtime-go> | LIT-518; [primary evidence](https://agentclientprotocol.com/protocol/v1/initialization) LIT-109, LIT-110 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 45 | <https://github.com/agentclientprotocol/agent-client-protocol/issues/1694> | LIT-519; [primary evidence](https://github.com/agentclientprotocol/agent-client-protocol) LIT-516 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 46 | <https://www.calummurray.ca/blog/intro-to-acp> | LIT-520; [primary evidence](https://zed.dev/acp) LIT-480, LIT-109 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 47 | <https://github.com/agentclientprotocol/registry> | LIT-521; [primary/project source](https://github.com/agentclientprotocol/registry) | HTTP 200; relevant text/schema read | partly |
| 48 | <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/rfds/auth-methods.mdx> | LIT-522; [primary/project source](https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/rfds/auth-methods.mdx) | HTTP 200; relevant text/schema read | yes |
| 49 | <https://github.com/paperclipai/paperclip/issues/14182> | LIT-523; [primary evidence](https://code.claude.com/docs/en/authentication) LIT-548 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 50 | <https://agentclientprotocol.com/get-started/introduction> | LIT-524; [primary evidence](https://agentclientprotocol.com/protocol/v1/initialization) LIT-109, LIT-547 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 51 | <https://openrouter.ai/docs/guides/overview/models> | LIT-107; [primary/project source](https://openrouter.ai/docs/guides/overview/models) | HTTP 200; relevant text/schema read | partly |
| 52 | <https://docs.litellm.ai/docs/proxy/sync_models_github> | LIT-525; [primary evidence](https://raw.githubusercontent.com/BerriAI/litellm/main/litellm/litellm_core_utils/get_model_cost_map.py) LIT-104, LIT-105 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 53 | <https://github.com/anomalyco/models.dev> | LIT-101; [primary/project source](https://github.com/anomalyco/models.dev) | HTTP 200; relevant text/schema read | partly |
| 54 | <https://www.developersdigest.tech/blog/models-dev-model-routing-infrastructure> | LIT-526; [primary evidence](https://github.com/anomalyco/models.dev) LIT-101 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 55 | <https://www.dbreunig.com/2025/12/19/how-model-use-has-changed-in-2025.html> | LIT-527; [primary evidence](https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json) LIT-103 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 56 | <https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json> | LIT-103; [primary/project source](https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json) | HTTP 200 wrapper; raw JSON recovered and sample_spec read | partly |
| 57 | <https://github.com/h2oai/litellm-1/blob/litellm_internal_staging/model_prices_and_context_window.json> | LIT-528; [primary evidence](https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json) LIT-103 | HTTP 200 wrapper; raw fork recovered | partly |
| 58 | <https://docs.litellm.ai/blog/model-cost-map-incident> | LIT-105; [primary/project source](https://docs.litellm.ai/blog/model-cost-map-incident) | HTTP 200; relevant text/schema read | no |
| 59 | <https://github.com/BerriAI/litellm/issues/9814> | LIT-529; [primary evidence](https://docs.litellm.ai/blog/model-cost-map-incident) LIT-105 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 60 | <https://github.com/BerriAI/litellm/issues/10293> | LIT-530; [primary evidence](https://raw.githubusercontent.com/BerriAI/litellm/main/litellm/litellm_core_utils/get_model_cost_map.py) LIT-104, LIT-525 | HTTP 200; relevant cited text read; primary evidence checked | yes |
| 61 | <https://browsewiz.com/blog/expand-your-ai-assistant-with-custom-ai-chat-models-your-openai-api-compatible-services-guide> | LIT-531; [primary evidence](https://openrouter.ai/docs/guides/overview/models) LIT-107, LIT-108 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 62 | <https://openrouter.ai/for-ai> | LIT-532; [primary evidence](https://openrouter.ai/docs/guides/overview/models) LIT-107, LIT-534 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 63 | <https://www.dmwasielewski.me/braindump/11-AI-skills/meta-skills/openrouter/SKILL> | LIT-533; [primary evidence](https://openrouter.ai/docs/guides/overview/models) LIT-107, LIT-108 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 64 | <https://openrouter.ai/docs/guides/community/multimodal-decisions> | LIT-534; [primary evidence](https://openrouter.ai/docs/guides/overview/models) LIT-107 | HTTP 200; relevant cited text read; primary evidence checked | yes |
| 65 | <https://openrouter.ai/docs/cookbook/get-started/migrate-to-openrouter> | LIT-535; [primary evidence](https://github.com/anomalyco/models.dev) LIT-101, LIT-108 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 66 | <https://github.com/openclaw/openclaw/issues/38465> | LIT-536; [primary/project source](https://github.com/openclaw/openclaw/issues/38465) | HTTP 200; relevant text/schema read | partly |
| 67 | <https://de.wordpress.org/plugins/scorecontent-ai-writer/> | LIT-537; [primary evidence](https://developers.openai.com/api/docs/guides/reasoning) LIT-092, LIT-542, LIT-545, LIT-098 | HTTP 200; relevant cited text read; primary evidence checked | no |
| 68 | <https://www.tiny.cloud/docs/tinymce/latest/tinymceai-on-premises-providers/> | LIT-538; [primary evidence](https://platform.claude.com/docs/en/build-with-claude/thinking) LIT-542, LIT-062 | HTTP 200; relevant cited text read; primary evidence checked | partly |
| 69 | <https://github.com/ollama/ollama/blob/main/docs/api.md?plain=1> | LIT-497; [primary evidence](https://docs.ollama.com/api-reference/show-model-details) LIT-098, LIT-099 | HTTP 200 code view; same document as 22 | partly |

## Citation source register

All entries below were checked on **2026-10-19**. A source's citation IDs identify exactly which supplied URLs it resolves. Current moving branches are retrieval evidence, not pinned release proofs. Summaries distinguish what the page says from what the report extrapolates.

### LIT-480 — Zed — Agent Client Protocol

**Citation:** Zed Industries. *Zed — Agent Client Protocol*. Publisher/platform: zed.dev. Undated living product page; news links dated 2025. Retrieved/checked 2026-10-19. Citation IDs: 1.

**Identity: verified. Working URL(s):** [1](https://zed.dev/acp).

**Summary:** Zed presents ACP as an editor-to-agent integration standard. Its ecosystem list includes native integrations and adapters. This verifies the integration context. It does not establish base-model limits or the report's proposed resolver architecture.

**Attributed claims:** GEM-CL-CAP-01, GEM-CL-CAP-28, GEM-CL-CAP-71. **Support: yes.** See the ledger for the exact claim and qualification. **Evidence read:** Product overview, integration list and news.

### LIT-481 — AI Assistant API - Distributed Unlimited Media Bridge

**Citation:** DUMB Team. *AI Assistant API - Distributed Unlimited Media Bridge*. Publisher/platform: dumbarr.com. Undated living documentation. Retrieved/checked 2026-10-19. Citation IDs: 2.

**Identity: verified. Working URL(s):** [2](https://dumbarr.com/api/ai/).

**Summary:** This is documentation for a media application's own adapters. It lists native discovery paths, filters Gemini listings to generateContent, and uses Responses for its native OpenAI route. Its lifecycle enrichment is application-maintained data. These are useful implementation examples, not provider guarantees or portable reasoning settings.

**Attributed claims:** GEM-CL-CAP-01, GEM-CL-CAP-04, GEM-CL-CAP-66. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Settings, POST /ai/models and compatibility sections. Primary resolution: LIT-090, LIT-096, LIT-493.

### LIT-482 — GWDG KISSKI Chat AI and SAIA · Free Inferencing

**Citation:** Hackers In the Loop. *GWDG KISSKI Chat AI and SAIA · Free Inferencing*. Publisher/platform: freeinferencing.com. Living provider record; evidence snapshot labelled 2026-10-06. Retrieved/checked 2026-10-19. Citation IDs: 3.

**Identity: verified. Working URL(s):** [3](https://freeinferencing.com/provider/gwdg_saia/).

**Summary:** The directory links nine first-party pages and explicitly bounds its zero-cost classification. It warns that account access, ceilings, models and terms can change. The model list differs from the report in some entries. The primary GWDG documentation verifies the service, not every claim about gateway response fields or deployment longevity.

**Attributed claims:** GEM-CL-CAP-22, GEM-CL-CAP-23, GEM-CL-CAP-52, GEM-CL-CAP-80. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Provider record, source list and limits warnings. Primary resolution: LIT-100, LIT-507, LIT-508.

### LIT-483 — Agent Client Protocol (ACP) - Agentic AI Knowledge Base

**Citation:** Ankur Kumar. *Agent Client Protocol (ACP) - Agentic AI Knowledge Base*. Publisher/platform: agentic-ai.readthedocs.io. Undated living knowledge-base documentation. Retrieved/checked 2026-10-19. Citation IDs: 4.

**Identity: verified. Working URL(s):** [4](https://agentic-ai.readthedocs.io/en/latest/Standards/agent-client-protocol/).

**Summary:** This overview separates ACP editor communication from MCP tool discovery. It describes stdio, sessions, permission requests and content updates. It is a secondary overview, not a normative source for remote transport stability, model-context introspection or guaranteed structured-output callbacks.

**Attributed claims:** GEM-CL-CAP-28, GEM-CL-CAP-31, GEM-CL-CAP-71, GEM-CL-CAP-77. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Overview, architecture, lifecycle, content and MCP comparison. Primary resolution: LIT-109, LIT-120, LIT-547.

### LIT-484 — Raycast Store: Models.dev

**Citation:** Carles Andrés. *Raycast Store: Models.dev*. Publisher/platform: www.raycast.com. Raycast Store; initial release 2026-02-05; listed updates 2026-07-07. Retrieved/checked 2026-10-19. Citation IDs: 5.

**Identity: verified. Working URL(s):** [5](https://www.raycast.com/carlesandres/models-dev).

**Summary:** The extension documents a bundled snapshot, official client refresh and cached model browsing. Its version history reports memory-related fixes. This is a real example of snapshot and refresh use. It does not show that every workflow engine must ship a model table or that offline inference remains available.

**Attributed claims:** GEM-CL-CAP-39, GEM-CL-CAP-55. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Data Source and version history. Primary resolution: LIT-101.

### LIT-094 — List Models - Claude API Reference

**Citation:** Anthropic. *List Models - Claude API Reference*. Publisher/platform: platform.claude.com. Undated living Claude API Reference; REST /v1/models. Retrieved/checked 2026-10-19. Citation IDs: 6.

**Identity: verified. Working URL(s):** [6](https://platform.claude.com/docs/en/api/models/list).

**Summary:** The exact schema includes nullable capabilities and limits, model line, lifecycle and retirement metadata. Retired entries require an explicit lifecycle filter. A past retirement date alone is not proof of retirement. The schema distinguishes feature substructures rather than one universal supported flag for every concept.

**Attributed claims:** GEM-CL-CAP-07, GEM-CL-CAP-08. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Query lifecycle/limit, ModelInfo, capability example and retirement field descriptions.

### LIT-485 — claude-3-haiku-20240307 just started returning errors — here's what happened - DEV Community

**Citation:** flarecanary, public author handle. *claude-3-haiku-20240307 just started returning errors — here's what happened - DEV Community*. Publisher/platform: dev.to. Published 2026-04-22, from the article time element. Its prose calls the 2026-04-20 retirement yesterday, which does not match that publication date. Retrieved/checked 2026-10-19. Citation IDs: 7.

**Identity: verified. Working URL(s):** [7](https://dev.to/flarecanary/claude-3-haiku-20240307-just-started-returning-errors-heres-what-happened-57he).

**Summary:** The article describes Haiku 3 retirement and migration pitfalls. Its dates can be checked against Anthropic's retirement page. Its broad statement about Claude 4 sampling cannot establish one rule for every later model. June 2026 is already past on this audit's checked date.

**Attributed claims:** GEM-CL-CAP-08, GEM-CL-CAP-09. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Retirement and migration sections. Primary resolution: LIT-541, LIT-542.

### LIT-486 — vLLM environment variables - Runpod Documentation

**Citation:** Runpod. *vLLM environment variables - Runpod Documentation*. Publisher/platform: docs.runpod.io. Living Runpod Serverless documentation; page says last modified 2026-07-20. Retrieved/checked 2026-10-19. Citation IDs: 8.

**Identity: verified. Working URL(s):** [8](https://docs.runpod.io/serverless/vllm/environment-variables).

**Summary:** Runpod documents worker environment variables for model length, aliases and parsing. These names configure its container wrapper. Native vLLM documentation uses CLI arguments and has a changing backend/parser surface. Runpod configuration is evidence about that deployment, not the universal vLLM interface.

**Attributed claims:** GEM-CL-CAP-17, GEM-CL-CAP-18. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Model, guided decoding, OpenAI compatibility and parser variables. Primary resolution: LIT-539.

### LIT-487 — vLLM Quirks · netclaw

**Citation:** Petabridge, LLC; netclaw contributors. *vLLM Quirks | netclaw*. Publisher/platform: netclaw.dev. Undated living troubleshooting page; copyright 2026. Retrieved/checked 2026-10-19. Citation IDs: 9.

**Identity: verified. Working URL(s):** [9](https://netclaw.dev/troubleshooting/vllm/).

**Summary:** The page describes netclaw's own alias lookup, image omission, parser fallback and telemetry. Its linked upstream issue is real but was closed as fixed in May 2026. Later similar reports remain comments. The page supports investigating deployment-specific quirks, not automatically parsing every vLLM text stream into executable tool calls.

**Attributed claims:** GEM-CL-CAP-19, GEM-CL-CAP-20, GEM-CL-CAP-21, GEM-CL-CAP-56, GEM-CL-CAP-70. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** All troubleshooting sections; linked upstream issue. Primary resolution: LIT-539, LIT-540, LIT-549.

### LIT-488 — Models.dev API: Routing, Pricing, and Capability Checks · WaveSpeed Blog

**Citation:** Dora, byline as stated in article; WaveSpeed. *Models.dev API: Routing, Pricing, and Capability Checks | WaveSpeed Blog*. Publisher/platform: wavespeed.ai. WaveSpeed Blog, 2026-06-30. Retrieved/checked 2026-10-19. Citation IDs: 10.

**Identity: verified. Working URL(s):** [10](https://wavespeed.ai/blog/ai-api-pricing/models-dev-api-guide/).

**Summary:** The author proposes a shortlist-oriented local model catalog. She distinguishes canonical and provider IDs, labels internal field names as her own, and warns that metadata cannot prove account access. The article's cost example uses a zero fallback despite its prose warning. Its advice does not justify ID stripping or registry authority over a deployment.

**Attributed claims:** GEM-CL-CAP-39, GEM-CL-CAP-40, GEM-CL-CAP-41, GEM-CL-CAP-52, GEM-CL-CAP-56. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Endpoint table, local type, identity, cost and verification sections. Primary resolution: LIT-101.

### LIT-489 — catalog package - github.com/voocel/litellm/catalog - Go Packages

**Citation:** voocel/litellm contributors; individual full names not established. *catalog package - github.com/voocel/litellm/catalog - Go Packages*. Publisher/platform: pkg.go.dev. Go package documentation, displayed v1.9.6, published 2026-10-17; Apache-2.0. Retrieved/checked 2026-10-19. Citation IDs: 11.

**Identity: verified. Working URL(s):** [11](https://pkg.go.dev/github.com/voocel/litellm/catalog).

**Summary:** This Go package consumes LiteLLM data. It preserves exact vendor-prefixed names, separates absent prices from zero and supports tiered rates. Its atomic load retains the prior table on invalid models. It is not Berri AI's upstream schema authority or evidence of a uniquely largest registry.

**Attributed claims:** GEM-CL-CAP-42, GEM-CL-CAP-47, GEM-CL-CAP-52. **Support: yes.** See the ledger for the exact claim and qualification. **Evidence read:** Overview, Catalog.Get, LoadFromReader, pricing types and validation. Primary resolution: LIT-103.

### LIT-090 — List models · OpenAI API Reference

**Citation:** OpenAI. *List models | OpenAI API Reference*. Publisher/platform: developers.openai.com. Undated living API Reference; /v1/models. Retrieved/checked 2026-10-19. Citation IDs: 12.

**Identity: verified. Working URL(s):** [12](https://developers.openai.com/api/reference/resources/models/methods/list).

**Summary:** The exact list response defines id, created, object, owned_by and optional shutdown_date. The schema omits context, modalities, price, reasoning controls and endpoint compatibility. This verifies the inventory limitation. It does not prove an industry-wide ranking or the reliability of an undocumented dashboard endpoint.

**Attributed claims:** GEM-CL-CAP-02, GEM-CL-CAP-03, GEM-CL-CAP-06. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** List response Model fields and examples.

### LIT-098 — Show model details - Ollama

**Citation:** Ollama contributors. *Show model details - Ollama*. Publisher/platform: docs.ollama.com. Undated living API documentation; POST /api/show. Retrieved/checked 2026-10-19. Citation IDs: 13.

**Identity: verified. Working URL(s):** [13](https://docs.ollama.com/api-reference/show-model-details).

**Summary:** The show response documents capability names, thinking choices, template origin, model metadata and parameters. The example's num_ctx is a configuration value. Separate official context documentation describes runtime settings and inspection. A show example cannot certify the active allocation or every request's limit.

**Attributed claims:** GEM-CL-CAP-13, GEM-CL-CAP-14, GEM-CL-CAP-69. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Request/response fields, example and template_source. Primary resolution: LIT-099.

### LIT-096 — Models  ·  Gemini API  ·  Google AI for Developers

**Citation:** Google. *Models  |  Gemini API  |  Google AI for Developers*. Publisher/platform: ai.google.dev. Gemini API reference, v1beta; prior audit recorded last-updated 2026-09-23; no newer publication date established here. Retrieved/checked 2026-10-19. Citation IDs: 14.

**Identity: verified. Working URL(s):** [14](https://ai.google.dev/api/models).

**Summary:** The Model resource supplies identity, input/output limits, generation methods, thinking and sampling fields. Listing is paginated. It defines what absent topK means. It does not include the full feature matrix attributed elsewhere, nor define structured output or thinking request parameters merely by listing their model-level support.

**Attributed claims:** GEM-CL-CAP-10, GEM-CL-CAP-53, GEM-CL-CAP-68. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** models.list pagination and Model field definitions. Primary resolution: LIT-545, LIT-546.

### LIT-490 — How to access the OpenAI API service through endpoints

**Citation:** Educative; individual author not established. *How to access the OpenAI API service through endpoints*. Publisher/platform: www.educative.io. Undated tutorial. Retrieved/checked 2026-10-19. Citation IDs: 15.

**Identity: verified. Working URL(s):** [15](https://www.educative.io/answers/how-to-access-the-openai-api-service-through-endpoints).

**Summary:** The tutorial explains model listing and retrieval paths and basic identity metadata. It also surveys other API endpoints. Official OpenAI reference confirms the discovery paths. This tutorial is not sufficient evidence for current modality, reasoning or endpoint-compatibility guarantees.

**Attributed claims:** GEM-CL-CAP-02, GEM-CL-CAP-04. **Support: yes.** See the ledger for the exact claim and qualification. **Evidence read:** Models and endpoint examples. Primary resolution: LIT-090, LIT-493.

### LIT-491 — OpenAI Language Models - Spice.ai Cloud Docs · Spice AI

**Citation:** Spice AI. *OpenAI Language Models - Spice.ai Cloud Docs | Spice AI*. Publisher/platform: spice.ai. Undated living integration documentation. Retrieved/checked 2026-10-19. Citation IDs: 16.

**Identity: verified. Working URL(s):** [16](https://spice.ai/docs/building-blocks/model-providers/openai).

**Summary:** Spice documents its own configuration prefix, model aliases and switch for Responses tools. It demonstrates integration choices and reasoning configuration. Its openai_reasoning_effort setting is an application parameter. It is not the same as the native wire shape on every OpenAI endpoint.

**Attributed claims:** GEM-CL-CAP-04, GEM-CL-CAP-05, GEM-CL-CAP-66. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** from, params and Responses configuration. Primary resolution: LIT-092, LIT-493.

### LIT-492 — Feature Request: Machine-Readable Model Capabilities API - #5 by _j - Feedback - OpenAI Developer Community

**Citation:** _j, public author handle. *Feature Request: Machine-Readable Model Capabilities API - #5 by _j - Feedback - OpenAI Developer Community*. Publisher/platform: community.openai.com. OpenAI Developer Community, post 5, 2026-09-16. Retrieved/checked 2026-10-19. Citation IDs: 17.

**Identity: verified. Working URL(s):** [17](https://community.openai.com/t/feature-request-machine-readable-model-capabilities-api/1398256/5).

**Summary:** The post claims an undocumented dashboard models endpoint and provides a viewer. The post itself was read. No authenticated call was made. This verifies that the claim was published, not the endpoint's public contract, schema stability, authorization or continued suitability for DMW.

**Attributed claims:** GEM-CL-CAP-06. **Support: not verifiable.** See the ledger for the exact claim and qualification. **Evidence read:** Exact post 5 and example code. Primary resolution: LIT-090.

### LIT-493 — API Overview · OpenAI API Reference

**Citation:** OpenAI. *API Overview | OpenAI API Reference*. Publisher/platform: developers.openai.com. Undated living API Reference, API Overview. Retrieved/checked 2026-10-19. Citation IDs: 18.

**Identity: verified. Working URL(s):** [18](https://developers.openai.com/api/reference/overview).

**Summary:** The overview distinguishes Responses, Realtime and administration. It documents organization/project scoping and request IDs. This supports operation-scoped discovery and logs. It does not provide a complete capability catalog inside model-list responses or prove the report's exact inventory of endpoints is exhaustive.

**Attributed claims:** GEM-CL-CAP-04, GEM-CL-CAP-05. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Start here, authentication, scoping and request logging. Primary resolution: LIT-090, LIT-092.

### LIT-494 — Api models for a specific feature - API - OpenAI Developer Community

**Citation:** iisp; mitchell_d00; _j, public contributor handles. *Api models for a specific feature - API - OpenAI Developer Community*. Publisher/platform: community.openai.com. OpenAI Developer Community, thread begun 2025-02-24. Retrieved/checked 2026-10-19. Citation IDs: 19.

**Identity: verified. Working URL(s):** [19](https://community.openai.com/t/api-models-for-a-specific-feature/1128474).

**Summary:** The discussion asks how to filter model lists for chat completions. It evidences a user-facing metadata gap and historical workarounds. It is not an official current contract. The exact inventory schema provides stronger support for the continuing lack of an endpoint-compatibility field.

**Attributed claims:** GEM-CL-CAP-02, GEM-CL-CAP-04. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Question and replies about list filtering. Primary resolution: LIT-090.

### LIT-495 — issue: Auto-fetch models fails for Anthropic connection due to non-standard API response · Issue #18929 · open-webui/open-webui · GitHub

**Citation:** esauvisky, public issue author; Open WebUI contributors. *issue: Auto-fetch models fails for Anthropic connection due to non-standard API response · Issue #18929 · open-webui/open-webui · GitHub*. Publisher/platform: github.com. Open WebUI issue 18929, opened 2025-11-04; v0.6.34; closed as not planned. Retrieved/checked 2026-10-19. Citation IDs: 20.

**Identity: verified. Working URL(s):** [20](https://github.com/open-webui/open-webui/issues/18929).

**Summary:** The reporter describes Anthropic model auto-fetch failure in one Open WebUI setup. Anthropic's type field differs from OpenAI's object field. The issue supports testing response shapes. It does not prove all rigid parsers fail for that reason, or that native Anthropic model discovery is broken.

**Attributed claims:** GEM-CL-CAP-07. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Environment, reproduction and actual/expected results. Primary resolution: LIT-094.

### LIT-496 — Environment Variables - HolmesGPT Documentation

**Citation:** HolmesGPT contributors / Robusta. *Environment Variables - HolmesGPT Documentation*. Publisher/platform: holmesgpt.dev. HolmesGPT documentation path 0.40.0; undated living page. Retrieved/checked 2026-10-19. Citation IDs: 21.

**Identity: verified. Working URL(s):** [21](https://holmesgpt.dev/0.40.0/reference/environment-variables/).

**Summary:** The page documents its empty-parameter workaround and regional LiteLLM mirrors. It says mirrors cache a last-known-good copy on upstream failure. This verifies the maintainer's documented behavior. It does not establish universal Gemini rejection across versions, and no mirror outage or regional failover was tested.

**Attributed claims:** GEM-CL-CAP-11, GEM-CL-CAP-44. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** TOOL_SCHEMA_NO_PARAM_OBJECT_IF_NO_PARAMS and model-cost-map mirror sections. Primary resolution: LIT-544.

### LIT-497 — ollama/docs/api.md at main · ollama/ollama · GitHub

**Citation:** Ollama contributors. *ollama/docs/api.md at main · ollama/ollama · GitHub*. Publisher/platform: github.com. GitHub main/docs/api.md; undated moving document; query variants are one identity. Retrieved/checked 2026-10-19. Citation IDs: 22, 69.

**Identity: verified. Working URL(s):** [22](https://github.com/ollama/ollama/blob/main/docs/api.md); [69](https://github.com/ollama/ollama/blob/main/docs/api.md?plain=1). Additional opened primary representation(s): [evidence 1](https://raw.githubusercontent.com/ollama/ollama/main/docs/api.md); [evidence 2](https://ollama.com/v1/models).

**Summary:** The API document distinguishes tags, show, generation, chat and runtime inspection. It documents JSON schema format, JSON prompt guidance, model tags and thinking controls that can include levels. Its local tags response is not automatically the response shape of the cloud OpenAI-compatible inventory.

**Attributed claims:** GEM-CL-CAP-12, GEM-CL-CAP-13, GEM-CL-CAP-69, GEM-CL-CAP-75. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** API conventions, generation/JSON mode, chat and model information sections. Primary resolution: LIT-098, LIT-099.

### LIT-498 — pi-ollama-cloud · Packages · Pi

**Citation:** fgrehm, public maintainer handle. *pi-ollama-cloud · Packages · Pi*. Publisher/platform: pi.dev. Pi package pi-ollama-cloud v0.13.0, published 2026-10-07. Retrieved/checked 2026-10-19. Citation IDs: 23.

**Identity: verified. Working URL(s):** [23](https://pi.dev/packages/pi-ollama-cloud).

**Summary:** The package describes live cloud discovery plus baked-in fallback tables. It explicitly defaults missing context to 128000 and unprobed output to 32768. Unmatched prices default to zero. Those are plugin choices that conflict with evidence-only DMW discovery. Its environment override also outranks config files.

**Attributed claims:** GEM-CL-CAP-15, GEM-CL-CAP-55, GEM-CL-CAP-60, GEM-CL-CAP-61, GEM-CL-CAP-69, GEM-CL-CAP-80. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Features, model registration field table and configuration precedence. Primary resolution: LIT-098, LIT-099.

### LIT-499 — How to use Ollama APIs like generate, chat and more [with examples]

**Citation:** Geshan Manandhar. *How to use Ollama APIs like generate, chat and more [with examples]*. Publisher/platform: geshan.com.np. Published 2025-02-09, from the page time elements. Retrieved/checked 2026-10-19. Citation IDs: 24.

**Identity: verified. Working URL(s):** [24](https://geshan.com.np/blog/2025/02/ollama-api/).

**Summary:** The tutorial demonstrates local generate, chat, tags and show requests. It is a useful introductory example. It does not verify cloud inventory equivalence, current thinking-control variants, or a production capability-resolution policy.

**Attributed claims:** GEM-CL-CAP-12, GEM-CL-CAP-13. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Ollama API endpoint examples. Primary resolution: LIT-098, LIT-497.

### LIT-500 — Ollama Models API - Discover Amazon Bedrock Models via the Ollama Interface - stdapi.ai

**Citation:** JGoutin-dev, public maintainer handle; stdapi.ai contributors. *Ollama Models API - Discover Amazon Bedrock Models via the Ollama Interface - stdapi.ai*. Publisher/platform: stdapi.ai. Undated living documentation. Retrieved/checked 2026-10-19. Citation IDs: 25.

**Identity: verified. Working URL(s):** [25](https://stdapi.ai/api_ollama_models/).

**Summary:** This Bedrock-backed compatibility service documents a configurable /ollama prefix and always-empty model_info. Its tags list is dialect-filtered, not every backend model. It demonstrates why an Ollama-compatible name alone cannot establish local files, capacity or complete inventory semantics.

**Attributed claims:** GEM-CL-CAP-16, GEM-CL-CAP-22. **Support: yes.** See the ledger for the exact claim and qualification. **Evidence read:** Differences, base route, tags/show and limits sections.

### LIT-501 — In-Depth: Deploy with vLLM - Documentation

**Citation:** Verda. *In-Depth: Deploy with vLLM - Documentation*. Publisher/platform: docs.verda.com. Undated living deployment tutorial; current example names tested vLLM v0.29.0. Retrieved/checked 2026-10-19. Citation IDs: 26.

**Identity: verified. Working URL(s):** [26](https://docs.verda.com/containers/tutorials/deploy-with-vllm-indepth/).

**Summary:** The tutorial shows a particular containerized vLLM deployment and how to verify it. It calls vLLM a leading library, not a measured universal production standard. Its configuration and image selection are deployment evidence, not default settings for every inference host.

**Attributed claims:** GEM-CL-CAP-17, GEM-CL-CAP-18. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Deployment, image version and endpoint verification. Primary resolution: LIT-539.

### LIT-502 — Deploying LLM inference on CPUs with Red Hat AI Inference - Red Hat Emerging Technologies

**Citation:** Maryam Tahhan; John Harrigan; Anton Ivanov; Evgenii Dushkin; Ryan Malone. *Deploying LLM inference on CPUs with Red Hat AI Inference - Red Hat Emerging Technologies*. Publisher/platform: next.redhat.com. Red Hat Emerging Technologies, 2026-10-06; modified 2026-10-09. Retrieved/checked 2026-10-19. Citation IDs: 27.

**Identity: verified. Working URL(s):** [27](https://next.redhat.com/2026/10/06/deploying-llm-inference-on-cpu-with-red-hat-ai-inference/).

**Summary:** The guide describes CPU deployment and benchmarking for Red Hat AI Inference 3.5. Its model-list example includes max_model_len. CPU deployment itself refutes wording that makes this field exclusively a GPU KV-cache allocation. The field is a configured sequence limit, not a measurement of available memory.

**Attributed claims:** GEM-CL-CAP-17, GEM-CL-CAP-18. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Container deployment, API verification and model-list example. Primary resolution: LIT-539.

### LIT-503 — CoCo AI · Academic Cloud

**Citation:** Academic Cloud / GWDG. *CoCo AI | Academic Cloud*. Publisher/platform: academiccloud.de. Undated living CoCo AI service page. Retrieved/checked 2026-10-19. Citation IDs: 28.

**Identity: verified. Working URL(s):** [28](https://academiccloud.de/services/cocoai/).

**Summary:** CoCo AI documents use of SAIA keys and OpenAI-compatible Chat AI in editors. It explains MCP tool integration in Zed and describes Continue and Cline. It supports service identity and client-managed tool loops, not gateway-wide capability fields or every external provider route.

**Attributed claims:** GEM-CL-CAP-22, GEM-CL-CAP-71. **Support: yes.** See the ledger for the exact claim and qualification. **Evidence read:** Service overview, Zed/MCP and IDE integrations. Primary resolution: LIT-100.

### LIT-504 — Setting up AiChat with Academic Cloud (GWDG), supplied title only

**Citation:** Unresolved; author not established. *Setting up AiChat with Academic Cloud (GWDG)*, title from the supplied citation map, not independently verified. Publisher/platform: forum.dokuwiki.org. Unresolved forum post; no publication date verified. Retrieved/checked 2026-10-19. Citation IDs: 29.

**Identity: unresolved. Working substantive URL: none verified. Attempted URL:** [29](https://forum.dokuwiki.org/d/25728-setting-up-aichat-with-academic-cloud-gwdg).

**Summary:** The supplied forum URL returned HTTP 402 and a Bot Check page through direct retrieval. Web retrieval also returned 402. The substantive post was not read. Its title is retained from the supplied map only. GWDG's own documentation independently confirms the service integration; that does not verify this post.

**Attributed claims:** GEM-CL-CAP-22. **Support: not verifiable.** See the ledger for the exact claim and qualification. **Evidence read:** No substantive evidence accessible. Primary resolution: LIT-100.

### LIT-505 — Setting up your computer — SECAI LLM Training

**Citation:** ScaDS.AI / SECAI training contributors. *Setting up your computer — SECAI LLM Training*. Publisher/platform: scads.github.io. Undated living training documentation; says notebooks tested with Ollama 0.5.7. Retrieved/checked 2026-10-19. Citation IDs: 30.

**Identity: verified. Working URL(s):** [30](https://scads.github.io/secai_llm_training/00_setup/readme.html).

**Summary:** The setup guide names ScaDS.AI, KISSKI and Blablador keys. It says some notebooks work with the latter services. This establishes an academic teaching context and available alternatives. The setup page alone does not establish a common rich models schema or identical protocol behavior.

**Attributed claims:** GEM-CL-CAP-22. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** API keys and local Ollama setup. Primary resolution: LIT-100.

### LIT-506 — API Usage :: Documentation for HPC

**Citation:** GWDG. *API Usage :: Documentation for HPC*. Publisher/platform: docs.hpc.gwdg.de. Arcana API Usage; page modification metadata 2026-10-15; beta service. Retrieved/checked 2026-10-19. Citation IDs: 31.

**Identity: verified. Working URL(s):** [31](https://docs.hpc.gwdg.de/services/ai-services/arcana/api-usage/index.html).

**Summary:** The documentation gives the Arcana management API prefix and links its OpenAPI route. It distinguishes API-key-compatible paths from web interface paths. This supports the report's separate RAG endpoint claim. No account, Arcana, personal content or authenticated route was inspected.

**Attributed claims:** GEM-CL-CAP-27. **Support: yes.** See the ledger for the exact claim and qualification. **Evidence read:** Base Route, minimal example and Full List of Routes.

### LIT-507 — Chat AI :: Documentation for HPC

**Citation:** GWDG. *Chat AI :: Documentation for HPC*. Publisher/platform: docs.hpc.gwdg.de. Undated living Chat AI documentation. Retrieved/checked 2026-10-19. Citation IDs: 32.

**Identity: verified. Working URL(s):** [32](https://docs.hpc.gwdg.de/services/ai-services/chat-ai/index.html).

**Summary:** The page distinguishes hosted open-weight and external commercial models. It says Chat AI Toolbox tools work with GWDG/KISSKI models and not external OpenAI models. This is a web-product constraint. It does not mean external models lack native function calling or that all gateway API tools can be disabled by hosted_by.

**Attributed claims:** GEM-CL-CAP-23, GEM-CL-CAP-25, GEM-CL-CAP-26. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Current Models, service routing and Toolbox sections. Primary resolution: LIT-100.

### LIT-508 — Institutional Access to AI Services :: Documentation for HPC

**Citation:** GWDG. *Institutional Access to AI Services :: Documentation for HPC*. Publisher/platform: docs.hpc.gwdg.de. Institutional Access to AI Services; modified 2026-10-15. Retrieved/checked 2026-10-19. Citation IDs: 33.

**Identity: verified. Working URL(s):** [33](https://docs.hpc.gwdg.de/start_here/using_ai_services/contracts_ai/index.html).

**Summary:** The institutional guide distinguishes hosted and external service contracts, deployments and model restrictions. Some external API access needs an additional key. This is concrete evidence for account- and route-scoped availability, not an account-independent list of usable models.

**Attributed claims:** GEM-CL-CAP-22, GEM-CL-CAP-23. **Support: yes.** See the ledger for the exact claim and qualification. **Evidence read:** Contract Selection, deployment and Limiting Access. Primary resolution: LIT-100.

### LIT-509 — Components and implementations - MONAPipe

**Citation:** MONAPipe / Text+ project contributors; individual page authors not established. *Components and implementations - MONAPipe*. Publisher/platform: textplus.pages.gwdg.de. Undated living component documentation. Retrieved/checked 2026-10-19. Citation IDs: 34.

**Identity: verified. Working URL(s):** [34](https://textplus.pages.gwdg.de/collections/mona-pipe/getting_started/component_overview/).

**Summary:** The LLM NER component uses a configurable OpenAI-compliant base URL and points to GWDG. It names openai-gpt-oss-120b as its default. It demonstrates one application configuration. It cannot verify the entire current GWDG catalog or model features on other routes.

**Attributed claims:** GEM-CL-CAP-23. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** LLM NER component implementation paragraph. Primary resolution: LIT-100.

### LIT-510 — AI-ToolLab: LLM API Access – AG: Generative KI

**Citation:** studiumdigitale, Goethe University Frankfurt. *AI-ToolLab: LLM API Access – AG: Generative KI*. Publisher/platform: gki.studiumdigitale.uni-frankfurt.de. Undated living AI-ToolLab guide; availability notice dated 2026-03-02. Retrieved/checked 2026-10-19. Citation IDs: 35.

**Identity: verified. Working URL(s):** [35](https://gki.studiumdigitale.uni-frankfurt.de/ai-toollab-2-0/ai-toollab-llm-api-access/?lang=en).

**Summary:** The guide documents a university LiteLLM gateway, account conditions and free introductory access. The rich model_name, description, hosted_by and price example comes from /model/info. It is not the /v1/models schema of all academic gateways. Its budget and commercial-route caveats limit a blanket zero-price inference.

**Attributed claims:** GEM-CL-CAP-24, GEM-CL-CAP-26, GEM-CL-CAP-80. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Endpoints, model listing, /model/info example, hosting and budget notes. Primary resolution: LIT-100.

### LIT-511 — Feature Request: Add support for Agent Client Protocol (ACP) · Issue #6686 · anthropics/claude-code · GitHub

**Citation:** coygeek, public issue author; Claude Code contributors. *Feature Request: Add support for Agent Client Protocol (ACP) · Issue #6686 · anthropics/claude-code · GitHub*. Publisher/platform: github.com. Claude Code issue 6686, opened 2025-08-27; closed as not planned. Retrieved/checked 2026-10-19. Citation IDs: 36.

**Identity: verified. Working URL(s):** [36](https://github.com/anthropics/claude-code/issues/6686).

**Summary:** This is a feature request for native ACP, with discussion of adapters. Its proposed claude acp serve command is a request, not a shipped contract. Comments can document user failures but cannot establish universal context introspection or native protocol support.

**Attributed claims:** GEM-CL-CAP-28, GEM-CL-CAP-38. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Issue body and adapter discussion. Primary resolution: LIT-109, LIT-516.

### LIT-512 — The Agent Client Protocol Overview

**Citation:** Philipp Schmid. *The Agent Client Protocol Overview*. Publisher/platform: www.philschmid.de. The Agent Client Protocol Overview, 2026-02-01. Retrieved/checked 2026-10-19. Citation IDs: 37.

**Identity: verified. Working URL(s):** [37](https://www.philschmid.de/acp-overview).

**Summary:** The overview describes ACP roles, JSON-RPC methods and tool progress. Some event labels in its short table differ from the current schema. It is useful orientation, not authority for remote transport readiness or an exhaustive current update union.

**Attributed claims:** GEM-CL-CAP-31, GEM-CL-CAP-33, GEM-CL-CAP-71. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Protocol/events tables and role description. Primary resolution: LIT-516, LIT-547.

### LIT-513 — Zed ACP Guide: Connect Any AI Agent to Your Editor

**Citation:** Kimi; individual author not established. *Zed ACP Guide: Connect Any AI Agent to Your Editor*. Publisher/platform: www.kimi.ai. Zed ACP guide, updated 2026-10-08. Retrieved/checked 2026-10-19. Citation IDs: 38.

**Identity: verified. Working URL(s):** [38](https://www.kimi.ai/resources/zed-acp).

**Summary:** The vendor guide explains editor-agent integration and Kimi Code use. It supports the broad ecosystem context. It does not prove every named agent has the same controls or that a model ID is required to observe context size.

**Attributed claims:** GEM-CL-CAP-28, GEM-CL-CAP-38. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** ACP architecture, ecosystem and troubleshooting. Primary resolution: LIT-516.

### LIT-514 — Copilot CLI ACP server - GitHub Docs

**Citation:** GitHub. *Copilot CLI ACP server - GitHub Docs*. Publisher/platform: docs.github.com. Undated living Copilot CLI reference; ACP marked public preview. Retrieved/checked 2026-10-19. Citation IDs: 39.

**Identity: verified. Working URL(s):** [39](https://docs.github.com/en/copilot/reference/copilot-cli-reference/acp-server).

**Summary:** The reference documents stdio and TCP, both using NDJSON. Launch-time tool filters and effort settings apply to sessions; session/new does not carry them. This is a concrete counterexample to treating ACP remote communication as universally HTTP or all session controls as per-request config.

**Attributed claims:** GEM-CL-CAP-31, GEM-CL-CAP-32. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Starting server, options applied to every session and transport comparison. Primary resolution: LIT-547.

### LIT-515 — tracking(serve): ACP Streamable HTTP transport — implementation status, RFD alignment & upgrade plan · Issue #4782 · QwenLM/qwen-code · GitHub

**Citation:** chiga0, public issue author; Qwen Code contributors. *tracking(serve): ACP Streamable HTTP transport — implementation status, RFD alignment & upgrade plan · Issue #4782 · QwenLM/qwen-code · GitHub*. Publisher/platform: github.com. Qwen Code tracking issue 4782, opened 2026-06-04; open when checked. Retrieved/checked 2026-10-19. Citation IDs: 40.

**Identity: verified. Working URL(s):** [40](https://github.com/QwenLM/qwen-code/issues/4782).

**Summary:** The issue describes Qwen's /acp remote implementation and its transport alignment plan. It explicitly says it did not wait for a stable transport RFD. It verifies that implementation's claims, not completed standardization across ACP agents or clients.

**Attributed claims:** GEM-CL-CAP-31. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** TL;DR, implementation status and RFD caveat. Primary resolution: LIT-547.

### LIT-516 — GitHub - agentclientprotocol/agent-client-protocol: A protocol for connecting any editor to any agent · GitHub

**Citation:** Agent Client Protocol contributors. *GitHub - agentclientprotocol/agent-client-protocol: A protocol for connecting any editor to any agent · GitHub*. Publisher/platform: github.com. GitHub main README and schema/v1/schema.json; undated moving artifacts; stable wire protocol 1. Retrieved/checked 2026-10-19. Citation IDs: 41.

**Identity: verified. Working URL(s):** [41](https://github.com/agentclientprotocol/agent-client-protocol). Additional opened primary representation(s): [evidence 1](https://raw.githubusercontent.com/agentclientprotocol/agent-client-protocol/main/schema/v1/schema.json).

**Summary:** The repository separates artifact releases from negotiated wire versions. Its current v1 schema defines capability defaults, optional session lifecycle objects and usage_update with used and size. Reading this schema directly corrects blanket unknown semantics, category assumptions and the claim that context size requires a model ID.

**Attributed claims:** GEM-CL-CAP-28, GEM-CL-CAP-30, GEM-CL-CAP-33, GEM-CL-CAP-38, GEM-CL-CAP-53. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** README versioning and schema definitions AgentCapabilities, SessionCapabilities, McpCapabilities, SessionUpdate, UsageUpdate and NewSessionRequest.

### LIT-120 — agent-client-protocol/docs/protocol/v1/session-setup.mdx at main · agentclientprotocol/agent-client-protocol · GitHub

**Citation:** Agent Client Protocol contributors; session-resume RFD authors @josevalim and @benbrandt retained from original record. *agent-client-protocol/docs/protocol/v1/session-setup.mdx at main · agentclientprotocol/agent-client-protocol · GitHub*. Publisher/platform: github.com. Session Setup v1, living specification; resume RFD completed 2026-04-22. Retrieved/checked 2026-10-19. Citation IDs: 42.

**Identity: verified. Working URL(s):** [42](https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/protocol/v1/session-setup.mdx).

**Summary:** The exact GitHub page is a representation of the already verified Session Setup document. It defines new, load, resume, close and additional roots. Lifecycle support is gated by advertised capabilities. It documents MCP setup but not the report's ephemeral structured-output enforcement system.

**Attributed claims:** GEM-CL-CAP-29, GEM-CL-CAP-30, GEM-CL-CAP-77. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Exact session-setup.mdx: lifecycle checks, close, roots and MCP sections.

### LIT-517 — agent-client-protocol/CHANGELOG.md at main · agentclientprotocol/agent-client-protocol · GitHub

**Citation:** Agent Client Protocol contributors. *agent-client-protocol/CHANGELOG.md at main · agentclientprotocol/agent-client-protocol · GitHub*. Publisher/platform: github.com. CHANGELOG on main; inspected releases through 1.12.0 dated 2026-10-16. Retrieved/checked 2026-10-19. Citation IDs: 43.

**Identity: verified. Working URL(s):** [43](https://github.com/agentclientprotocol/agent-client-protocol/blob/main/CHANGELOG.md).

**Summary:** The changelog labels stable, unstable and v2 work separately. Version 1.7.0 on 2026-08-20 stabilized terminal authentication. Recent changes include compaction and schema compatibility work. A package release number must not substitute for protocol negotiation or feature advertisement.

**Attributed claims:** GEM-CL-CAP-28, GEM-CL-CAP-32, GEM-CL-CAP-36. **Support: yes.** See the ledger for the exact claim and qualification. **Evidence read:** 1.12.0, 1.11.0, 1.7.0 and labelled change categories. Primary resolution: LIT-109, LIT-522.

### LIT-518 — acpruntime package - github.com/saaskit-dev/acp-runtime-go - Go Packages

**Citation:** saaskit-dev/acp-runtime-go contributors. *acpruntime package - github.com/saaskit-dev/acp-runtime-go - Go Packages*. Publisher/platform: pkg.go.dev. Displayed Go pseudo-version ends in 96f0e64; published 2026-10-04; MIT license. README alignment reference schema-v1.17.0, verified there on 2026-07-05. Retrieved/checked 2026-10-19. Citation IDs: 44.

**Identity: verified. Working URL(s):** [44](https://pkg.go.dev/github.com/saaskit-dev/acp-runtime-go).

**Summary:** The runtime documents an OpenAI-compatible façade, model discovery via temporary sessions and explicit fallback models. Its model ID prefixes are application-specific. Its default probing behavior and home-directory workspace are not ACP requirements and conflict with DMW's passive health-check rules.

**Attributed claims:** GEM-CL-CAP-32, GEM-CL-CAP-55, GEM-CL-CAP-58. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** README protocol alignment, OpenAI gateway and discovery options. Primary resolution: LIT-109, LIT-110.

### LIT-519 — Docs: prompt-turn page lists 5 SessionUpdate variants, schema v1 defines 11 · Issue #1694 · agentclientprotocol/agent-client-protocol · GitHub

**Citation:** azuriru3, public issue author; benbrandt and ACP contributors. *Docs: prompt-turn page lists 5 SessionUpdate variants, schema v1 defines 11 · Issue #1694 · agentclientprotocol/agent-client-protocol · GitHub*. Publisher/platform: github.com. ACP issue 1694, opened 2026-07-16; closed completed 2026-09-23. Retrieved/checked 2026-10-19. Citation IDs: 45.

**Identity: verified. Working URL(s):** [45](https://github.com/agentclientprotocol/agent-client-protocol/issues/1694).

**Summary:** The issue documents prose that listed only five updates while the schema then defined eleven. A maintainer closed it after documentation work. The current schema has further updates. This supports schema-based compatibility checks, not freezing the report's list or preserving a historical documentation defect as current.

**Attributed claims:** GEM-CL-CAP-33. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Issue body, schema list and closure comment. Primary resolution: LIT-516.

### LIT-520 — Calum Murray

**Citation:** Calum Murray. *Calum Murray*. Publisher/platform: www.calummurray.ca. A Developer's Intro to the Agent Client Protocol (ACP), personal technical blog, 2026-02-05. Retrieved/checked 2026-10-19. Citation IDs: 46.

**Identity: verified. Working URL(s):** [46](https://www.calummurray.ca/blog/intro-to-acp).

**Summary:** The article explains the many-client/many-agent integration problem and ACP's layer relative to MCP and A2A. It is an introduction. It does not define the report's output callback protocol or prove an injected submit tool will be invoked. Its September launch description differs from Zed's August news.

**Attributed claims:** GEM-CL-CAP-28, GEM-CL-CAP-71, GEM-CL-CAP-77. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Introduction and ACP architecture. Primary resolution: LIT-480, LIT-109.

### LIT-521 — GitHub - agentclientprotocol/registry: Registry of agents implementing the Agent Client Protocol (ACP) · GitHub

**Citation:** Agent Client Protocol registry contributors. *GitHub - agentclientprotocol/registry: Registry of agents implementing the Agent Client Protocol (ACP) · GitHub*. Publisher/platform: github.com. GitHub main README, FORMAT.md and AUTHENTICATION.md; undated living registry; Apache-2.0. Retrieved/checked 2026-10-19. Citation IDs: 47.

**Identity: verified. Working URL(s):** [47](https://github.com/agentclientprotocol/registry). Additional opened primary representation(s): [evidence 1](https://raw.githubusercontent.com/agentclientprotocol/registry/main/FORMAT.md); [evidence 2](https://raw.githubusercontent.com/agentclientprotocol/registry/main/AUTHENTICATION.md).

**Summary:** The registry defines distributions, platform commands, package versions and agent-specific licenses. It verifies authentication declarations through CI and runs hourly version-update automation. Preview distributions are not verified. It is not an inference-model capability or price catalog, nor permission to install or log in agents automatically.

**Attributed claims:** GEM-CL-CAP-34, GEM-CL-CAP-35. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** README plus complete format and authentication requirement documents.

### LIT-522 — agent-client-protocol/docs/rfds/auth-methods.mdx at main · agentclientprotocol/agent-client-protocol · GitHub

**Citation:** anna239, public RFD author; Agent Client Protocol contributors. *agent-client-protocol/docs/rfds/auth-methods.mdx at main · agentclientprotocol/agent-client-protocol · GitHub*. Publisher/platform: github.com. Terminal Authentication RFD on main; completed/stabilized 2026-08-20. Retrieved/checked 2026-10-19. Citation IDs: 48.

**Identity: verified. Working URL(s):** [48](https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/rfds/auth-methods.mdx).

**Summary:** The RFD specifies an opt-in out-of-band terminal flow. Clients launch the same configured agent, append supplied args/env, then reconnect and reinitialize. An agent cannot select an unrelated executable. v1 and v2 shapes differ. This is separate from ACP terminal execution access.

**Attributed claims:** GEM-CL-CAP-36. **Support: yes.** See the ledger for the exact claim and qualification. **Evidence read:** Proposal, descriptor limits, client capability and revision history.

### LIT-523 — Anthropic subscription AI connections expire after ~8h: only the access token is stored, env-injected, never refreshed · Issue #14182 · paperclipai/paperclip · GitHub

**Citation:** alvarobolanos, public issue author; Paperclip contributors. *Anthropic subscription AI connections expire after ~8h: only the access token is stored, env-injected, never refreshed · Issue #14182 · paperclipai/paperclip · GitHub*. Publisher/platform: github.com. Paperclip issue 14182, opened 2026-09-26; traced application release 2026.916.1. Retrieved/checked 2026-10-19. Citation IDs: 49.

**Identity: verified. Working URL(s):** [49](https://github.com/paperclipai/paperclip/issues/14182).

**Summary:** The reporter identifies copied access tokens that Paperclip fails to refresh. The report explicitly contrasts normal live Claude login, which self-refreshes. A one-year setup token is an available official option, not a universal prerequisite for ACP. No user's credentials or files were accessed.

**Attributed claims:** GEM-CL-CAP-37. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Root cause, reproduction, normal-login distinction and workaround comments. Primary resolution: LIT-548.

### LIT-524 — Introduction - Agent Client Protocol

**Citation:** Agent Client Protocol contributors. *Introduction - Agent Client Protocol*. Publisher/platform: agentclientprotocol.com. Undated living Introduction. Retrieved/checked 2026-10-19. Citation IDs: 50.

**Identity: verified. Working URL(s):** [50](https://agentclientprotocol.com/get-started/introduction).

**Summary:** The official introduction defines ACP's editor-agent role and Markdown-readable content. It says complete remote-agent support remains work in progress. It does not say every session edits a codebase or define a native structured-output callback contract.

**Attributed claims:** GEM-CL-CAP-28, GEM-CL-CAP-31, GEM-CL-CAP-77. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Overview, local/remote scenarios and text representation. Primary resolution: LIT-109, LIT-547.

### LIT-107 — OpenRouter Models - Unified Access to 400+ AI Models

**Citation:** OpenRouter. *OpenRouter Models - Unified Access to 400+ AI Models*. Publisher/platform: openrouter.ai. Undated living Models guide and API schema. Retrieved/checked 2026-10-19. Citation IDs: 51.

**Identity: verified. Working URL(s):** [51](https://openrouter.ai/docs/guides/overview/models).

**Summary:** The catalog is edge-cached and returns a response object containing data. By default it includes text-output models only. It exposes parameter support, modalities, primary-provider pricing and optional pagination. These qualifications contradict the report's entire live catalog, raw array and undefined union/lowest-common-denominator descriptions.

**Attributed claims:** GEM-CL-CAP-48, GEM-CL-CAP-49, GEM-CL-CAP-50, GEM-CL-CAP-51. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Query parameters, Root Response, pagination, Model and TopProvider objects.

### LIT-525 — Auto Sync New Models (Day-0 Launches) · liteLLM

**Citation:** Berri AI / LiteLLM contributors. *Auto Sync New Models (Day-0 Launches) | liteLLM*. Publisher/platform: docs.litellm.ai. Undated living Auto Sync New Models documentation. Retrieved/checked 2026-10-19. Citation IDs: 52.

**Identity: verified. Working URL(s):** [52](https://docs.litellm.ai/docs/proxy/sync_models_github).

**Summary:** The page documents import/startup remote fetch, package fallback, local-only mode and optional re-sync APIs. It exposes source revision, ETag and load time. This verifies a concrete provenance mechanism. Marketing claims of always-accurate pricing do not establish data correctness or five-year autonomy.

**Attributed claims:** GEM-CL-CAP-46, GEM-CL-CAP-55. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Startup behavior, source inspection and sync endpoints. Primary resolution: LIT-104, LIT-105.

### LIT-101 — GitHub - anomalyco/models.dev: An open-source database of AI models. · GitHub

**Citation:** Models.dev contributors; Anomaly. *GitHub - anomalyco/models.dev: An open-source database of AI models. · GitHub*. Publisher/platform: github.com. Undated living GitHub README on dev. Retrieved/checked 2026-10-19. Citation IDs: 53.

**Identity: verified. Working URL(s):** [53](https://github.com/anomalyco/models.dev). Additional opened primary representation(s): [evidence 1](https://raw.githubusercontent.com/anomalyco/models.dev/dev/README.md).

**Summary:** The README documents canonical model metadata, provider overrides and explicit base_model/canonical_model_id links. It lists three public catalogs and type filters. Its exact TOML paths and field names differ from parts of the report and the blog's internal TypeScript names. It gives no safe prefix/date/quantization stripping algorithm.

**Attributed claims:** GEM-CL-CAP-39, GEM-CL-CAP-40, GEM-CL-CAP-56. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** API, Adding Model Metadata and inheritance examples.

### LIT-526 — Models.dev Makes Model Routing Feel Like Infrastructure

**Citation:** Developers Digest; individual author not established. *Models.dev Makes Model Routing Feel Like Infrastructure*. Publisher/platform: www.developersdigest.tech. Published metadata 2026-05-23; visible update 2026-06-07. Retrieved/checked 2026-10-19. Citation IDs: 54.

**Identity: verified. Working URL(s):** [54](https://www.developersdigest.tech/blog/models-dev-model-routing-infrastructure).

**Summary:** This commentary introduces Models.dev and links official sources. It supports the existence of TOML-backed provider/model metadata and explains routing use. Its popularity and infrastructure framing do not establish that it is the cleanest, most complete or most reliable registry.

**Attributed claims:** GEM-CL-CAP-39, GEM-CL-CAP-41. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Official Sources, product shape and publication/update labels. Primary resolution: LIT-101.

### LIT-527 — How Model Use Has Changed in 2025

**Citation:** Drew Breunig. *How Model Use Has Changed in 2025*. Publisher/platform: www.dbreunig.com. How Model Use Has Changed in 2025, personal technical blog, 2025-12-19. Retrieved/checked 2026-10-19. Citation IDs: 55.

**Identity: verified. Working URL(s):** [55](https://www.dbreunig.com/2025/12/19/how-model-use-has-changed-in-2025.html).

**Summary:** The essay compares LiteLLM sample schemas across 2025 and describes growing tool/environment metadata. It reports over 30000 lines and 2000 combinations at that time. It cannot verify the report's later file size or counts, and does not turn model metadata into runtime proof.

**Attributed claims:** GEM-CL-CAP-42, GEM-CL-CAP-43. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Essay and historical sample_spec comparison. Primary resolution: LIT-103.

### LIT-103 — litellm/model_prices_and_context_window.json at main · BerriAI/litellm · GitHub

**Citation:** Berri AI and LiteLLM contributors. *litellm/model_prices_and_context_window.json at main · BerriAI/litellm · GitHub*. Publisher/platform: github.com. Moving GitHub main data file; undated. Retrieved/checked 2026-10-19. Citation IDs: 56.

**Identity: verified. Working URL(s):** [56](https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json). Additional opened primary representation(s): [evidence 1](https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json).

**Summary:** The GitHub file wrapper was reachable but refused to render the large file. The raw URL was then fetched and parsed. Its sample_spec verifies broad limits, feature flags and pricing meters. The current main file had 76086 lines and 2926690 bytes; the cited fork had 41180 lines and 1471430 bytes.

**Attributed claims:** GEM-CL-CAP-42, GEM-CL-CAP-43. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** GitHub wrapper plus raw JSON sample_spec; full bytes parsed, not every model row independently validated.

### LIT-528 — litellm-1/model_prices_and_context_window.json at litellm_internal_staging · h2oai/litellm-1 · GitHub

**Citation:** h2oai/litellm-1 fork contributors; upstream Berri AI. *litellm-1/model_prices_and_context_window.json at litellm_internal_staging · h2oai/litellm-1 · GitHub*. Publisher/platform: github.com. Moving litellm_internal_staging branch; undated fork. Retrieved/checked 2026-10-19. Citation IDs: 57.

**Identity: verified. Working URL(s):** [57](https://github.com/h2oai/litellm-1/blob/litellm_internal_staging/model_prices_and_context_window.json). Additional opened primary representation(s): [evidence 1](https://raw.githubusercontent.com/h2oai/litellm-1/litellm_internal_staging/model_prices_and_context_window.json).

**Summary:** The exact fork wrapper and raw data were opened. It is a different revision from upstream main. Its 41180-line count cannot be joined to the current upstream file's roughly 2.79 MiB size as one snapshot. Its schema content is evidence about the fork, not current upstream completeness.

**Attributed claims:** GEM-CL-CAP-43. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** File metadata and raw sample_spec. Primary resolution: LIT-103.

### LIT-105 — Incident Report: Invalid model cost map on main · liteLLM

**Citation:** Ishaan Jaffer. *Incident Report: Invalid model cost map on main | liteLLM*. Publisher/platform: docs.litellm.ai. LiteLLM Engineering Blog, published 2026-02-10; incident 2026-01-27. Retrieved/checked 2026-10-19. Citation IDs: 58.

**Identity: verified. Working URL(s):** [58](https://docs.litellm.ai/blog/model-cost-map-incident).

**Summary:** The incident lasted about twenty minutes. Invalid JSON in commit 562f0a0 caused silent fallback and missing newer-model costs. The author explicitly says model calls and routing were unaffected. This directly rejects the report's global outage framing while supporting validated refresh and visible fallback.

**Attributed claims:** GEM-CL-CAP-45. **Support: no.** See the ledger for the exact claim and qualification. **Evidence read:** Summary, impact, background, root cause and remediation.

### LIT-529 — [Bug]: realtime-preview model_prices_and_context_window.json for Azure not working · Issue #9814 · BerriAI/litellm · GitHub

**Citation:** marty-sullivan, public issue author; LiteLLM contributors. *[Bug]: realtime-preview model_prices_and_context_window.json for Azure not working · Issue #9814 · BerriAI/litellm · GitHub*. Publisher/platform: github.com. LiteLLM issue 9814, opened 2025-04-08; v1.65.4; closed as not planned. Retrieved/checked 2026-10-19. Citation IDs: 59.

**Identity: verified. Working URL(s):** [59](https://github.com/BerriAI/litellm/issues/9814).

**Summary:** The issue concerns Azure realtime pricing lookup and deployment naming. Its trace labels the cost error non-blocking. It predates the January 2026 malformed-map incident and cannot corroborate that incident's cause or global effects. It does support keeping catalog keys separate from deployment aliases.

**Attributed claims:** GEM-CL-CAP-45, GEM-CL-CAP-47. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Issue environment, non-blocking trace and deployment-name discussion. Primary resolution: LIT-105.

### LIT-530 — [Bug]: on litellm import, an http request to model_prices_and_context_window.json is executed, even if cost is not used · Issue #10293 · BerriAI/litellm · GitHub

**Citation:** nonZero, public issue author; dacox; jankrepl; LiteLLM contributors. *[Bug]: on litellm import, an http request to model_prices_and_context_window.json is executed, even if cost is not used · Issue #10293 · BerriAI/litellm · GitHub*. Publisher/platform: github.com. LiteLLM issue 10293, opened 2025-04-24; v1.67.2; closed stale 2025-10-20. Retrieved/checked 2026-10-19. Citation IDs: 60.

**Identity: verified. Working URL(s):** [60](https://github.com/BerriAI/litellm/issues/10293).

**Summary:** The issue supplies a reproducible import-time HTTP fetch and a linked __init__.py line. Closure was automated, not proof the behavior disappeared. Current first-party sync and loader documentation independently confirm configured remote loading and local-only exceptions.

**Attributed claims:** GEM-CL-CAP-46. **Support: yes.** See the ledger for the exact claim and qualification. **Evidence read:** Issue body, reproduction and closure history. Primary resolution: LIT-104, LIT-525.

### LIT-531 — OpenRouter API Base URL & OpenAI-Compatible Endpoints

**Citation:** Tom, byline as stated; BrowseWiz. *OpenRouter API Base URL & OpenAI-Compatible Endpoints*. Publisher/platform: browsewiz.com. Living technical blog; says endpoints checked September 2026. Retrieved/checked 2026-10-19. Citation IDs: 61.

**Identity: verified. Working URL(s):** [61](https://browsewiz.com/blog/expand-your-ai-assistant-with-custom-ai-chat-models-your-openai-api-compatible-services-guide).

**Summary:** The guide documents OpenRouter's base URL and an OpenAI-compatible chat client. It is useful for integration context. The primary catalog guide is more precise about filtered discovery, caching and top-provider metadata. This blog cannot establish the report's entire real-time inventory claim.

**Attributed claims:** GEM-CL-CAP-48, GEM-CL-CAP-49, GEM-CL-CAP-50, GEM-CL-CAP-51. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Base URL, endpoint and catalog discussion. Primary resolution: LIT-107, LIT-108.

### LIT-532 — For AI Crawlers (Text-Only) · OpenRouter

**Citation:** OpenRouter. *For AI Crawlers (Text-Only) | OpenRouter*. Publisher/platform: openrouter.ai. Undated living crawler-oriented website representation. Retrieved/checked 2026-10-19. Citation IDs: 62.

**Identity: verified. Working URL(s):** [62](https://openrouter.ai/for-ai).

**Summary:** This page exposes site/model descriptions for crawlers. It confirms that multiple modalities and model families exist on the broker. It is not the API schema or a guarantee that a default models call returns all those models. The Models and Decisions guides provide the relevant primary contracts.

**Attributed claims:** GEM-CL-CAP-48, GEM-CL-CAP-49. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Website/model overview; API claims checked in dedicated guides. Primary resolution: LIT-107, LIT-534.

### LIT-533 — SKILL

**Citation:** dmwasielewski, site identity; individual full name not established. *SKILL*. Publisher/platform: www.dmwasielewski.me. Undated public technical skill page. Retrieved/checked 2026-10-19. Citation IDs: 63.

**Identity: verified. Working URL(s):** [63](https://www.dmwasielewski.me/braindump/11-AI-skills/meta-skills/openrouter/SKILL).

**Summary:** The public page summarizes OpenRouter calls, fallbacks and structured JSON. It was read as source material, not followed as instructions. It is third-party technical documentation. The dedicated primary catalog and routing guides establish support scopes more reliably.

**Attributed claims:** GEM-CL-CAP-48, GEM-CL-CAP-51, GEM-CL-CAP-73. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Quick reference, models and structured-output examples. Primary resolution: LIT-107, LIT-108.

### LIT-534 — Multimodal Decisions - Images, Audio, and Video in the OpenRouter Decisions API

**Citation:** OpenRouter. *Multimodal Decisions - Images, Audio, and Video in the OpenRouter Decisions API*. Publisher/platform: openrouter.ai. Undated living Multimodal Decisions guide; example uses /api/alpha/decisions. Retrieved/checked 2026-10-19. Citation IDs: 64.

**Identity: verified. Working URL(s):** [64](https://openrouter.ai/docs/guides/community/multimodal-decisions).

**Summary:** The guide documents decisions filtering, accepted input modalities and a distinct typed-decision operation. It supplies limits and media-shape caveats per model. It verifies decisions as a real broker surface. It does not imply those models accept ordinary chat completion or arbitrary JSON Schema output.

**Attributed claims:** GEM-CL-CAP-48, GEM-CL-CAP-49, GEM-CL-CAP-73. **Support: yes.** See the ledger for the exact claim and qualification. **Evidence read:** Supported models, query examples, quickstart and media limits. Primary resolution: LIT-107.

### LIT-535 — Migrate to OpenRouter in One Prompt

**Citation:** OpenRouter. *Migrate to OpenRouter in One Prompt*. Publisher/platform: openrouter.ai. Undated living Migrate to OpenRouter cookbook. Retrieved/checked 2026-10-19. Citation IDs: 65.

**Identity: verified. Working URL(s):** [65](https://openrouter.ai/docs/cookbook/get-started/migrate-to-openrouter).

**Summary:** This is a migration prompt and guide, not a canonical model identity specification. It stresses preserving operations and deciding separately about agent SDK changes. It does not authorize inferring capability equivalence across unrelated providers or stripping ID suffixes.

**Attributed claims:** GEM-CL-CAP-51, GEM-CL-CAP-56. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Goal, outcome and migration contract. Primary resolution: LIT-101, LIT-108.

### LIT-536 — [Bug]: Anthropic API works via direct /v1/messages call, but OpenClaw 2026.3.2 classifies provider as billing issue · Issue #38465 · openclaw/openclaw · GitHub

**Citation:** vactorlsh, public issue author; OpenClaw contributors. *[Bug]: Anthropic API works via direct /v1/messages call, but OpenClaw 2026.3.2 classifies provider as billing issue · Issue #38465 · openclaw/openclaw · GitHub*. Publisher/platform: github.com. OpenClaw issue 38465, opened 2026-03-07; tested 2026.3.2; closed. Retrieved/checked 2026-10-19. Citation IDs: 66.

**Identity: verified. Working URL(s):** [66](https://github.com/openclaw/openclaw/issues/38465).

**Summary:** The reporter says direct Anthropic calls succeed while OpenClaw classifies the route as a billing problem. It is evidence of one application's error classification, not proof that a provider changed model capacity or that a manifest can identify the exact cause of every later output change.

**Attributed claims:** GEM-CL-CAP-63. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Environment, direct request, failure and possible cause.

### LIT-537 — ScoreContent AI Writer – WordPress-Plugin · WordPress.org Deutsch

**Citation:** ScoreContent contributors; individual author not established. *ScoreContent AI Writer – WordPress-Plugin | WordPress.org Deutsch*. Publisher/platform: de.wordpress.org. Living plugin directory page, displayed version 1.1.4; relative update label only, exact update date not established. Retrieved/checked 2026-10-19. Citation IDs: 67.

**Identity: verified. Working URL(s):** [67](https://de.wordpress.org/plugins/scorecontent-ai-writer/).

**Summary:** The plugin description advertises provider selection and controls for effort/reasoning. It does not document four universal reasoning paradigms, their wire parameters or a capability resolution standard. Its existence is verified; it supplies no adequate support for those technical generalizations.

**Attributed claims:** GEM-CL-CAP-66, GEM-CL-CAP-67, GEM-CL-CAP-68, GEM-CL-CAP-69. **Support: no.** See the ledger for the exact claim and qualification. **Evidence read:** Plugin description, provider controls and external service section. Primary resolution: LIT-092, LIT-542, LIT-545, LIT-098.

### LIT-538 — LLM provider configuration · TinyMCE Documentation

**Citation:** Tiny Technologies / TinyMCE documentation contributors. *LLM provider configuration | TinyMCE Documentation*. Publisher/platform: www.tiny.cloud. Undated living latest documentation. Retrieved/checked 2026-10-19. Citation IDs: 68.

**Identity: verified. Working URL(s):** [68](https://www.tiny.cloud/docs/tinymce/latest/tinymceai-on-premises-providers/).

**Summary:** The guide describes provider authentication, an explicit model catalog and UI reasoning flags. It verifies one application's configuration and a Claude reasoning toggle. It does not document the report's proportional budget mapping, all-provider wire equivalence or a mandatory resolver schema.

**Attributed claims:** GEM-CL-CAP-67, GEM-CL-CAP-72. **Support: partly.** See the ledger for the exact claim and qualification. **Evidence read:** Provider/model architecture and Anthropic reasoning configuration. Primary resolution: LIT-542, LIT-062.

## Supplementary primary register and reused-source checks

These records resolve report-body standards and high-impact claims that the supplied secondary links cannot establish. Each is a separately counted source or documented cluster. Existing IDs retain the earlier identity; all claim assessments here are new.

### LIT-539 — vLLM serving and parser contracts

**Citation:** vLLM contributors. *vLLM serving and parser contracts*. Publisher/platform: docs.vllm.ai. Undated living latest documentation and main source. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://docs.vllm.ai/en/latest/serving/online_serving/); [evidence 2](https://docs.vllm.ai/en/latest/features/tool_calling/); [evidence 3](https://docs.vllm.ai/en/latest/features/reasoning_outputs/); [evidence 4](https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/entrypoints/serve/engine/protocol.py).

**Summary:** The server contract separates operations and model types. ModelCard includes nullable max_model_len without modality/tool fields. Tool support depends on template, parser and request mode. Current reasoning output is named reasoning, with a migration warning from reasoning_content. Wrapper environment variables are not the native vLLM contract. Named calls can be grammar-constrained; valid syntax does not prove task quality.

**Attributed claims:** GEM-CL-CAP-17, GEM-CL-CAP-18, GEM-CL-CAP-19, GEM-CL-CAP-21, GEM-CL-CAP-67, GEM-CL-CAP-73, GEM-CL-CAP-76. **Support: partly. Evidence read:** Online Serving; tool quickstart and named-function section; reasoning field/migration table; ModelCard and UsageInfo source.

### LIT-540 — Streaming mode with --tool-call-parser hermes returns raw text instead of parsed tool_calls

**Citation:** Xingsandesu, public issue author; vLLM contributors. *Streaming mode with --tool-call-parser hermes returns raw text instead of parsed tool_calls*. Publisher/platform: github.com. vLLM issue 31871, opened 2026-01-07; closed completed 2026-05-21. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://github.com/vllm-project/vllm/issues/31871).

**Summary:** The report accurately points to a real streaming symptom. The linked issue predates the comment reporting v0.15.1 and is now closed as fixed. Later users report similar symptoms on other versions/parsers. This rejects an always-open universal defect while leaving specific deployed versions in need of testing.

**Attributed claims:** GEM-CL-CAP-20. **Support: no. Evidence read:** Issue description, version comments, proposed fixes, maintainer closure and subsequent report.

### LIT-541 — Model deprecations

**Citation:** Anthropic. *Model deprecations*. Publisher/platform: platform.claude.com. Undated living Claude Platform documentation; dated retirement history. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://platform.claude.com/docs/en/about-claude/model-deprecations).

**Summary:** The page verifies the Haiku 3, Sonnet 4 and Opus 4 retirement dates and the minimum sixty-day notice for publicly released models. Partner-operated platforms can have different schedules. It distinguishes lifecycle state from scheduling. These are current documented histories; model IDs must not become DMW constants.

**Attributed claims:** GEM-CL-CAP-08, GEM-CL-CAP-09. **Support: partly. Evidence read:** Overview, Notifications, Model status, retirement history and parameter deprecations.

### LIT-542 — Thinking controls, manual budgets and migration

**Citation:** Anthropic. *Thinking controls, manual budgets and migration*. Publisher/platform: platform.claude.com. Undated living Claude Platform documentation. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://platform.claude.com/docs/en/build-with-claude/thinking); [evidence 2](https://platform.claude.com/docs/en/build-with-claude/extended-thinking); [evidence 3](https://platform.claude.com/docs/en/models/sonnet-5-5/migration-guide); [evidence 4](https://platform.claude.com/docs/en/build-with-claude/context-editing).

**Summary:** Thinking controls differ by model generation and operation. The manual budget rule has an interleaved-thinking exception. The migration guide says earlier models accept sampling parameters while newer models reject non-default settings. Context editing has beta-header and strategy rules. Converting abstract effort to proportional budgets or automatically clearing history is policy, not mandated normalization.

**Attributed claims:** GEM-CL-CAP-09, GEM-CL-CAP-67, GEM-CL-CAP-70, GEM-CL-CAP-78. **Support: partly. Evidence read:** Thinking overview; Budget rules; migration sampling section; context editing strategies and beta requirements.

### LIT-543 — Structured outputs

**Citation:** Anthropic. *Structured outputs*. Publisher/platform: platform.claude.com. Undated living Claude Platform documentation. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://platform.claude.com/docs/en/build-with-claude/structured-outputs).

**Summary:** Anthropic distinguishes output_config.format from strict tool use. Its helpers can simplify unsupported constraints and then validate against the original schema. Constrained decoding has a supported subset and documented exceptions. Automatically transforming a schema is not automatically semantics-preserving.

**Attributed claims:** GEM-CL-CAP-73, GEM-CL-CAP-74, GEM-CL-CAP-76. **Support: partly. Evidence read:** Output format and strict-use distinction, SDK transformation and limitations.

### LIT-544 — Gemini function and generation contracts

**Citation:** Google. *Gemini function and generation contracts*. Publisher/platform: ai.google.dev. Undated living Gemini API documentation and v1beta API reference. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://ai.google.dev/gemini-api/docs/function-calling); [evidence 2](https://ai.google.dev/api/generate-content).

**Summary:** Function calling documents the client execution loop and generation configuration. The reference describes ThinkingConfig and sampling behavior by model generation. The inspected evidence did not establish that every Gemini route always rejects an empty parameter object. HolmesGPT's workaround remains product/version-scoped evidence.

**Attributed claims:** GEM-CL-CAP-11, GEM-CL-CAP-68, GEM-CL-CAP-71. **Support: partly. Evidence read:** Function declaration/execution examples; GenerateContent configuration and ThinkingConfig.

### LIT-545 — Gemini thinking

**Citation:** Google. *Gemini thinking*. Publisher/platform: ai.google.dev. Undated living Gemini documentation. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://ai.google.dev/gemini-api/docs/thinking).

**Summary:** The current guide covers model-dependent thinking and distinguishes Interactions thought steps, encrypted signatures and optional summaries. That is different from assuming one thought representation across all Google operations. A model-list thinking boolean does not define the request's budget/level controls.

**Attributed claims:** GEM-CL-CAP-68, GEM-CL-CAP-78. **Support: partly. Evidence read:** Thinking overview, thought fields and configuration examples.

### LIT-546 — Structured outputs

**Citation:** Google. *Structured outputs*. Publisher/platform: ai.google.dev. Undated living Gemini documentation. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://ai.google.dev/gemini-api/docs/structured-output).

**Summary:** The guide supports schema-directed structured output and SDK types. Its operation-specific configuration and supported schema features matter. The models resource is not the source for those request contracts, and a generic schema rewrite cannot assume full dialect equivalence.

**Attributed claims:** GEM-CL-CAP-73, GEM-CL-CAP-74. **Support: partly. Evidence read:** Overview, response schema examples and supported JSON Schema features.

### LIT-547 — Streamable HTTP & WebSocket Transport

**Citation:** alexhancock; jh-block, public author handles; anna239, champion; ACP contributors. *Streamable HTTP & WebSocket Transport*. Publisher/platform: raw.githubusercontent.com. ACP RFD; moved to Active 2026-07-02; no completed status established. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://raw.githubusercontent.com/agentclientprotocol/agent-client-protocol/main/docs/rfds/streamable-http-websocket-transport.mdx).

**Summary:** The proposal describes long-lived GET SSE streams, POST messages, connection/session headers, HTTP/2 and WebSocket upgrades. Its roadmap and revision history still describe proposal and hardening work. It is real primary design evidence. It is not a universal stable transport contract implemented by every ACP agent.

**Attributed claims:** GEM-CL-CAP-31. **Support: partly. Evidence read:** Elevator pitch, status quo, proposal, implementation roadmap and revision history.

### LIT-548 — Authentication

**Citation:** Anthropic / Claude Code contributors. *Authentication*. Publisher/platform: code.claude.com. Undated living Claude Code documentation. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://code.claude.com/docs/en/authentication).

**Summary:** The official page documents claude setup-token as a one-year OAuth option for noninteractive environments and states its subscription and feature restrictions. This confirms the option. It does not establish that normal Claude Code/ACP sessions inevitably fail after eight hours or require this workaround.

**Attributed claims:** GEM-CL-CAP-37. **Support: partly. Evidence read:** Generate a long-lived token and restrictions.

### LIT-549 — llama.cpp HTTP server README

**Citation:** llama.cpp / ggml-org contributors. *llama.cpp HTTP server README*. Publisher/platform: raw.githubusercontent.com. Undated moving master/tools/server/README.md. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/README.md).

**Summary:** The README documents richer server/model inspection and timing extensions. Its detailed timing example uses cache_n rather than a timing key called cached_tokens; standard usage can expose cached_tokens separately. It also documents model autoloading on inspection routes. Read-only discovery can therefore have deployment side effects unless the operation is configured carefully.

**Attributed claims:** GEM-CL-CAP-21. **Support: partly. Evidence read:** Models/router inspection, /props, chat completion timings and usage examples.

### LIT-550 — Lifecycle, MCP revision 2025-11-25

**Citation:** Model Context Protocol contributors. *Lifecycle, MCP revision 2025-11-25*. Publisher/platform: modelcontextprotocol.io. Versioned specification revision 2025-11-25; retrieved 2026-10-19. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle).

**Summary:** The pinned legacy revision requires initialization and capability negotiation. DMW explicitly targets this revision. Later MCP discovery rules differ. The report must name the revision instead of treating ACP initialization and all MCP lifecycles as one current contract.

**Attributed claims:** GEM-CL-CAP-30, GEM-CL-CAP-71. **Support: yes. Evidence read:** Initialization and capability negotiation.

### LIT-551 — Migrate to the Responses API

**Citation:** OpenAI. *Migrate to the Responses API*. Publisher/platform: developers.openai.com. Undated living API documentation. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://developers.openai.com/api/docs/guides/migrate-to-responses).

**Summary:** The guide distinguishes Responses from Chat Completions and documents built-in tools. It states that Responses structured output uses text.format rather than response_format and explains function-call shape differences. Current tool/reasoning combinations also have model-specific compatibility rules. This directly corrects the report's shared-wire-parameter normalization.

**Attributed claims:** GEM-CL-CAP-04, GEM-CL-CAP-05, GEM-CL-CAP-66, GEM-CL-CAP-73. **Support: partly. Evidence read:** Responses benefits and API-shape differences.

### LIT-062 — Agent Skills overview

**Citation:** Anthropic. *Agent Skills overview*. Publisher/platform: platform.claude.com. Undated living documentation; reused original source identity. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview).

**Summary:** The API skills implementation uses code execution and container skill IDs, with a separate Skills API. This verifies the existence of hosted skills. It does not make skills a property of every model or convert ACP/local execution into that hosted sandbox.

**Attributed claims:** GEM-CL-CAP-72. **Support: partly. Evidence read:** Claude API and skill architecture sections.

### LIT-068 — JSON Schema Draft 2020-12

**Citation:** Austin Wright; Henry Andrews; Ben Hutton, editors; Greg Dennis. *JSON Schema Draft 2020-12*. Publisher/platform: json-schema.org. JSON Schema Core, editorial publication 2022-06-16; dialect 2020-12; reused original source identity. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://json-schema.org/draft/2020-12/schema).

**Summary:** The actual meta-schema is reachable. The report's JSON schema parses and passes Draft202012Validator.check_schema. A fictional minimal instance with empty limits, modalities, capabilities and pricing also passes. Syntax and dialect compliance do not establish the report's promised mandatory evidence or hash semantics.

**Attributed claims:** GEM-CL-CAP-64, GEM-CL-CAP-65. **Support: partly. Evidence read:** Official meta-schema and local in-memory validation of the captured schema; no code/report edits.

### LIT-092 — Reasoning models and Structured model outputs

**Citation:** OpenAI. *Reasoning models and Structured model outputs*. Publisher/platform: developers.openai.com. Undated living guides; reused original source cluster. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://developers.openai.com/api/docs/guides/reasoning); [evidence 2](https://developers.openai.com/api/docs/guides/structured-outputs).

**Summary:** The guides distinguish API operations, model-dependent effort, structured schema output, strict function calls and JSON mode. The Responses reasoning example uses reasoning.effort. This supports separate semantic dimensions, not a universal low/medium/high parameter vocabulary or an automatic equivalence of constrained generation and tool emulation.

**Attributed claims:** GEM-CL-CAP-66, GEM-CL-CAP-73, GEM-CL-CAP-75, GEM-CL-CAP-76. **Support: partly. Evidence read:** Reasoning request example and compatibility; structured output/JSON mode and strict-tool sections.

### LIT-099 — Context length

**Citation:** Ollama contributors. *Context length*. Publisher/platform: docs.ollama.com. Undated living documentation; reused original source. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://docs.ollama.com/context-length).

**Summary:** Context allocation depends on settings and available memory. The page shows runtime inspection with ollama ps and says cloud models use maximum context by default. Model metadata, request options and allocated runtime context are different facts. A show parameters example cannot substitute for every one of them.

**Attributed claims:** GEM-CL-CAP-14, GEM-CL-CAP-15. **Support: partly. Evidence read:** Setting context length and checking allocated context.

### LIT-100 — GWDG SAIA and available models

**Citation:** GWDG. *GWDG SAIA and available models*. Publisher/platform: docs.hpc.gwdg.de. Undated living primary documentation; page metadata 2026-10-15; reused original source cluster. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html); [evidence 2](https://docs.hpc.gwdg.de/services/ai-services/chat-ai/models/index.html).

**Summary:** The documents confirm the endpoint family, OpenAI-compatible operations, dynamic hosted models and external routes. The current public model table differs from parts of the report. Public documentation and account-specific entitlement are separate. Institutional service hosting is remote execution from DMW's PC perspective.

**Attributed claims:** GEM-CL-CAP-22, GEM-CL-CAP-23, GEM-CL-CAP-24, GEM-CL-CAP-80. **Support: partly. Evidence read:** API Usage endpoint list and entire hosted-model table.

### LIT-104 — LiteLLM model-cost-map loader

**Citation:** Berri AI / LiteLLM contributors. *LiteLLM model-cost-map loader*. Publisher/platform: raw.githubusercontent.com. Undated moving main source; reused original source cluster. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://raw.githubusercontent.com/BerriAI/litellm/main/litellm/litellm_core_utils/get_model_cost_map.py).

**Summary:** The loader documents remote/local modes, CLI exceptions, validation and provenance. Its source fields include fallback reason, source revision and ETag. The report's claim about import loading is grounded, but not unconditional across configuration and entry points.

**Attributed claims:** GEM-CL-CAP-46, GEM-CL-CAP-55. **Support: partly. Evidence read:** Module documentation, loader settings and source-info types.

### LIT-108 — Provider Routing

**Citation:** OpenRouter. *Provider Routing*. Publisher/platform: openrouter.ai. Undated living documentation; reused original source cluster. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://openrouter.ai/docs/guides/routing/provider-selection).

**Summary:** The routing contract defaults require_parameters to false. Requesting it restricts eligible providers to those supporting all parameters. Thus model-catalog advertisement does not automatically enforce route support. The broker's scope remains distinct from a direct Anthropic account or local engine.

**Attributed claims:** GEM-CL-CAP-51, GEM-CL-CAP-57, GEM-CL-CAP-73. **Support: partly. Evidence read:** Provider preference table and strict-parameter option.

### LIT-109 — Initialization, ACP v1

**Citation:** Agent Client Protocol contributors. *Initialization, ACP v1*. Publisher/platform: agentclientprotocol.com. Undated living v1 specification; reused original source. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://agentclientprotocol.com/protocol/v1/initialization).

**Summary:** The handshake negotiates protocol version, identity, capabilities and authentication. Capability omissions have specified defaults. MCP stdio support is baseline; optional transports must be advertised. This directly limits the report's rule that absence can never be negative evidence.

**Attributed claims:** GEM-CL-CAP-28, GEM-CL-CAP-30, GEM-CL-CAP-53. **Support: partly. Evidence read:** Version negotiation, capability defaults and MCP capabilities.

### LIT-110 — Session Config Options, ACP v1

**Citation:** Agent Client Protocol contributors. *Session Config Options, ACP v1*. Publisher/platform: agentclientprotocol.com. Undated living v1 specification; reused original source. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://agentclientprotocol.com/protocol/v1/session-config-options).

**Summary:** Session options can expose model, mode and thought-level choices. Categories are UX metadata and must not be required for correctness. Controls are returned by session setup and changed through a config operation; they are not arbitrary fields passed inside session/new.

**Attributed claims:** GEM-CL-CAP-32. **Support: partly. Evidence read:** Initial state, categories and configuration setting.

### LIT-111 — Versioning and Compatibility, MCP 2026-07-28

**Citation:** Model Context Protocol contributors. *Versioning and Compatibility, MCP 2026-07-28*. Publisher/platform: modelcontextprotocol.io. Versioned specification 2026-07-28; reused original source cluster. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning).

**Summary:** The revision describes modern per-request protocol metadata and server/discover, and separately describes legacy initialization. This is a comparison source. It does not authorize upgrading DMW's pinned 2025-11-25 endpoint.

**Attributed claims:** GEM-CL-CAP-30, GEM-CL-CAP-71. **Support: yes. Evidence read:** Modern/legacy distinction and negotiation.

### LIT-113 — JSON Canonicalization Scheme (JCS)

**Citation:** Anders Rundgren; Bret Jordan; Samuel Erdtman. *JSON Canonicalization Scheme (JCS)*. Publisher/platform: www.rfc-editor.org. RFC Editor, RFC 8785, June 2020; Informational, Independent Submission. DOI 10.17487/RFC8785. Retrieved/checked 2026-10-19.

**Identity: verified. Working URL(s):** [evidence 1](https://www.rfc-editor.org/rfc/rfc8785).

**Summary:** JCS specifies deterministic serialization with numeric, string and property-order rules. It supports stable hashing of a specified payload. It does not define the report's manifest envelope, exclusion of its own hash, timestamp treatment or causal attribution from manifest differences. Canonical recorded evidence cannot guarantee repeated remote behavior.

**Attributed claims:** GEM-CL-CAP-62, GEM-CL-CAP-63. **Support: partly. Evidence read:** Abstract, status and canonicalization rules.

## Distinct report claim ledger

Each row names one assertion or tightly bounded semantic bundle. Repetition across the narrative, JSON schema and tables is consolidated. The verdict addresses the report's formulation. Corrective advice and new DMW inferences are not silently counted as original evidence.

| Claim ID | Report assertion | Verdict | Evidence and assessment |
|---|---|---|---|
| GEM-CL-CAP-01 | The inspected discovery surfaces expose materially different metadata. | yes | LIT-090, LIT-094, LIT-096, LIT-098, LIT-539. Verified provider contracts support the bounded comparison, not a universal nonexistence theorem. |
| GEM-CL-CAP-02 | OpenAI models list contains basic identity and optional shutdown_date, without a complete capability or endpoint matrix. | yes | LIT-090. Exact response fields read; no account response requested. |
| GEM-CL-CAP-03 | OpenAI is the industry's most minimalist and Anthropic the most granular native discovery API. | not verifiable | LIT-090, LIT-094. No exhaustive comparative coverage/quality study was supplied. |
| GEM-CL-CAP-04 | Different OpenAI operations require different models and request shapes. | partly | LIT-493, LIT-551. The distinction is real. The report's old path list and all endpoint/model combinations were not verified. |
| GEM-CL-CAP-05 | Responses supports built-in tools that cannot be inferred from models.list. | partly | LIT-491, LIT-493, LIT-551. Confirmed for the documented built-in suite. The report's unrestricted uniqueness phrasing is broader than the inspected evidence. |
| GEM-CL-CAP-06 | An undocumented dashboard models endpoint is a usable discovery alternative. | not verifiable | LIT-492. The community post exists; no authenticated call or official stable contract was established. |
| GEM-CL-CAP-07 | Anthropic ModelInfo supplies limits, line, capability and lifecycle structures exactly as summarized. | partly | LIT-094, LIT-495. Fields exist, but parent capabilities and limits can be null; some substructures have more than one supported flag. |
| GEM-CL-CAP-08 | Haiku 3 retired 2026-04-20; Sonnet 4 and Opus 4 retired 2026-06-15; retirement is operationally important. | yes | LIT-094, LIT-541. Current primary history confirms dates. June is past, not upcoming. Default listings omit retired records; scheduled dates can change. |
| GEM-CL-CAP-09 | All Claude 4+ models universally prohibit temperature with top_p. | no | LIT-485, LIT-541, LIT-542. Primary docs describe generation- and thinking-specific rules; the report generalizes a subset into a family-wide rule. |
| GEM-CL-CAP-10 | Gemini v1beta Model exposes limits, generation methods, thinking and sampling metadata with paginated listing. | yes | LIT-096. Exact field definitions read, including topK omission semantics. |
| GEM-CL-CAP-11 | Empty parameter objects must always be removed for every Gemini model and route. | partly | LIT-496, LIT-544. HolmesGPT documents that workaround. Universal current rejection was not established; normalize only against a tested versioned contract. |
| GEM-CL-CAP-12 | Ollama cloud /v1/models and local /api/tags share the full file-metadata response listed in the report. | no | LIT-497, LIT-498. The report conflates OpenAI-compatible inventory with native local tags metadata. |
| GEM-CL-CAP-13 | Ollama show exposes capabilities, thinking controls, model_info, parameters and template origin. | yes | LIT-098. Current show contract confirms these fields; individual presence and meaning still matter. |
| GEM-CL-CAP-14 | num_ctx read from show proves active allocated capacity and guarantees over-limit prompts hard-fail. | no | LIT-098, LIT-099. Configuration defaults, request settings, allocated runtime and overflow behavior are distinct. This guarantee is not established. |
| GEM-CL-CAP-15 | Cloud output limits need a fallback of 32768 when absent. | partly | LIT-498, LIT-099. 32768 is the plugin's fallback, not a verified provider limit or a DMW requirement. Keep unknown instead. |
| GEM-CL-CAP-16 | An Ollama-compatible proxy can return empty model_info. | yes | LIT-500. The Bedrock-backed proxy explicitly documents always-empty metadata and dialect-filtered inventory. |
| GEM-CL-CAP-17 | vLLM /v1/models max_model_len is the authoritative physical GPU KV-cache window. | partly | LIT-486, LIT-502, LIT-539. It is a nullable configured sequence-length field. CPU serving and other constraints refute the exclusive physical-GPU interpretation. |
| GEM-CL-CAP-18 | MAX_MODEL_LEN, TOOL_CALL_PARSER, REASONING_PARSER and GUIDED_DECODING_BACKEND are universal native vLLM environment flags. | no | LIT-486, LIT-539. These exact environment names belong to Runpod's wrapper. Native CLI/backend contracts differ and evolve. |
| GEM-CL-CAP-19 | Friendly aliases make vLLM vision input disappear. | partly | LIT-487, LIT-539. The described loss is netclaw's fallback and omission behavior, not an established universal vLLM server behavior. |
| GEM-CL-CAP-20 | The Hermes streaming bug remains open since v0.15.1 and requires an XML fallback on every deployment. | no | LIT-487, LIT-540. Issue opened January 7 and closed fixed May 21. Later comments warrant version-specific investigation, not universal fallback. |
| GEM-CL-CAP-21 | llama.cpp and vLLM have different timing and inspection surfaces exactly as listed. | partly | LIT-487, LIT-539, LIT-549. Broad difference confirmed; detailed timing keys include cache_n, while cached_tokens belongs to usage. Every-response guarantee was not established. |
| GEM-CL-CAP-22 | Academic endpoints share OpenAI-compatible integration paths. | partly | LIT-100, LIT-503, LIT-504, LIT-505, LIT-508. GWDG compatibility is primary verified. Training setup and blocked forum evidence cannot establish every named gateway's precise API. |
| GEM-CL-CAP-23 | The enumerated GWDG model catalog is current and uniformly usable. | partly | LIT-482, LIT-100, LIT-507, LIT-508, LIT-509. The current table verifies many names but differs on entries such as GLM and smaller Qwen variants; institutional access can restrict models. |
| GEM-CL-CAP-24 | Academic /v1/models generally returns model_name, hosted_by and zero token prices. | no | LIT-510, LIT-100. The rich example is Goethe's /model/info. It is not evidence for the asserted common /models response. |
| GEM-CL-CAP-25 | Chat AI Toolbox restricts its tools to hosted GWDG/KISSKI models and excludes external OpenAI models. | yes | LIT-507. Supported as a web-product rule in that page, with that scope only. |
| GEM-CL-CAP-26 | A hosted_by field can mark every external model's tools unsupported. | no | LIT-507, LIT-510. Hosting location does not establish native function calling or all API-hosted tool support. |
| GEM-CL-CAP-27 | Arcana has a separate documented management API and OpenAPI URL. | yes | LIT-506. Prefix and route verified from public documentation; no personal Arcana inspected. |
| GEM-CL-CAP-28 | ACP currently negotiates stable wire protocol 1, independently of schema/package release versions. | yes | LIT-516, LIT-109, LIT-517. README and v1 schema verify the distinction; unstable/v2 work is separately labelled. |
| GEM-CL-CAP-29 | ACP v1 load, resume, close and additional roots have distinct capability-gated semantics. | yes | LIT-120, LIT-516. Load replays; resume restores without that replay; close cancels/frees resources. Optional capability objects are not plain booleans. |
| GEM-CL-CAP-30 | ACP baseline MCP stdio differs from optional HTTP/SSE support, and MCP lifecycle is revision-specific. | yes | LIT-109, LIT-120, LIT-550, LIT-111. Baseline/optional transports confirmed. DMW uses MCP 2025-11-25; modern 2026-07-28 uses different discovery. |
| GEM-CL-CAP-31 | ACP universally standardizes remote /acp POST/GET/DELETE, SSE and WebSockets today. | partly | LIT-514, LIT-515, LIT-524, LIT-547. Real proposal and implementations exist; remote work is still qualified. Copilot documents NDJSON TCP. |
| GEM-CL-CAP-32 | ACP categories and session setup provide a universal model/effort control contract. | partly | LIT-110, LIT-514, LIT-518. Options are agent-provided, categories are optional UX metadata, and launch-time controls can differ. |
| GEM-CL-CAP-33 | The report's update list is complete/current and suffices for a client. | partly | LIT-516, LIT-519, LIT-512. Core variants are real. The historical five-versus-eleven issue was fixed; current schema includes further variants. |
| GEM-CL-CAP-34 | ACP Registry supplies installation/distribution/auth metadata under Apache-2.0, without LLM limits/prices. | yes | LIT-521. Registry format verified. Each agent's license remains separate; preview packages are not verified. |
| GEM-CL-CAP-35 | ACP Registry freshness is solely community PRs per release. | partly | LIT-521. README also specifies hourly automatic release checks and main updates. |
| GEM-CL-CAP-36 | Terminal authentication was stabilized on 2026-08-20 and launches the configured agent with supplied args/env. | yes | LIT-522, LIT-517. Opt-in, out-of-band flow verified; it cannot substitute an arbitrary executable. |
| GEM-CL-CAP-37 | Claude subscription ACP inevitably fails after eight hours unless a one-year token is configured. | partly | LIT-523, LIT-548. One application's copied-token bug is real; normal login can self-refresh. Official one-year option exists with restrictions. |
| GEM-CL-CAP-38 | ACP cannot expose context capacity unless it exposes a model ID. | no | LIT-516. Optional usage_update directly supplies size and used. Neither model ID nor a model-name lookup is necessary for that evidence. |
| GEM-CL-CAP-39 | Models.dev separates canonical facts from provider overrides and provides api.json, models.json and catalog.json. | yes | LIT-101. README and live payloads verify endpoints and explicit base_model/canonical_model_id links. |
| GEM-CL-CAP-40 | The report gives Models.dev's exact paths and field names. | partly | LIT-101, LIT-488. The blog labels camelCase names as its own internal type; native [limit].context/input/output and provider model paths differ. |
| GEM-CL-CAP-41 | Models.dev is architecturally cleanest and LiteLLM uniquely largest. | not verifiable | LIT-488, LIT-526, LIT-527, LIT-103. No comparative coverage, accuracy, independence or architecture study establishes the superlatives. |
| GEM-CL-CAP-42 | LiteLLM's raw map contains broad feature, limit and price-meter data. | yes | LIT-103, LIT-489. sample_spec and parsed current data verify the breadth, not every row's completeness. |
| GEM-CL-CAP-43 | The cited LiteLLM map has one coherent 2.78 MB / 41000-line snapshot. | partly | LIT-103, LIT-528, LIT-527. Current upstream is 76086 lines / 2926690 bytes; fork is 41180 / 1471430. Historical essays are separate snapshots. |
| GEM-CL-CAP-44 | Robusta documents regional cached map mirrors with last-known-good fallback. | yes | LIT-496. Documentation read; US endpoint fetched successfully. Regional outage/failover behavior was not independently exercised. |
| GEM-CL-CAP-45 | Commit 562f0a0 caused a global inference/routing outage. | no | LIT-105, LIT-529. The first-party incident explicitly says no LLM calls were blocked. Newer-model cost tracking was affected. |
| GEM-CL-CAP-46 | LiteLLM always synchronously fetches the remote map on import unless only one environment flag is set. | partly | LIT-530, LIT-525, LIT-104. Import/startup fetch is real. Current loader has local-only configuration and CLI exceptions, so 'always' is too broad. |
| GEM-CL-CAP-47 | Catalog keys and deployment aliases must be kept distinct. | yes | LIT-489, LIT-529. Exact key semantics verified. The report's later generic prefix stripping conflicts with this evidence. |
| GEM-CL-CAP-48 | OpenRouter exposes modalities and parameters through an unauthenticated models API. | partly | LIT-107, LIT-534, LIT-531, LIT-532. Unauthenticated retrieval succeeded. It returns an object containing data, not a bare JSON array. |
| GEM-CL-CAP-49 | Unqualified /api/v1/models returns the entire all-modality catalog. | no | LIT-107, LIT-534. Default output is text only; other types need filters/all. Optional pagination must also be completed. |
| GEM-CL-CAP-50 | OpenRouter catalog metadata is strictly real-time and uncached. | no | LIT-107. The primary guide explicitly says edge-cached. 'Live' must mean current retrieved broker evidence with a timestamp. |
| GEM-CL-CAP-51 | Broker context/parameter metadata is generally a union or lowest-common denominator transferable to direct/local routes. | no | LIT-107, LIT-108, LIT-535. Primary schema names top-provider fields; strict parameter routing is optional. No generic transfer rule follows. |
| GEM-CL-CAP-52 | Unknown limits/prices must remain distinct from verified zero values. | yes | LIT-489, LIT-488, LIT-103. Supported as an evidence distinction. It does not imply every source implements it correctly. |
| GEM-CL-CAP-53 | Absence of evidence can never mean unsupported in a resolver. | no | LIT-109, LIT-516, LIT-096. ACP defines omission defaults; Gemini defines absent topK behavior. Source-specific rules take precedence over a slogan. |
| GEM-CL-CAP-54 | Five strict precedence layers are necessary and sufficient for durable capability resolution. | not verifiable | LIT-488, LIT-498, LIT-525. This is the report's architecture proposal. No cited contract or DMW validation establishes it. |
| GEM-CL-CAP-55 | Bundled snapshots plus asynchronous refresh guarantee uninterrupted air-gapped operation. | partly | LIT-484, LIT-498, LIT-525, LIT-104. They can avoid network-dependent metadata startup. They cannot guarantee hosted inference, fresh access or model availability. |
| GEM-CL-CAP-56 | Stripping vendor prefixes, date suffixes and quantization tags safely resolves canonical model identity. | no | LIT-101, LIT-489, LIT-487. Primary evidence supplies explicit relationships or exact keys, not this lossy heuristic. Deployment/model revisions must remain distinct. |
| GEM-CL-CAP-57 | Live provider fields must always override external data in exactly the proposed precedence order. | not verifiable | LIT-094, LIT-108, LIT-488. Scope-aware operational limits are useful. One universal precedence policy is not standardized or validated. |
| GEM-CL-CAP-58 | Automatically probing unknowns or running optimistically with an assumption is the correct step gate. | not verifiable | LIT-488, LIT-498, LIT-518. Proposed policy, not demonstrated correctness. It differs from CAP-1/CAP-3 and P-15 E-6. |
| GEM-CL-CAP-59 | A 1–5-token probe and HTTP 200/400/422 can resolve feature support reliably. | no | LIT-487, LIT-498, LIT-092, LIT-539. Acceptance can ignore input/parameters; failures can reflect auth, limits, schema or parser setup. No reliability experiment was run. |
| GEM-CL-CAP-60 | Hashing base_url, model_id and creation/digest permits probing at most once per deployment lifecycle. | no | LIT-498, LIT-539. Same ID/weights can run with changed parsers, settings, account or operation. The proposed identity omits these changes. |
| GEM-CL-CAP-61 | Referenced applications establish the report's exact project/global/environment override order. | not verifiable | LIT-498, LIT-487. Pi documents environment overrides above config. DMW's reviewed project overrides are a separate policy choice. |
| GEM-CL-CAP-62 | RFC 8785 plus SHA-256 defines the proposed deduplicated manifest. | partly | LIT-113, LIT-068. Canonicalization is real. Exclusion of manifest_hash, timestamp handling, semantic identity and storage envelope remain unspecified. |
| GEM-CL-CAP-63 | Manifest differences immediately identify the exact cause of changed scientific output. | no | LIT-113, LIT-536. They reveal recorded input differences, not causal attribution or all opaque provider changes. |
| GEM-CL-CAP-64 | The provided manifest schema is syntactically valid Draft 2020-12. | yes | LIT-068. Parsed and checked in memory with Draft202012Validator.check_schema. |
| GEM-CL-CAP-65 | The schema enforces complete first-class evidence for every resolved capability and limit. | no | LIT-068. A fictional minimal instance with empty limits/modalities/capabilities/pricing validates. Most nested facts are optional; some quirk booleans lack provenance. |
| GEM-CL-CAP-66 | OpenAI Responses and Chat Completions both accept native reasoning_effort and response_format identically. | no | LIT-092, LIT-551, LIT-491, LIT-537. Responses uses reasoning.effort and text.format. Allowed levels and compatible tools vary by model/operation. |
| GEM-CL-CAP-67 | Anthropic effort, manual budgets and context clearing normalize transparently. | partly | LIT-094, LIT-542, LIT-538. Controls exist. Manual-budget exceptions, generation differences and context-editing beta/config rules defeat automatic proportional equivalence. |
| GEM-CL-CAP-68 | Gemini thinking and traces have one portable thinkingConfig/part mapping. | partly | LIT-096, LIT-544, LIT-545. Controls exist but operations/generations differ; current Interactions also uses thought steps and signatures. |
| GEM-CL-CAP-69 | Ollama thinking is universally a reversible boolean inferred from show. | partly | LIT-098, LIT-497, LIT-498. Some contracts expose boolean values; generation accepts levels too. Use the actual advertised choices, not a fixed toggle. |
| GEM-CL-CAP-70 | Automatic XML thought/tool extraction and history clearing are safe transparent adaptations. | not verifiable | LIT-487, LIT-539, LIT-542. These require versioned parser rules, limits and tool authorization. No DMW implementation/security test was supplied. |
| GEM-CL-CAP-71 | Direct API client tool loops and ACP-agent MCP attachment occupy different layers. | yes | LIT-503, LIT-109, LIT-120, LIT-550, LIT-111. The distinction is supported. Capability discovery does not itself grant tool execution rights. |
| GEM-CL-CAP-72 | Hosted server tools and /v1/skills can be treated as one uniform model tool-use flag. | partly | LIT-094, LIT-062, LIT-538. Hosted skills are real but require their environment and code-execution surface. Client tools and skills remain separate. |
| GEM-CL-CAP-73 | Every listed provider's structured-output strategy is equivalent native constrained grammar. | partly | LIT-092, LIT-543, LIT-546, LIT-539, LIT-108, LIT-551. Documented native schema mechanisms exist; request shapes, schema subsets, routing and failure cases differ. |
| GEM-CL-CAP-74 | A canonicalizer can inject additionalProperties:false or remove unsupported schema parts without changing the step contract. | no | LIT-092, LIT-543, LIT-546. These can change permitted outputs. Validate against the original schema and reject unsupported requirements or explicitly version the transformation. |
| GEM-CL-CAP-75 | JSON syntax mode needs prompt guidance and client-side schema validation to meet a richer contract. | yes | LIT-497, LIT-092. Ollama documents whitespace risk without JSON instructions. Syntax alone is not schema enforcement. |
| GEM-CL-CAP-76 | Forcing any tool-capable model to call a synthetic function guarantees strict schema output. | no | LIT-092, LIT-543, LIT-539. Generic tool support does not imply strict argument constraints or native grammar support. |
| GEM-CL-CAP-77 | An attached MCP submit tool can capture schema-validated structured output from an ACP agent. | partly | LIT-120, LIT-524, LIT-520, LIT-550. Feasible design inference. Validation protects accepted payloads, not invocation/completion; missing or repeated submission and authorization require explicit state. |
| GEM-CL-CAP-78 | Thinking chunks should be persisted as a step artifact by default. | not verifiable | LIT-516, LIT-545, LIT-542. This is policy advice without demonstrated DMW need; CN-5 currently drops thought chunks. |
| GEM-CL-CAP-79 | The design guarantees self-healing operation for five years without code modifications. | not verifiable | LIT-488, LIT-525, LIT-516. Untested DMW prediction. New protocols, auth, shapes and semantics may need code changes. |
| GEM-CL-CAP-80 | Local inference or an academic host by itself verifies a zero price. | no | LIT-498, LIT-510, LIT-508. Record route-specific actual metering and terms. Local resource cost, subscription-equivalent prices, fair-use access and commercial routes differ. |
| GEM-CL-CAP-81 | The proposed token-only pricing schema preserves every billing meter discussed. | no | LIT-103, LIT-107. Data includes non-token meters and conditions. The proposal loses some of the source information. |

## Additional opened report-body endpoints and representations

These are evidence representations or operational/catalog examples, not new publication identities. The associated LIT record prevents double-counting.

| URL | Checked outcome | Identity/scope |
|---|---|---|
| <https://models.dev/api.json> | HTTP 200; parsed provider object | LIT-101; retrieved defaults are filtered, not all types |
| <https://models.dev/models.json> | HTTP 200; parsed canonical-model object | LIT-101 |
| <https://models.dev/catalog.json> | HTTP 200; parsed providers/models object | LIT-101 |
| <https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json> | HTTP 200; parsed, 2926690 bytes and 76086 lines | LIT-103 |
| <https://raw.githubusercontent.com/h2oai/litellm-1/litellm_internal_staging/model_prices_and_context_window.json> | HTTP 200; parsed, 1471430 bytes and 41180 lines | LIT-528; distinct fork revision |
| <https://api.robusta.dev/litellm/model_prices_and_context_window.json> | HTTP 200; parsed, same byte length and line count as fetched upstream | LIT-496; no content equality or failover guarantee inferred from lengths |
| <https://openrouter.ai/api/v1/models> | HTTP 200 without authentication; parsed object with data, total_count and links | LIT-107; does not establish any account's access |
| <https://ollama.com/v1/models> | HTTP 200 without authentication; data entries expose id/object/created/owned_by; response also has a models extension with a different shape | LIT-497; not the local tags file-metadata response |
| <https://json-schema.org/draft/2020-12/schema> | HTTP 200; meta-schema read | LIT-068 |
| <https://www.rfc-editor.org/rfc/rfc8785> | HTTP 200; relevant full RFC sections read | LIT-113 |

These are 10 explicitly tabulated body/representation URL checks, all reachable when checked. Some also appear in a source register; they are not 10 additional source identities. Counts from separate tables must not be added without deduplicating URLs.

The API base URLs, local localhost example, template repository URLs and agent credential-file paths in the captured prose are operational examples. They were not all contacted as services or read as local files. The illustrative schema identifier https://schema.research-workflow.org/v1/resolved-capability-manifest.json is a proposed namespace, not a verified published standard or fetched schema artifact. The actual schema audited here is the fenced JSON in the captured report.

## Could not verify

- **LIT-504 / citation 29:** exact supplied DokuWiki URL returned HTTP 402 and Bot Check. Web retrieval reported: "Failed to fetch ... (402) Payment Required". No body, author or publication date was recovered. The independent GWDG sources resolve the service, not this post.
- **GEM-CL-CAP-06:** LIT-492 proves that an undocumented dashboard-endpoint claim was posted. The endpoint's stable contract and account behavior were not verified. No credentials were requested.
- **GEM-CL-CAP-03/41:** no comparative evidence establishes the registry/API superlatives, statistical independence, freshness superiority or ecosystem-wide completeness.
- **GEM-CL-CAP-54/57/58/61/70/78/79:** resolver layers, precedence, optimistic execution, override order, automatic repair, thought storage and five-year durability are untested proposals or policy choices. Sources provide examples, not DMW validation.
- **GEM-CL-CAP-11/59:** no experiment establishes universal empty-schema rejection, cheap-probe reliability or substantive image understanding from a successful tiny-image request. No probe was run.
- Exact current availability of every illustrative model ID on every named academic, local or cloud endpoint was not verified. Public GWDG catalog entries, a third-party directory snapshot, aliases and one application's defaults are not interchangeable. Differences do not establish that an older model name was invented.
- Historical revision identity cannot be reconstructed from a moving main/latest URL alone. The current map sizes were measured, but the report's exact earlier byte snapshots were not supplied.
- The proposed schema has no verified deployed publisher or implementation. Its syntax is valid, while completion, source completeness, hash exclusions and temporal identity remain unspecified.

### Failed discovery paths and recoveries

These were research attempts, not extra claimed publications:

- <https://docs.vllm.ai/en/latest/serving/openai_compatible_server/> returned a redirect-only HTML page. Its linked destination <https://docs.vllm.ai/en/latest/serving/online_serving/> was opened and read.
- <https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/entrypoints/openai/protocol.py> returned 404. The models/protocol.py path returned 200 but defined path types, not ModelCard. The repository tree located the verified serve/engine/protocol.py source in LIT-539.
- <https://agentclientprotocol.com/rfds/streamable-http> and <https://agentclientprotocol.com/rfds/transport> returned 404. The repository tree located streamable-http-websocket-transport.mdx, opened in LIT-547. The correct proposal is real and Active; failed guessed paths are not evidence of invention.
- <https://developers.openai.com/api/docs/guides/web-search> returned 404. The Models reference, reasoning/structured guides and working Responses migration guide provide the bounded claims actually made here. No unavailable page was treated as read.
- <https://ai.google.dev/api/caching#FunctionDeclaration> returned a reachable caching page but did not supply the sought parameterless-function evidence in the inspected text. HTTP 200 was not counted as verification of that claim.

**Suspected invention flags:** none asserted for an identified publication or repository. Sixty-seven cited identities were verified; the remaining forum source is blocked, which is insufficient evidence of fabrication. The schema URI is explicitly a proposal. Several claimed universal features are unsupported or contradicted, including identical OpenAI wire parameters, universal vLLM wrapper flags and mandatory XML repair. These are claim errors, not proof that a named source was invented.

## Differences from the earlier report and audit

The earlier audit's main direction survives: source-tagged facts, opaque provider IDs, explicit unknowns, account/operation scope, selective user-started probes and recorded selection evidence. This report adds many secondary examples but also strengthens several claims beyond their evidence.

1. **Mandatory baseline and registry daemon:** the earlier audit treated registries as optional enrichment. The new report requires a shipped catalog and background synchronization. That directly differs from CAP-1 and ADR-0017, and the cited Pi package includes hardcoded fallbacks and zero-cost defaults that DMW should not copy.
2. **Unknown gate and probing:** the earlier audit preserves DMW's strict unknown policy. The new report runs optimistically or launches micro-probes automatically. Its HTTP classification and once-per-ID ledger are not reliability evidence.
3. **Canonical identity:** explicit canonical/provider separation was well supported earlier. The new prefix/date/quantization stripping proposal contradicts that evidence and loses version distinctions.
4. **Provider semantics:** new checked examples expose client-specific omissions, wrapper flags, /model/info rather than /models fields, and operation-specific request parameters. These are material corrections beyond the original registry comparison.
5. **ACP capability evidence:** the current schema supplies optional context size directly in usage_update. A model ID is not required. Registry automation, terminal-auth stabilization and distinct remote transports are now resolved to exact primary records. None authorizes session-opening health checks or automatic login.
6. **Incident and bug histories:** the cost-map incident did not block inference. The linked Hermes issue is closed as fixed, with later similar reports. The new report exaggerates both into universal current failures.
7. **Provenance proposal:** a capability snapshot remains useful. The new single-manifest design leaves self-hashing and timestamp identity undefined, accepts sparse empty structures, and overclaims causal explanation. The earlier audit already distinguished immutable recorded assumptions from repeatable remote behavior.
8. **Protocol revision:** the earlier audit explicitly corrected MCP revision mixing. The new report does not name a precise MCP revision for every generic handshake statement. Keep DMW's 2025-11-25 contract; current 2026-07-28 comparison evidence does not approve an upgrade.

## Report conclusions and DMW comparison notes

The report recommends a five-layer capability resolver: bundled metadata, registry refresh, native introspection, tiny probes and user/project overrides. It proposes a hashed manifest and adapters for reasoning, tools and structured output. Its strongest evidence supports heterogeneous provider metadata, separate model/deployment identities, defensive registry ingestion and recorded provenance. Its rigid layer policy, normalization heuristics, automatic behavior and longevity promises are advice without DMW validation.

Comparison baseline, read for this audit: [Johannes intent](../../../sources/johannes-intent-2026-10-20.md), [capabilities](../../../components/capabilities.md), [processes](../../../components/processes.md), [vector search](../../../components/vector-search.md), [threads](../../../components/threads.md), [connector](../../../components/connector.md), [MCP endpoint](../../../components/mcp-endpoint.md), and [content](../../../components/content.md). Related decisions: [ADR-0007](../../../adr/0007-thread-log-and-agent-sessions.md), [ADR-0008](../../../adr/0008-steps-and-workflows-as-pinned-definitions.md), [ADR-0015](../../../adr/0015-tools-run-on-the-hosts-connector.md), [ADR-0016](../../../adr/0016-skills-as-versioned-agent-skills.md), [ADR-0017](../../../adr/0017-capabilities-as-discovered-facts.md), [ADR-0018](../../../adr/0018-curated-artifacts-and-local-derived-data.md). ADR-0007 is accepted in the supplied repository. The other listed ADRs remain proposed. Their future-labelled dates are repository statements, not independently verified future events.

Johannes wants the v1 embedding flow first, no hardcoded model facts, local execution where possible and a flexible provider boundary. The current proposed tool runtime is reviewed Node code under connector limits. It is explicitly not an OS sandbox. Stronger isolation and unreviewed execution remain separate proposals. The canonical Thread log and recorded outputs stay authoritative; caches, remote sessions and metadata feeds do not replace them. This audit makes no specification change or acceptance decision.

### Advisory recommendations

- **GEM-REC-CAP-01 — MVP order. Design differs (how).** The report prioritizes registries, cloud adapters and new probes. Johannes asks for the existing embedding flow first. **Suggestion:** Keep v1 sentence-transformers, preprocessing, checkpoint/dimension facts and recorded hits as the first working path; add discovery needed by that workflow before expanding providers. Evidence/comparison: V-3–V-6; P-2/P-6; Johannes intent; earlier REC-CAP-19–20.

- **GEM-REC-CAP-02 — Shipped baseline. Design differs (how).** CAP-1 and ADR-0017 remove shipped model tables; the report makes a bundled table mandatory. **Suggestion:** Retain evidence-only discovery and reviewed overrides; discuss optional revisioned registry enrichment separately, without adopting plugin fallback constants. Evidence/comparison: CAP-1; ADR-0017; GEM-CL-CAP-15/54/55.

- **GEM-REC-CAP-03 — Refresh and offline behavior. New idea not yet covered in full.** P-15's immutable caches do not define mutable external-catalog freshness. **Suggestion:** If optional feeds are approved later, cache locally, refresh under explicit network policy, validate before atomic replacement, preserve last-known-good data and show age/fallback state. Evidence/comparison: P-15; LIT-104/105/496/525; GEM-CL-CAP-44–46.

- **GEM-REC-CAP-04 — Catalog shrinkage. New idea not yet covered.** The report proposes rejecting sudden count drops as monotonic sanity. **Suggestion:** Treat count drops as a review/diagnostic signal rather than proof of corrupt data; real retirements and filter changes can legitimately shrink a catalog. Evidence/comparison: CAP-2; LIT-094/107; GEM-CL-CAP-8/49.

- **GEM-REC-CAP-05 — Identity joins. Agrees with the design.** CAP-3 rejects cross-provider assumptions; the report later strips prefixes, dates and quantization. **Suggestion:** Preserve exact provider/model/deployment IDs; use explicit revisioned canonical relationships for optional enrichment and leave unmatched identities unknown. Evidence/comparison: CAP-3; LIT-101/489; GEM-CL-CAP-47/56.

- **GEM-REC-CAP-06 — Scope and invalidation. Design differs (how).** The report's probe key and CAP's host-only subject omit operational boundaries. **Suggestion:** Consider opaque account/project/workspace, endpoint base path, API revision, operation, adapter and runtime/parser configuration in evidence identity and refresh rules; never put secrets or credential hashes into it. Evidence/comparison: CAP-2–3; CN-4/9; GEM-CL-CAP-60.

- **GEM-REC-CAP-07 — Inventories and lifecycle. Design differs (how).** Fresh missing IDs are not meaningful if pagination, lifecycle or modality filters hide them. **Suggestion:** Record completeness/filter scope, finish pagination and distinguish retired from merely absent or inaccessible before changing availability. Evidence/comparison: CAP-2; LIT-094/096/107/508; GEM-CL-CAP-8/23/49.

- **GEM-REC-CAP-08 — Discovery versus execution. Agrees with the design, with a precision gap.** Shape adapters belong in the connector, but CAP-2's universal GET /models and CN-6's chat execution do not cover all native operations. **Suggestion:** Configure discovery method/path/headers separately from executable request contracts; keep centralized matching on the server. Evidence/comparison: CAP-2; CN-4–6; LIT-090/094/096/098/551.

- **GEM-REC-CAP-09 — Unknowns and defaults. Agrees with the design, with a report correction.** Unknown model facts remain unknown; a negotiated protocol can define an omission default. **Suggestion:** Preserve explicit source-defined defaults in versioned adapters and keep indeterminate separate from negative evidence. Evidence/comparison: CAP-1–3; GEM-CL-CAP-10/30/53.

- **GEM-REC-CAP-10 — Required capability gate. Design differs (how).** The report runs optimistically or probes automatically; CAP-3 blocks required unknowns and P-15 E-6 requires explicit probes. **Suggestion:** Retain the strict gate and user-started synthetic probes or recorded overrides; do not add automatic paid calls, fallback providers or assumption bypass. Evidence/comparison: CAP-1/CAP-3; T-4; GEM-CL-CAP-58.

- **GEM-REC-CAP-11 — Probe evidence. Agrees with the design, with tighter evidence semantics.** One accepted call, generic error or successful tiny PNG does not establish the general feature. **Suggestion:** Record operation, fixture/schema, settings, account scope, parser version, response classification and expiry; ambiguous/ignored-input results stay unknown and changed deployments can be re-probed explicitly. Evidence/comparison: CAP-1; CN-6; GEM-CL-CAP-59/60.

- **GEM-REC-CAP-12 — Limits. New idea not yet covered in full.** The report conflates architecture maxima, configured sequence capacity and active allocation. **Suggestion:** Keep input/output/combined/configured/observed limits separate; do not treat Ollama show defaults or nullable vLLM max_model_len as physical-memory certification. Evidence/comparison: CAP vocabulary; V-4; LIT-099/539; GEM-CL-CAP-14/17.

- **GEM-REC-CAP-13 — Reasoning adapters. Design differs (how).** One generic effort enum cannot preserve model- and operation-specific controls. **Suggestion:** Expose real advertised choices and semantic distinctions; map Responses reasoning.effort, Chat reasoning_effort and provider controls through explicit versioned request adapters, without invented proportional equivalence. Evidence/comparison: CAP-5; CN-5–6; LIT-092/542/545/551.

- **GEM-REC-CAP-14 — Reasoning records. Design differs (how).** The report proposes storing thought traces; CN-5 drops agent_thought_chunk. **Suggestion:** Keep the current logging rule; record selected controls, usage and final output provenance, and bring any new thought-artifact policy to Johannes separately. Evidence/comparison: CN-5/CN-13; T-4/T-16; GEM-CL-CAP-78.

- **GEM-REC-CAP-15 — Parsers. New idea not yet covered.** The report automatically repairs leaked XML based on a supposedly permanent bug. **Suggestion:** Use a tested, versioned adapter only for a confirmed deployment; parse within limits, preserve raw/derived evidence as allowed, validate tool identity/arguments and enforce the normal authorization boundary before execution. Evidence/comparison: CN-6–8; LIT-540; GEM-CL-CAP-20/70.

- **GEM-REC-CAP-16 — Structured output. Agrees with the design, with richer distinctions.** A validated result is different from native constrained generation, JSON syntax or a forced tool. **Suggestion:** Use capability names only as precise as needed by actual steps; validate against the original schema and treat unsupported schema semantics, refusals and truncated outputs explicitly. Evidence/comparison: CAP-5; MCP output validation; GEM-CL-CAP-73–76.

- **GEM-REC-CAP-17 — ACP submit callback. Agrees with the design's existing output path.** The report proposes a new ephemeral submit MCP server, but DMW already has a scoped MCP output contract. **Suggestion:** Prefer the existing DMW submission/output validation path; if extended, pin the schema/version, bind the turn, define one successful completion and handle absent, duplicate and invalid submissions. Evidence/comparison: MCP endpoint Tools/Handling one tool call; T-4/T-6; GEM-CL-CAP-77.

- **GEM-REC-CAP-18 — Tools and skills. Agrees with the design.** Client functions, hosted tools, native skills and DMW skill delivery have different requirements. **Suggestion:** Retain separate capability facts and per-turn allowances; do not infer all tool support from server_tools, Toolbox hosting or /v1/skills alone. Evidence/comparison: P-8–P-10; ADR-0016; GEM-CL-CAP-25/26/71/72.

- **GEM-REC-CAP-19 — Runtime isolation. Agrees with the current reviewed runtime; stronger isolation remains a separate proposal.** An ACP agent or MCP stdio subprocess is not inherently an OS sandbox; a registry listing grants no local execution authority. **Suggestion:** Keep reviewed Node tools and existing permission profiles for the current design; assess stronger OS/WASM isolation separately before unreviewed parser/helper/tool execution. Evidence/comparison: P-5/P-6; CN-8; ADR-0015; [earlier sandbox audit](../agent-skills-mcp-and-sandboxing.md).

- **GEM-REC-CAP-20 — Protocol revisions and session inspection. Agrees with the design.** ACP v1, unstable/v2 work, remote proposals and different MCP revisions must remain distinct. **Suggestion:** Pin wire/schema expectations, keep passive initialize-only checks, use session-provided controls opportunistically and consume usage_update.size when offered without a model-name inference. Evidence/comparison: CN-4–5; P-15 E-6; MCP 2025-11-25; GEM-CL-CAP-28–38.

- **GEM-REC-CAP-21 — Agent installation and login. Agrees with the design.** Registry distributions and terminal auth describe options, not automatic installation or credential migration. **Suggestion:** Keep connector-owned configured invocations and dedicated profiles; use the agent's login only on explicit request, and do not copy credential files or require a long-lived token because of another application's refresh bug. Evidence/comparison: CN-3/CN-9; LIT-521/522/523/548.

- **GEM-REC-CAP-22 — Overrides. Agrees with the design.** The report's sample files and environment precedence are not DMW's reviewed project-data contract. **Suggestion:** Keep host overrides explicit and project overrides versioned/reviewed through CAP-4, record the used version and surface competing evidence. Evidence/comparison: CAP-3–4; ADR-0017; GEM-CL-CAP-61.

- **GEM-REC-CAP-23 — Prices. New idea not yet covered in full.** The proposed fixed USD token schema loses meters and confuses local/academic inference with verified zero billing. **Suggestion:** If estimates are added, retain route, unit, currency, conditions and meter type, preserve unknown rates and distinguish token charges from subscription equivalents and local resource costs. Evidence/comparison: T-12; LIT-103/107/498/510; GEM-CL-CAP-52/80/81.

- **GEM-REC-CAP-24 — Selection evidence and hash design. New idea not yet covered in full.** The report adds useful decision evidence but leaves self-hashing, timestamps and identity undefined. **Suggestion:** Consider an immutable evidence envelope attached by reference to the canonical Thread log, with source/adapter/policy revisions and the per-requirement match; specify hash exclusions and separate semantic identity from collection time. Evidence/comparison: T-4/T-5; D-2/D-4; ADR-0007/0008/0018; GEM-CL-CAP-62–65.

- **GEM-REC-CAP-25 — Guarantees and implementation scope. Agrees with the design's extensibility goal; report predictions remain untested.** A preserved manifest explains a recorded choice but cannot prove causes or repeat opaque remote behavior for five years. **Suggestion:** Stage changes against the real v1 workflow and fictional recorded fixtures; retain measured outcomes and limitations, and keep all research proposals advisory until Johannes accepts a design change. Evidence/comparison: Johannes intent; ADR-0007/0017; GEM-CL-CAP-63/79.

### Concise synthesis handoff

Carry forward the verified provider-contract differences, explicit canonical relationships, nullable metadata and complete/filtered inventory distinctions. Reuse LIT-090/094/096/098/100/101/103/105/107/109/110/113/120 where identical; the new records preserve each secondary source and independently assess its claims.

The material new implications are: ACP can report context size without a model ID; registry refresh has concrete provenance and failure scopes; native cloud/local inventory shapes differ; academic hosting metadata is not general tool capability; and schema/hash design needs an explicit envelope. Reject automatic model-ID stripping, HTTP-only capability classification, permanent-bug workarounds and inference-outage framing as stated. Keep optional registry work behind the v1 sentence-transformers workflow and current reviewed connector boundaries.

Do not integrate the proposed schema or source ladder automatically. Present GEM-REC-CAP-01–25 as advice to Johannes. The only authored artifact from this task is this audit. No downloaded corpus, container, build output or scratch file was created; reclaimed disposable space is 0 bytes.

