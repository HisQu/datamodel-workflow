# Provider capability APIs and registries

## Scope, method and audit counts

Reviewed [the complete capability-discovery report](../2026-10-20-gpt6-pro/capability-discovery.md). This file checks its named substantive sources and separates evidence from proposals. It changes no report, specification or decision. Source IDs LIT-090–LIT-113 are reserved here. LIT-114–LIT-119 are unused.

**Checked date: 2026-10-19.** The clock returned 2026-10-19 10:38:22 UTC; the local clock returned 2026-10-19 12:38:28 +02:00, Europe/Berlin. The report directory and Johannes source document are labelled 2026-10-20. Those labels do not establish that future events were verified. Repository statements are compared as supplied, including documents dated tomorrow. A later publication or deployment is not assumed.

Each cited URL below was opened and its relevant contents read. Search snippets were used to find pages, not as final evidence. Some pages required a corrected URL or direct HTTP retrieval. No authenticated provider request, inference, private account inspection, secret access or benchmark was performed. Corporate authors are given where pages name no individual author. “Undated living documentation” means no reliable publication date was established; its retrieval date is the checked date. API versions are distinct from documentation publication dates. No DOI applies to these software documents except the supplementary RFC identifier given below.

The original report contains citation-tool tokens without a bibliography. These are not working citations. The entries below resolve the named sources independently. They do not claim to recover the exact original URLs behind those tokens. Closely related official pages are explicitly grouped as clusters. The source inventory covers OpenAI, Anthropic, Gemini, Ollama, GWDG/KISSKI/Academic Cloud, Models.dev, LiteLLM, OpenRouter, ACP and MCP. RFC 8785 is a supplementary check on the proposed hashing design.

**Counting rule:** each source entry has one attributed claim bundle, C-090–C-113, and one overall support verdict. Bundles can contain several closely related fields. Six separate report-wide claims, C-CAP-01–C-CAP-06, cover unverified comparisons and predictions. These units do not overlap for counting. Individual affirmative facts inside a partly supported bundle are explained but not counted again.

| Inventory | Total | Identity and at least one working evidence URL verified | Unresolved identity | Yes | Partly | No | Not verifiable |
|---|---:|---:|---:|---:|---:|---:|---:|
| Source entries / their attributed bundles | 24 | 24 | 0 | 16 | 7 | 1 | 0 |
| Additional report-wide claim units | 6 | n/a | n/a | 0 | 0 | 0 | 6 |
| All claim units | 30 | n/a | n/a | 16 | 7 | 1 | 6 |

“Yes” supports the stated bounded claim, not every recommendation made with it. “Partly” identifies a qualification or an unsupported extension. “No” identifies conflicting primary evidence. “Not verifiable” means evidence does not settle the claim; it does not mean false. Working documentation URLs do not prove that a real DMW account can call a model.

## Verified source entries

### LIT-090 — OpenAI model inventory and retirement metadata

**Citation:** OpenAI. *List models*; *Deprecations*. OpenAI API Reference / OpenAI API documentation. Undated living documentation, retrieved 2026-10-19. REST API `/v1/models`; no publication year asserted.

**Opened URLs:** [List models](https://developers.openai.com/api/reference/resources/models/methods/list); [Deprecations](https://developers.openai.com/api/docs/deprecations).

**Summary:** The list resource documents model identity, creation time, object type, owner and optional `shutdown_date`. It does not expose the capability matrix discussed in the report. The retirement page explicitly recommends the field for programmatic monitoring. Its absence or null value means no announced shutdown date, rather than a promise of indefinite availability. The evidence is the documented contract, not a live account response.

**C-090, attributed report claims:** In “OpenAI: `/models` ist absichtlich nur ein Inventar”, `id`, `created`, `object`, `owned_by` and `shutdown_date` are available; context, modalities, reasoning, tools, structured output and prices are absent from this list schema. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** Calling the inventory proof of successful inference would go beyond this evidence; account constraints are covered by LIT-093.

### LIT-091 — OpenAI model catalogue

**Citation:** OpenAI. *Models*; *GPT-6.1 Sol Model*. OpenAI API documentation. Undated living documentation, retrieved 2026-10-19. No versioned catalogue release established.

**Opened URLs:** [Model catalogue](https://developers.openai.com/api/docs/models); [Model detail page](https://developers.openai.com/api/docs/models/gpt-6.1-sol).

**Summary:** A separate model page publishes context and output limits, pricing, modalities, endpoints and feature information. This establishes that model metadata exists outside the inventory API. It does not establish a stable machine-readable catalogue API. Numerical example values were read to verify the page structure; they should not become shipped DMW model constants.

**C-091, attributed report claims:** The opening comparison and OpenAI subsection say that the separate catalogue contains limits, features and pricing missing from `/models`. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** No particular model is recommended here.

### LIT-092 — OpenAI reasoning and structured-output semantics

**Citation:** OpenAI. *Reasoning models*; *Structured model outputs*. OpenAI API documentation. Undated living documentation, retrieved 2026-10-19. Responses and Chat Completions are separate API operations.

**Opened URLs:** [Reasoning models](https://developers.openai.com/api/docs/guides/reasoning); [Structured model outputs](https://developers.openai.com/api/docs/guides/structured-outputs).

**Summary:** Reasoning effort and its defaults depend on the model and API surface. Structured Outputs and JSON mode have different guarantees: schema adherence versus JSON syntax, with documented exceptions and restrictions. These distinctions support preserving mechanism and operation in evidence. They do not permit inferring support from fluent output, a model-name prefix or a single valid JSON response.

**C-092, attributed report claims:** “Einheitliche Semantik” separates reasoning availability, control and returned representation, and separates JSON syntax, schema enforcement and tool-argument schemas. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** These docs support the distinctions; the report’s proposed universal hierarchy remains a DMW design proposal.

### LIT-093 — OpenAI account and quota constraints

**Citation:** OpenAI. *Rate limits*. OpenAI API documentation. Undated living documentation, retrieved 2026-10-19.

**Opened URL:** [Rate limits](https://developers.openai.com/api/docs/guides/rate-limits).

**Summary:** Limits are scoped to organizations and projects and vary by model and usage tier. A listing cannot establish remaining quota or successful execution of a later request. This is primary support for keeping operational access distinct from catalogue membership. It does not justify reading a user's administrative account during discovery research.

**C-093, attributed report claims:** “Cache als Evidence Store” says account scopes must be separated because availability and usable features can depend on the account. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** Extending the cache key to project and operation is a DMW inference.

### LIT-094 — Anthropic Models API

**Citation:** Anthropic. *List Models*. Claude API Reference. Undated living documentation, retrieved 2026-10-19. REST `/v1/models`; API version is supplied through `anthropic-version`.

**Opened URL:** [List Models](https://platform.claude.com/docs/en/api/models/list).

**Summary:** The schema includes lifecycle dates, model line, input/output limits and a nullable capability object. Known capability keys are present when that object is provided. It distinguishes thinking, effort, image/PDF input, structured outputs and server tools. The line field explicitly forbids deriving the line from the ID. Pagination, workspace selection and lifecycle filtering matter. Deprecated models may remain callable only for organizations with existing access; retired entries require an explicit lifecycle filter.

**C-094, attributed report claims:** The Anthropic subsection lists these fields, thinking types and effort controls, calls known capability keys complete, and calls Anthropic the best native example. **Support: partly. Identity/URL: verified. Checked: 2026-10-19.** The documented fields are supported. The report omits the nullable parent and lifecycle/account qualifications. “Best” is an unevaluated comparison. A `server_tools` flag does not itself establish arbitrary client-defined tool support.

### LIT-095 — Anthropic organization and workspace limits

**Citation:** Anthropic. *Rate limits*. Claude API documentation. Undated living documentation, retrieved 2026-10-19.

**Opened URL:** [Rate limits](https://platform.claude.com/docs/en/api/rate-limits).

**Summary:** Organization and workspace limits are separately relevant. The page exposes ways to inspect current limits and identifies workspace response metadata. This supports retaining the account/workspace scope and treating rate-limit failure as an operational constraint. A rate-limit error is not evidence that a model lacks tools or images.

**C-095, attributed report claims:** The proposed `deployment.account_scope_hash` and per-account cache separation reflect real account-specific constraints. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** The suggested hash field is an implementation proposal, not an Anthropic requirement.

### LIT-096 — Gemini model resources

**Citation:** Google. *Models*. Gemini API reference, Google AI for Developers. Page states last updated 2026-09-23 UTC; retrieved 2026-10-19. REST `v1beta` model list/get resources.

**Opened URL:** [Models](https://ai.google.dev/api/models).

**Summary:** The resource documents base identity, version, input/output token limits, supported generation methods, thinking support and sampling metadata. It is paginated. It does not provide the full modality, tool, schema-enforcement and pricing matrix proposed in the report. An omitted `topK` has documented parameter semantics, illustrating why adapters must read individual field contracts.

**C-096, attributed report claims:** The Gemini comparison lists `name`, `baseModelId`, `version`, `inputTokenLimit`, `outputTokenLimit`, `supportedGenerationMethods`, `thinking` and sampling information, while noting remaining gaps. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** These are input/output maxima, not proof of a universally additive combined context window.

### LIT-097 — Gemini project quotas

**Citation:** Google. *Rate limits*. Gemini API documentation, Google AI for Developers. Undated living documentation for this audit, retrieved 2026-10-19.

**Opened URL:** [Rate limits](https://ai.google.dev/gemini-api/docs/rate-limits).

**Summary:** Quotas apply per project rather than per API key. Several dimensions and usage tiers affect execution. Two keys for the same project must not be assumed to provide independent capacity. Conversely, one catalogue record is not evidence of all project entitlements or remaining capacity.

**C-097, attributed report claims:** Availability and practical constraints need an account/tenant scope, rather than just a model name. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** A local opaque scope identifier should describe the actual quota boundary without containing a credential.

### LIT-098 — Ollama inventory and model details

**Citation:** Ollama contributors. *List models*; *Show model details*. Ollama API documentation. Undated living documentation, retrieved 2026-10-19. `GET /api/tags`; `POST /api/show`.

**Opened URLs:** [List models](https://docs.ollama.com/api/tags); [Show model details](https://docs.ollama.com/api-reference/show-model-details). The latter was found through the opened [official documentation index](https://docs.ollama.com/llms.txt).

**Summary:** Tags supplies artifact and model details such as digest, size and quantization. Show supplies capabilities, parameters and architecture-specific metadata. Current show documentation additionally exposes thinking controls and renderer/parser metadata. A model's architecture context maximum is distinguishable from its configured context. These are local deployment observations, not globally transferable facts about every installation with the same name.

**C-098, attributed report claims:** The Ollama subsection says tags and show provide complementary discovery information, including `<architecture>.context_length` and a `capabilities` array. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** The originally attempted documentation path `/api/show` failed; the REST endpoint itself is still `/api/show`.

### LIT-099 — Ollama effective context

**Citation:** Ollama contributors. *Context length*. Ollama documentation. Undated living documentation, retrieved 2026-10-19.

**Opened URL:** [Context length](https://docs.ollama.com/context-length).

**Summary:** Runtime context allocation is configurable and depends on available memory and settings. Running-model inspection can show the allocated context. Thus architecture metadata alone cannot certify the request capacity of the deployed runtime. This supports keeping declared maxima, configured capacity and observations separate.

**C-099, attributed report claims:** Two installations of the same nominal model can have different practical limits due to local deployment configuration. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** No local Ollama instance was contacted.

### LIT-100 — GWDG/KISSKI SAIA and Academic Cloud

**Citation:** Gesellschaft für wissenschaftliche Datenverarbeitung mbH Göttingen (GWDG). *SAIA (API Management)*; *Available Models*; *Commercial Models*. Documentation for HPC. Undated living documentation, retrieved 2026-10-19. OpenAI-compatible v1 service and separately provisioned commercial access paths.

**Opened URLs:** [SAIA API](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html); [Available models](https://docs.hpc.gwdg.de/services/ai-services/chat-ai/models/index.html); [Commercial access](https://docs.hpc.gwdg.de/services/ai-services/commercial-models/index.html).

**Summary:** GWDG documents compatibility, model and embedding endpoints, and a changing public model catalogue with context and feature descriptions. It distinguishes access routes: SAIA chat-completion APIs are not the separately provisioned Responses API path. Identity, institutional permissions and quotas affect usable access. Public tables therefore do not certify a particular credential's usable model set or rich `/models` capabilities.

**C-100, attributed report claims:** The KISSKI subsection says OpenAI-compatible endpoints plus separate model documentation are available, and recommends `/models` as credential-specific availability evidence. **Support: partly. Identity/URL: verified. Checked: 2026-10-19.** Compatibility and separate metadata are supported. A guarantee that every returned model is callable by that key was not established. The present table describes features in columns/prose; its exact old modality-table layout was not recovered. Do not equate institution-hosted service with local execution on the PC.

### LIT-101 — Models.dev canonical and provider records

**Citation:** Models.dev contributors, hosted by Anomaly. *Models.dev: An open-source database of AI models*, README. GitHub repository `anomalyco/models.dev`, `dev` branch. Undated living repository documentation, retrieved 2026-10-19.

**Opened URLs:** [Repository and README](https://github.com/anomalyco/models.dev); [Raw README](https://raw.githubusercontent.com/anomalyco/models.dev/dev/README.md).

**Summary:** Community-maintained TOML records distinguish canonical models from provider deployments. Provider records can inherit through `base_model`, override fields and expose `canonical_model_id` in generated output. Fields include features, modalities, limits and costs. Separate model-only and combined catalogues are documented. The documentation establishes explicit relationships; it does not certify their correctness for every deployment or account.

**C-101, attributed report claims:** “Externe Registries” and “Opaque IDs” describe canonical/provider separation, field overrides and explicit canonical IDs instead of name guessing. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** The recommendation to rank this registry first is evaluated separately in C-CAP-02.

### LIT-102 — Models.dev licence and deployment workflow

**Citation:** Models.dev contributors. *LICENSE*; *Deploy* workflow. GitHub `anomalyco/models.dev`, `dev` branch. Licence copyright 2025 models.dev; workflow undated, retrieved 2026-10-19.

**Opened URLs:** [Licence](https://raw.githubusercontent.com/anomalyco/models.dev/dev/LICENSE); [Deployment workflow](https://raw.githubusercontent.com/anomalyco/models.dev/dev/.github/workflows/deploy.yml).

**Summary:** The repository licence is MIT. The inspected workflow is triggered by pushes to `dev` and manual dispatch, subject to its repository condition. This explains the publication mechanism. It does not promise that every change is correct, published immediately or served with a freshness SLA.

**C-102, attributed report claims:** The registry comparison says Models.dev is MIT-licensed and its deployment workflow runs on pushes to its development branch. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** These moving branch URLs are retrieval evidence, not pinned historical snapshots.

### LIT-103 — LiteLLM model cost and capability map

**Citation:** Berri AI and LiteLLM contributors. *model_prices_and_context_window.json*, including `sample_spec`. GitHub `BerriAI/litellm`, `main` branch. Undated living data file, retrieved 2026-10-19.

**Opened URLs:** [Repository file](https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json); [Raw map](https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json).

**Summary:** The sample specification documents input/output limits, several billing meters, regions and support flags for reasoning, vision, audio, function calls, parallel calls, response schemas, caching and web search. Legacy `max_tokens` has fallback semantics and is not an unambiguous combined context limit. `sample_spec` itself is not a real model entry. Not every model row contains every field.

**C-103, attributed report claims:** The LiteLLM subsection lists a broad feature and pricing matrix beyond simple input/output prices. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** Schema breadth does not establish row completeness or accuracy.

### LIT-104 — LiteLLM loading, provenance and licence

**Citation:** Berri AI and LiteLLM contributors. *get_model_cost_map.py*; *LICENSE*. GitHub `BerriAI/litellm`, `main` branch. Undated living source, retrieved 2026-10-19; licence copyright 2023 Berri AI.

**Opened URLs:** [Loader source](https://raw.githubusercontent.com/BerriAI/litellm/main/litellm/litellm_core_utils/get_model_cost_map.py); [Licence](https://raw.githubusercontent.com/BerriAI/litellm/main/LICENSE).

**Summary:** Current source supports remote and bundled maps, validation, fallback and provenance including source revision and ETag. It also names local-only settings and CLI paths using bundled data. The licence excludes the enterprise directory from the general MIT grant. The top-level map is outside that exception. This is evidence from current moving source, not a claim that all released LiteLLM versions behave alike.

**C-104, attributed report claims:** The registry comparison says LiteLLM loads GitHub `main` with a local fallback, calls its repository MIT-licensed and proposes it as an independent second feed. **Support: partly. Identity/URL: verified. Checked: 2026-10-19.** Loading is configuration/version-dependent; the blanket licence statement needs its directory exception. Independence of the data from other registries was not measured.

### LIT-105 — LiteLLM cost-map incident

**Citation:** Ishaan Jaffer. *Incident Report: Invalid model cost map on main*. LiteLLM Engineering Blog. Published 2026-02-10; incident 2026-01-27; retrieved 2026-10-19.

**Opened URL:** [Incident report](https://docs.litellm.ai/blog/model-cost-map-incident).

**Summary:** A malformed JSON change caused fallback to a stale bundled map for about twenty minutes. Newer models could lose cost tracking while inference continued. The author reports added validation, fallback warnings, integrity checks and resilience tests. This verifies the incident as a first-party account. It is evidence of pricing-data failure, not a measured incident in DMW's capability matching.

**C-105, attributed report claims:** The report describes a January 2026 invalid-map incident, stale fallback, missing newer-model costs, approximate duration and remediation. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** The report's stronger architectural lesson is an inference, not an experimental result.

### LIT-106 — LiteLLM native schema support versus validation

**Citation:** LiteLLM contributors / Berri AI. *Structured Outputs (JSON Mode)*. LiteLLM documentation. Undated living documentation, retrieved 2026-10-19.

**Opened URL:** [Structured outputs](https://docs.litellm.ai/docs/completion/json_mode).

**Summary:** The documentation distinguishes models accepting native JSON Schema from optional client-side validation through `enable_json_schema_validation`. Validation can detect a failure after generation; it does not turn the model into a constrained decoder. This is a direct basis for retaining the mechanism instead of collapsing every schema feature into one flag.

**C-106, attributed report claims:** The structured-output and probe subsections say native schema support and post-generation validation are different, and one conforming response cannot prove a generation guarantee. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** The latter conclusion is a logical inference from those mechanisms.

### LIT-107 — OpenRouter model catalogue and conditional pricing

**Citation:** OpenRouter. *Models*. OpenRouter documentation. Undated living documentation, retrieved 2026-10-19. `/api/v1/models` catalogue contract.

**Opened URL:** [Models and API schema](https://openrouter.ai/docs/guides/overview/models).

**Summary:** The catalogue exposes architecture, parameter support, pricing and top-provider limits. It documents a shared input/output context budget, conditional pricing overrides and skipping unrecognized condition fields. The catalogue is edge-cached. Current defaults return text-output models; discovering embeddings and other output types requires the corresponding modality or `all`. Optional pagination also changes completeness. These are broker records, not intrinsic facts about all hosts.

**C-107, attributed report claims:** The report describes `supported_parameters`, provider-specific context/output limits and extensible pricing conditions, and recommends treating OpenRouter as endpoint/broker evidence. **Support: partly. Identity/URL: verified. Checked: 2026-10-19.** The fields and scope are supported. The default listing is not a complete all-modality inventory. “Live” needs qualification because the schema is cached. No general open licence for the Models API dataset was established; free access is not itself such a licence.

### LIT-108 — OpenRouter routing and user-filtered discovery

**Citation:** OpenRouter. *Provider Routing*; *Models* SDK reference; *Endpoints* SDK reference. OpenRouter documentation. Undated living documentation, retrieved 2026-10-19.

**Opened URLs:** [Provider routing](https://openrouter.ai/docs/guides/routing/provider-selection); [Models SDK reference](https://openrouter.ai/docs/client-sdks/typescript/sdks/models/README.md); [Endpoints SDK reference](https://openrouter.ai/docs/client-sdks/typescript/sdks/endpoints/README.md). SDK Markdown pages were successfully read by direct HTTP after the browser fetch failed.

**Summary:** Routing can select among providers with different parameter support. The routing guide says unsupported parameters can be ignored unless strict parameter requirements apply. The SDK documents `listForUser`, filtered by preferences, privacy settings, guardrails and regional hostname, plus endpoint listing for a model. These surfaces give more specific evidence than the global catalogue while still not guaranteeing a successful future request.

**C-108, attributed report claims:** The report says supported parameters describe the broker path and that account/region/endpoint scope matters. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** The user-filtered listing and `require_parameters` are concrete additions to the report's implementation advice.

### LIT-109 — ACP initialization and capability defaults

**Citation:** Agent Client Protocol contributors. *Initialization*. Agent Client Protocol specification, v1 living documentation, retrieved 2026-10-19. No independent publication date established.

**Opened URL:** [Initialization, v1](https://agentclientprotocol.com/protocol/v1/initialization).

**Summary:** Initialization advertises agent identity, prompt types and MCP transports, rather than a full base-model catalogue. It supports extension metadata. The specification explicitly defines omitted initialize-request capabilities as unsupported. SSE transport is marked deprecated. These protocol defaults are semantic evidence and must survive normalization; lack of generic model metadata has a different meaning.

**C-109, attributed report claims:** The ACP subsection correctly describes image/audio/embedded-context prompts and MCP transport reporting. The opening/schema sections also say an absent field must never mean false. **Support: partly. Identity/URL: verified. Checked: 2026-10-19.** The advertised features are supported. The unconditional absence rule conflicts with ACP's explicit unsupported default. Apply “unknown” where the source contract leaves a fact unspecified, not where that contract defines a default.

### LIT-110 — ACP session configuration

**Citation:** Agent Client Protocol contributors. *Session Config Options*. Agent Client Protocol specification, v1 living documentation, retrieved 2026-10-19. No independent publication date established.

**Opened URL:** [Session config options, v1](https://agentclientprotocol.com/protocol/v1/session-config-options).

**Summary:** Configuration options expose values, current selections and optional semantic categories such as `model`, `model_config` and `thought_level`. Categories are UX metadata; clients must handle unknown or missing categories and must not require categories for correctness. This can expose model choices or controls from a real session. It is not a universal certificate of the selected model's limits or reasoning implementation.

**C-110, attributed report claims:** The ACP and reasoning sections say these categories enable dynamic model and thought-level discovery, while not proving underlying model capacity. **Support: partly. Identity/URL: verified. Checked: 2026-10-19.** This is supported when the agent supplies the metadata. Treating category presence as a mandatory correctness contract would exceed the specification. No agent session was opened to obtain it.

### LIT-111 — MCP tool discovery, versioned

**Citation:** Model Context Protocol contributors. *Tools*; *Versioning and Compatibility*. Model Context Protocol specification, revision 2026-07-28, retrieved 2026-10-19.

**Opened URLs:** [Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools); [Versioning and compatibility](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning).

**Summary:** Tool listing supplies available external actions and JSON Schemas. It does not report the native function-calling ability of the model behind an agent. In this protocol revision discovery uses `server/discover` and per-request version/capability metadata; the initialize handshake has been removed. Earlier revisions have different lifecycle rules. DMW's supplied MCP component document explicitly uses 2025-11-25.

**C-111, attributed report claims:** The official comparison describes MCP discovery as “Initialize/Capabilities” while calling 2026-07-28 current elsewhere. **Support: no for that current-version discovery description. Identity/URL: verified. Checked: 2026-10-19.** `tools/list` and its schemas are real; combining the old handshake with the new revision is the error. This is not a request to upgrade DMW automatically.

### LIT-112 — MCP deprecations

**Citation:** Model Context Protocol contributors. *Key Changes*. Model Context Protocol specification, revision 2026-07-28, retrieved 2026-10-19.

**Opened URL:** [Key changes](https://modelcontextprotocol.io/specification/2026-07-28/changelog).

**Summary:** This revision deprecates Roots, Sampling and Logging and recommends direct LLM-provider integration instead of Sampling. It states that deprecated features remain functional during their deprecation window. It also documents the changed discovery lifecycle. Deprecation is not immediate removal, and it does not turn MCP into a provider model registry.

**C-112, attributed report claims:** The MCP subsection says the July 2026 revision deprecated those three features and recommends provider APIs for sampling use cases. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** DMW already excludes sampling from its MVP endpoint; the report does not establish a reason to change its pinned protocol.

### LIT-113 — Reproducible JSON hashing, supplementary evidence

**Citation:** Anders Rundgren; Bret Jordan; Samuel Erdtman. *JSON Canonicalization Scheme (JCS)*. RFC Editor, RFC 8785, Independent Submission, Informational, June 2020. DOI: `10.17487/RFC8785`. Retrieved 2026-10-19. This is not an Internet Standards Track specification.

**Opened URLs:** [RFC record and full document](https://www.rfc-editor.org/rfc/rfc8785); [Plain-text RFC](https://www.rfc-editor.org/rfc/rfc8785.txt).

**Summary:** JCS defines deterministic serialization for repeatable hashing, including constraints on JSON values, numbers and property ordering. It is useful evidence for specifying what “canonical JSON” means. It does not define capability snapshots, their lifecycle or two separate DMW digests. Equal hashes of resolved metadata also cannot guarantee equal provider behavior in a future run.

**C-113, attributed report claims:** “Reproduzierbare Resolution” proposes a semantic fingerprint and a separate evidence snapshot ID, both using canonical JSON and hashes. **Support: partly. Identity/URL: verified. Checked: 2026-10-19.** Canonicalization supports deterministic bytes; the exact two-hash architecture is an untested proposal. If adopted, use a structured versioned envelope rather than ambiguous string concatenation.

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

## Report conclusions and DMW comparison notes

The report argues for discovery adapters that know API shapes, an evidence store, explicit unknowns and overrides, scoped metadata, selective probes and recorded selection decisions. It recommends Models.dev and LiteLLM as enrichment and OpenRouter as broker evidence. It separates model, deployment, account, agent, tool and skill facts. This direction is well supported. Its exact schema, source ranking, implementation order and durability claims remain advice.

Comparison baseline: [Johannes's supplied intent](../../sources/johannes-intent-2026-10-20.md), [capabilities CAP-1–CAP-5](../../components/capabilities.md), [connector CN-4–CN-6](../../components/connector.md), [threads T-4–T-5](../../components/threads.md), [processes P-2, P-8–P-15](../../components/processes.md), [vector search V-3–V-6](../../components/vector-search.md), [content D-2](../../components/content.md), and [MCP endpoint](../../components/mcp-endpoint.md). Read alongside [ADR-0007](../../adr/0007-thread-log-and-agent-sessions.md), [ADR-0008](../../adr/0008-steps-and-workflows-as-pinned-definitions.md), [ADR-0015](../../adr/0015-tools-run-on-the-hosts-connector.md), [ADR-0016](../../adr/0016-skills-as-versioned-agent-skills.md), [ADR-0017](../../adr/0017-capabilities-as-discovered-facts.md) and [ADR-0018](../../adr/0018-curated-artifacts-and-local-derived-data.md). ADR-0007 is accepted; the inspected ADR-0008 and ADR-0015–0018 are proposed. This comparison does not accept them on Johannes's behalf.

### Recommendations for the synthesis writer

- **REC-CAP-01 — Data-driven discovery. Agrees with the design.** CAP-1–CAP-2 already require facts with sources, opaque model IDs and shape adapters. Suggestion: retain this foundation and use recorded provider fixtures; ship protocol mappings, not model-family facts. Evidence: LIT-090, LIT-094, LIT-096, LIT-101.
- **REC-CAP-02 — Adapter request contracts. Design differs (how).** CAP-2 says `GET {base_url}/models` always, while native Gemini, Ollama and Anthropic need different paths, headers, methods or versions; CN-6 currently executes OpenAI-compatible chat completions. Suggestion: configure discovery request shape and executable operation separately, so metadata discovery never implies that the route can run that native API. Evidence: LIT-094, LIT-096, LIT-098, LIT-100.
- **REC-CAP-03 — Account and endpoint identity. Design differs (how).** CAP subjects and cross-route reuse use route kind and base URL host; the report proposes richer account/region/operation scope. Suggestion: include base path, API version, deployment, account/project/workspace scope and operation in evidence/cache identity, using opaque local IDs and never credentials or credential hashes. Evidence: LIT-093, LIT-095, LIT-097, LIT-108.
- **REC-CAP-04 — Complete and authoritative inventories. Design differs (how).** CAP-2 treats a model missing from a fresh list as unavailable. Pagination, lifecycle filters, text-only defaults and broker account filtering make some lists incomplete for that purpose. Suggestion: distinguish successful complete inventory, filtered inventory, partial fetch and failure before removing models; distinguish listed from callable. Evidence: LIT-094, LIT-096, LIT-107–LIT-108.
- **REC-CAP-05 — Missing values and protocol defaults. Agrees with the design, with a report correction.** Unknown model facts must stay unknown, but ACP defines some omitted capabilities as unsupported and Gemini defines omitted-field behavior. Suggestion: let each versioned adapter apply documented defaults with evidence; never apply a blanket absent-to-false or absent-to-unknown conversion. Evidence: LIT-096, LIT-109.
- **REC-CAP-06 — Limits and local deployments. New idea not yet covered in full.** CAP vocabulary has context/output keys but does not preserve every input/combined/configured limit distinction. Suggestion: retain separate declared input, output, combined context and configured runtime capacity, using effective local capacity for matching when known. Evidence: LIT-096, LIT-098–LIT-099, LIT-107.
- **REC-CAP-07 — Richer feature semantics. Design differs (how).** CAP-5 uses scalar equality/minimum requirements, and its generic `tools` rule does not express provider tools, native schema guarantees, parallel calls, reasoning control or conditional API support. Suggestion: add only the namespaced distinctions needed by real steps, preserving operation and constraints rather than adopting the report's entire nested schema at once. Evidence: LIT-092, LIT-094, LIT-106–LIT-110.
- **REC-CAP-08 — Optional registry enrichment. Design differs (how).** CAP-1 names five sources and excludes shipped model tables; it has no registry source. The report adds Models.dev, LiteLLM and a preferred registry ranking. Suggestion: discuss an optional, revisioned, locally cached registry source as a later extension; do not make an online registry a new MVP dependency or silently treat its records as provider reports. Evidence: LIT-101–LIT-105; C-CAP-02 remains unverified.
- **REC-CAP-09 — Explicit identity joins. Agrees with the design.** CAP-3 avoids merging provider routes merely because model IDs match. Suggestion: use explicit canonical links for display/enrichment, preserve provider overrides, and leave unknown joins unset instead of deriving capability or provider identity from names. Evidence: LIT-094, LIT-101.
- **REC-CAP-10 — Resolution precedence. Design differs (how).** CAP-3 fixes project override, host override, reported, probed, observed. The report proposes scope/field-aware precedence and sometimes ranks observations above reports. Suggestion: ask Johannes whether same-scope operational failures should constrain advertised support; preserve competing evidence and explicit overrides, without replacing the current order automatically. Evidence: LIT-093–LIT-099, LIT-108; no source mandates one universal resolver.
- **REC-CAP-11 — Unknown requirement policy. Agrees with the design's strict default.** CAP-3 and ADR-0017 block required unknowns until probed or asserted; the report also offers allow-with-warning. Suggestion: retain the supplied strict policy and show “indeterminate” distinctly from negative evidence; any permissive policy needs a separate explicit design choice.
- **REC-CAP-12 — Freshness and fallback. New idea not yet covered in full.** CAP-2 timestamps facts; P-15's immutable-content caches do not by themselves solve mutable discovery freshness. Suggestion: retain source revision/response digest, adapter version, fetched/observed times and fallback status, with bounded local last-known-good caching and visible staleness. Evidence: LIT-104–LIT-105, LIT-107. A fresh failed fetch must not erase good historical evidence or become current access proof.
- **REC-CAP-13 — Bounded explicit probes. Agrees with the design.** CAP-1 and P-15 E-6 require user-started probes; the report pipeline could otherwise suggest automatic probing. Suggestion: keep probes explicit, synthetic, capability-specific, versioned and budgeted; treat ambiguous results as unknown and avoid huge context-search probes. Evidence: LIT-093, LIT-095, LIT-097, LIT-106; C-CAP-05 is untested.
- **REC-CAP-14 — Record the selection explanation. New idea not yet covered in full.** T-4 freezes inputs and CAP-4 records override versions, but the report adds resolved fact snapshots and per-requirement evaluations. Suggestion: consider recording the exact facts, policy/adapter versions and match result used for each turn, with immutable references and no raw account data. This extends ADR-0007/0008 traceability rather than replacing the Thread log.
- **REC-CAP-15 — Canonical bytes and two digests. New idea not yet covered.** The report's semantic/evidence digest split is useful but not established by provider standards. Suggestion: if adopted, specify a canonicalization version, numeric handling, array ordering and a structured snapshot envelope; retain all referenced evidence because a hash alone cannot explain a choice. Evidence: LIT-113. Do not promise identical future model behavior.
- **REC-CAP-16 — Pricing by route and meter. New idea not yet covered in the capability spec.** The report proposes extensible meters and conditions rather than two fixed prices. Suggestion: keep prices scoped to provider path, currency, unit, tier and conditions; distinguish unknown cost from zero and flag skipped unknown pricing conditions rather than silently treating an estimate as complete. Evidence: LIT-103–LIT-105, LIT-107. OpenRouter says to skip unknown overrides; marking the estimate incomplete is a DMW recommendation.
- **REC-CAP-17 — Agent skills and MCP tools. Agrees with the design.** P-8–P-10 and ADR-0016 already version skill instructions separately from tools and native delivery. Suggestion: retain that separation; use real ACP/config evidence for agent controls and DMW's allowed skill set for skill availability, rather than inventing a universal model `skills[]` contract. Evidence: LIT-109–LIT-111.
- **REC-CAP-18 — Pin protocol semantics. Agrees with the design's version pin; correct the report.** The MCP component specifies 2025-11-25; the report mixes its handshake with 2026-07-28 changes. Suggestion: document the selected revision per adapter and assess any upgrade separately, including `server/discover`, before changing endpoint behavior. Evidence: LIT-111–LIT-112. Sampling deprecation does not require changing DMW's already sampling-free MVP.
- **REC-CAP-19 — Preserve the existing embedding flow first. Design differs (how).** Johannes explicitly asks to reuse the v1 embedding flow. V-4 currently describes API embedding routes, while its own evidence names SentenceTransformer and FAISS. Suggestion: keep the v1 sentence-transformers flow as the first working path and expose its actual local model/checkpoint/dimension/preprocessing facts through the connector; add remote or alternative runtime discovery only when needed. This is intent alignment, not a newly verified benchmark or a recommendation to hardcode a model.
- **REC-CAP-20 — Stage implementation around the current MVP. Design differs (how).** The report puts four API adapters, two registries and then ACP ahead of later probes; DMW already uses ACP and has a specific v1 workflow target. Suggestion: deliver the common fact/matching contract and the routes needed by that workflow first, then add metadata shapes, optional registries and richer constraints against concrete gaps. Keep discovery, execution and server resolution in their current owners; no automatic spec changes.

The strongest reusable evidence is the provider-contract contrast, explicit account and operation scopes, canonical/provider separation, and the verified stale-map incident. The most consequential corrections are MCP revision mixing, protocol-defined omission defaults, incomplete model-list filters and the difference between parameter advertisement and enforced broker routing. Registry superiority, cheap deterministic probes and five-year durability remain unverified.
