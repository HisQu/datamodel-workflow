<!-- Capture metadata
{
  "sourceURL": "https://share.gemini.google/pE1HdpldGPNu",
  "fetchedUTC": "2026-10-19T11:10:09.138965+00:00",
  "status": "captured",
  "sourceLabel": "2026-10-20",
  "resolvedURL": "https://gemini.google.com/share/b19fbb4f6b6f?social_preview=false&skid=d8e0e248-ef45-4a78-a835-48df623e729b",
  "share_id": "b19fbb4f6b6f",
  "capture_mode": "public ujx1Bf RPC",
  "shareTitle": "Dynamic LLM Capability Discovery Research",
  "body_chars": 66795,
  "citation_count": 69,
  "url_count": 355,
  "output": "2026-10-20-gemini/multi-provider-capability-discovery.md"
}
-->

# Dynamic Capability Discovery and Epistemic Resolution for Multi-Provider LLM Workflows

Scientific and engineering workflow engines that allow researchers to bring their own large language model (LLM) subscriptions, API keys, local inference servers, academic high-performance computing (HPC) allocations, and command-line coding agents face a structural metadata deficit [cite: 1, 2, 3]. A workflow step may declaratively require deliberative thinking, multi-modal image or PDF ingestion, client-side tool invocation, Model Context Protocol (MCP) server attachment, a minimum input context window, or strict JSON Schema output enforcement [cite: 4, 5, 6]. Hardcoding model lookup tables inside application logic guarantees rapid obsolescence because providers retire model generations on 60-day notices, introduce breaking parameter constraints between minor versions, and serve identical open-weight architectures with vastly different context ceilings and parser configurations across self-hosted and academic endpoints [cite: 7, 8, 9, 10]. Achieving a five-year operational lifespan without code changes requires treating model capabilities not as static booleans tied to string prefixes, but as dynamic, epistemically versioned claims resolved through a multi-tiered discovery pipeline [cite: 3, 10, 11].

---

## Provider API Introspection and Protocol Metadata Surface

The metadata exposed natively by LLM providers and agent protocols varies from comprehensive capability matrices to bare identifier lists, creating a severe asymmetry across the ecosystem [cite: 6, 12, 13]. While Anthropic and Ollama expose rich machine-readable capability structures natively, OpenAI returns only minimal model identifiers, and self-hosted engines like vLLM depend on unadvertised server launch flags [cite: 6, 8, 12, 13]. Consequently, relying solely on a provider's model listing endpoint is insufficient for automated workflow routing because several major platforms omit token limits, supported modalities, and feature flags from their public discovery responses [cite: 9, 12, 14].

### First-Party Commercial Cloud APIs

A direct comparison of the three primary commercial model providers—OpenAI, Anthropic, and Google Gemini—reveals fundamentally divergent philosophies regarding API self-description [cite: 6, 12, 14]. OpenAI's model discovery surface (`GET https://api.openai.com/v1/models` and `GET /v1/models/{model}`) is the most minimalist in the industry [cite: 12, 15]. The endpoint returns a JSON object with `"object": "list"` and a `data` array where each entry contains only four standard properties—`id` (string), `created` (Unix timestamp in seconds), `object` (always `"model"`), and `owned_by` (string, such as `"system"`)—alongside an optional `shutdown_date` string or `null` [cite: 12, 16]. The response contains zero information regarding maximum input context tokens, output token ceilings, input or output modalities, tool-calling compatibility, structured output support, deliberative `reasoning_effort` compatibility, or token pricing [cite: 12, 17]. Worse, `/v1/models` returns an undifferentiated flat list across incompatible execution surfaces: models intended exclusively for `/v1/chat/completions`, `/v1/responses` (which uniquely supports OpenAI-hosted tools like `code_interpreter` and `web_search`), `/v1/embeddings`, `/v1/audio/speech`, `/v1/images/generations`, `/v1/moderations`, and `/realtime/sessions` are mingled without an endpoint-compatibility field [cite: 16, 18, 19]. Although undocumented internal endpoints such as `https://api.openai.com/dashboard/models` exist for web dashboard rendering, public API consumers cannot determine a model's capabilities from OpenAI's discovery endpoint alone [cite: 17].

In stark contrast, Anthropic (`GET https://api.anthropic.com/v1/models`) exposes the most granular first-party capability schema currently available [cite: 6]. Authenticated via `x-api-key` and `anthropic-version: 2023-06-01` (with optional workspace scoping via `anthropic-workspace-id` and cursor pagination via `first_id`, `last_id`, `has_more`, and `limit=1000`), each `ModelInfo` entry in `data[]` reports `id`, `type` (always `"model"`—a subtle divergence from OpenAI's `"object": "model"` that breaks rigid OpenAI-compatible parsers), `display_name`, `line` (`"haiku"`, `"sonnet"`, `"opus"`, `"fable"`, `"mythos"`, or `null`), `max_input_tokens`, and `max_tokens` (maximum output tokens) [cite: 6, 20]. Crucially, Anthropic includes a structured `capabilities` object mapping every known feature to `{ "supported": boolean }`, explicitly covering `batch`, `citations`, `code_execution`, `effort`, `image_input`, `pdf_input`, `server_tools`, `structured_outputs`, `thinking`, and nested `context_management` strategies (`clear_thinking_20251015`, `clear_tool_uses_20250919`, `compact_20260112`) [cite: 6]. Anthropic also tracks model longevity directly in the payload through `created_at`, `lifecycle` (`"active"`, `"deprecated"`, or `"retired"`), `deprecated_at`, and `retires_at` [cite: 6]. Because Anthropic enforces hard retirement cutoffs where requests to retired IDs (such as `claude-3-haiku-20240307`, retired April 20, 2026, or `claude-opus-4` and `claude-sonnet-4`, scheduled for retirement on June 15, 2026) immediately fail, querying `lifecycle` provides an automated circuit-breaker before workflow execution [cite: 6, 7]. However, Anthropic's endpoint omits token pricing and does not flag generation-specific parameter incompatibilities, such as the Claude 4.x restriction prohibiting simultaneous `temperature` and `top_p` arguments [cite: 6, 7].

Google Gemini (`GET https://generativelanguage.googleapis.com/v1beta/models`) occupies an architectural middle ground between OpenAI and Anthropic [cite: 14]. Supporting pagination via `pageSize` (up to `1000`) and `nextPageToken`, each `Model` entry in `models[]` provides `name` (formatted as `models/{baseModelId}-{version}`), `baseModelId`, `version`, `displayName`, and `description` [cite: 2, 14]. It explicitly exposes `inputTokenLimit` (integer), `outputTokenLimit` (integer), `thinking` (boolean indicating deliberative capability), `supportedGenerationMethods[]` (PascalCase strings such as `"generateContent"` and `"generateMessage"`, enabling immediate filtering of chat models from embedding models), and exact sampling bounds (`temperature`, `maxTemperature`, `topP`, and `topK`, where an omitted `topK` signifies that top-k sampling is unsupported) [cite: 2, 14]. Despite this precision on token limits and sampling parameters, Gemini's discovery endpoint omits structured flags for input/output modalities (vision, audio, video, PDF), client tool-calling support, structured JSON schema support, and pricing [cite: 14]. It also fails to advertise schema validation quirks, such as Gemini's rejection of parameterless function declarations that contain an empty `parameters` object [cite: 21].

### Local, Self-Hosted, and Academic Inference Endpoints

When workflows target local engines (Ollama), self-hosted cluster servers (vLLM, llama.cpp), or European academic cloud infrastructure (such as GWDG KISSKI / AcademicCloud), capability discovery must distinguish between a model's intrinsic architectural potential and the runtime configuration imposed by the host operator [cite: 3, 8, 9, 13]. Ollama (both Local and Cloud) separates model inventory from capability introspection [cite: 22, 23]. Listing available models via `GET http://localhost:11434/api/tags` (or `GET https://ollama.com/v1/models` on Ollama Cloud) returns basic file metadata: `name`, `model`, `modified_at`, `size`, `digest`, and a `details` object containing `parent_model`, `format` (e.g., `"gguf"`), `family`, `families[]`, `parameter_size`, and `quantization_level` [cite: 13, 22, 23, 24]. To resolve capabilities without hardcoding, the client must issue a secondary `POST /api/show` call per model with `{"model": "<name>"}` [cite: 13, 23]. The `/api/show` payload exposes an explicit `capabilities[]` array of supported capability strings (such as `["completion", "tools", "thinking", "vision"]`) alongside a `thinking` control schema object (`{"values": [false, true], "default": true}`) present whenever the model advertises deliberative controls [cite: 13, 23]. Furthermore, `/api/show` returns `parameters`—the Modelfile runtime parameter block (e.g., `"temperature 0.7\nnum_ctx 2048"`) revealing the active KV-cache context window allocated by default—as well as `model_info` (a dictionary extracted from GGUF file headers containing `general.architecture` such as `"llama"` or `"gemma4"`, attention head counts, and architectural context limits) and `template_source` (`renderer_parser`, `renderer`, `parser`, `harmony`, `go_template`, `gguf_chat_template`, or `none`), which governs how tool calls and thinking blocks are formatted on the wire [cite: 13, 22]. A critical operational caveat arises with Ollama Cloud and third-party Ollama-compatible proxies (such as `stdapi.ai`): `model_info` may be returned as an empty object, and `/api/show` on Ollama Cloud does not expose maximum output token limits, requiring active probing or a fallback default of `32768` [cite: 23, 25].

For cluster-scale deployments, vLLM serves as the standard production engine for self-hosted OpenAI-compatible inference [cite: 9, 26]. Unlike OpenAI's bare `/v1/models`, vLLM injects `max_model_len` (integer) directly into each model object in `GET /v1/models` [cite: 9, 27]. This value reflects the actual GPU KV-cache context window configured via `MAX_MODEL_LEN` at container startup, making it the authoritative runtime context limit [cite: 8, 9]. However, vLLM's `/v1/models` omits all modality, tool-calling, and thinking metadata [cite: 9]. Vision-capable models (such as `Qwen/Qwen3.6-VL-30B-FP8`) appear identical to text-only models; if an operator sets `OPENAI_SERVED_MODEL_NAME_OVERRIDE` to a friendly alias (e.g., `qwen36-ultimate`), naive HuggingFace ID lookups fail silently and image inputs are dropped [cite: 8, 9]. Moreover, whether a vLLM endpoint can parse tool calls or thinking traces depends on server-side environment flags—`TOOL_CALL_PARSER` (supporting `mistral`, `hermes`, `llama3_json`, `llama4_json`, `llama4_pythonic`, `granite`, `granite-20b-fc`, `deepseek_v3`, `internlm`, `jamba`, `phi4_mini_json`, `pythonic`), `REASONING_PARSER` (`deepseek_r1`, `qwen3`, `granite`, `hunyuan_a13b`), and `GUIDED_DECODING_BACKEND` (`outlines`)—none of which are advertised in `/v1/models` [cite: 8, 9]. By contrast, `llama.cpp` exposes richer server-level configuration on its non-standard `/props` endpoint and attaches a `timings` object (`cached_tokens`, `prompt_ms`, `predicted_per_second`) to every completion response, whereas vLLM only reports prefix cache hits inside `usage.prompt_tokens_details.cached_tokens` and aggregate Prometheus metrics on `/metrics` [cite: 9].

German and European academic providers—most notably the GWDG Scalable AI Accelerator (SAIA) and KISSKI service behind Chat AI and CoCo AI (`https://chat-ai.academiccloud.de/v1`), alongside Helmholtz Blablador and ScaDS.AI—also expose OpenAI-compatible `/v1` gateways [cite: 3, 28, 29, 30]. KISSKI serves a dynamic catalog of self-hosted open-weight models on GWDG hardware (including `Apertus-70B-Instruct-2509`, `DeepSeek-V4-Flash-0731`, `Devstral-2-123B-Instruct-2512`, `Gemma-4-31B-Instruct`, `GLM-4.7`, `Llama-3.1-8B-Instruct`, `Mistral-Medium-3.5-128B`, `GPT-OSS-120B` / `openai-gpt-oss-120b`, `Qwen-3-30B-A3B-Instruct-2507`, `Qwen-3-Coder-Next`, `Qwen-3-Omni-30B-A3B-Instruct`, `Qwen-3.5-122B-A10B`, `Qwen-3.5-397B-A17B`, `Qwen-3.6-35B-A3B`, and `Qwen-3.8-27B`) as well as optional third-party commercial routes (ChatGPT) and a separate RAG/Arcana API (`https://chat-ai.academiccloud.de/v1/arcanas/api/v1/openapi.json`) [cite: 3, 31, 32, 33, 34]. Academic gateway `/v1/models` responses (and university wrapper portals like Goethe University's AI-ToolLab) typically return `id` / `model_name`, `description`, `hosted_by`, and cost fields (`input_cost_per_token: 0`, `output_cost_per_token: 0` under fair-use research terms), but omit guaranteed per-call token ceilings, modality arrays, and tool-support flags [cite: 3, 35]. Furthermore, platform tools on KISSKI (image, video, and audio Toolbox features) work exclusively on GWDG-hosted open-weight models and fail on external OpenAI routes within the same gateway [cite: 3, 32].

### Agent Protocols: ACP and MCP

When workflow steps drive interactive coding agents (such as Claude Code via `@zed-industries/claude-code-acp`, OpenAI Codex CLI, Google Gemini CLI, GitHub Copilot CLI, Kimi Code CLI, Qwen Code, or OpenClaw/Goose) via the **Agent Client Protocol (ACP)**, or attach external tool servers via the **Model Context Protocol (MCP)**, capability discovery shifts from model-level parameters to protocol-level handshakes [cite: 1, 36, 37, 38, 39, 40]. ACP and MCP address orthogonal layers of the agentic stack: ACP standardizes how a host client or workflow orchestrator launches, drives, and mediates permissions for an autonomous agent over JSON-RPC 2.0 (using `stdio` for local subprocesses or Streamable HTTP `POST/GET/DELETE /acp` + Server-Sent Events and WebSockets for remote daemons), whereas MCP standardizes how an agent discovers and invokes external tools and data resources [cite: 4, 37, 40].

During the ACP `initialize` handshake, the client and agent exchange `protocolVersion` (currently `1` for stable wire compatibility, with JSON Schema artifacts versioned under `schema/v1` and `schema/v2`), `agentInfo`, and `agentCapabilities` [cite: 40, 41, 42]. Within `agentCapabilities`, the agent advertises session lifecycle support through a top-level `loadSession` boolean (indicating support for `session/load` to replay full conversation transcripts) and a nested `sessionCapabilities` object [cite: 40, 42]. The `sessionCapabilities` object specifies `resume` (support for `session/resume` to restore state and reconnect MCP servers without replaying history), `close` (support for `session/close` to cancel active work and free resources, where clients are strictly forbidden from calling `session/close` if `sessionCapabilities.close` is absent), and `additionalDirectories` (support for multi-root filesystem boundaries `[cwd, ...additionalDirectories]`) [cite: 42].

The initialization handshake also reports `promptCapabilities` (advertising accepted input content types in `session/prompt`) and `mcpCapabilities` (`{ "http": boolean, "sse": boolean }`) [cite: 40, 42]. While all ACP agents are required by specification to support `stdio` MCP servers passed by the client during `session/new`, `session/load`, or `session/resume`, HTTP and SSE MCP transports are optional and must be verified via `mcpCapabilities` before session creation [cite: 42]. Upon `session/new` or `session/resume`, an agent may also return initial `mode`, `model`, and `SessionConfigChoice` / `SessionConfigOptionCategory` metadata [cite: 42, 43, 44]. During `session/prompt` execution, the agent emits `session/update` notifications with `sessionUpdate` types including `plan`, `agent_message_chunk`, `tool_call`, `tool_call_update`, `usage_update`, and deliberative thought content [cite: 4, 45]. For onboarding and credential management, ACP pairs with an external Agent Registry (`github.com/agentclientprotocol/registry`) and a stabilized `terminal` authentication capability (completed August 2026) that allows an orchestrator to spawn the agent binary with agent-supplied arguments and environment variables in an interactive terminal for login before reconnecting over ACP [cite: 46, 47, 48]. Orchestrators driving subscription-backed agents must also account for credential TTLs: Claude Code subscription OAuth tokens (`~/.claude/.credentials.json`) expire after roughly 8 hours, causing ACP terminal access failures unless long-lived 1-year tokens (`claude setup-token` bound to `CLAUDE_CODE_OAUTH_TOKEN`) are configured [cite: 49]. Crucially, because ACP abstracts the underlying LLM behind the agent harness, the workflow engine cannot directly inspect the underlying LLM's context window (`max_input_tokens`) unless the agent exposes its active model identifier in the session state response—a limitation exemplified by `@zed-industries/claude-code-acp` failing mid-turn with `"Prompt is too long"` when large files are attached [cite: 4, 36, 38, 42].

| Provider or Protocol | Primary Discovery Endpoint(s) | Context & Output Token Limits | Modalities (In / Out) | Tool Use & MCP Support | Deliberative / Thinking Flags | Structured Output Flags | Lifecycle & Pricing Metadata |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **OpenAI API** | `GET https://api.openai.com/v1/models`<br>`GET /v1/models/{id}` [cite: 12, 15] | **Omitted** [cite: 12, 17] | **Omitted** [cite: 12] | **Omitted** (`/v1/responses` vs `/chat/completions` unflagged) [cite: 12, 16] | **Omitted** (`reasoning_effort` unflagged) [cite: 12, 16] | **Omitted** (`response_format` unflagged) [cite: 12] | `created` (unix), `shutdown_date` (date/null). **No pricing.** [cite: 12] |
| **Anthropic API** | `GET https://api.anthropic.com/v1/models`<br>`GET /v1/models/{id}` [cite: 6] | `max_input_tokens` (int/null), `max_tokens` (int/null) [cite: 6] | `capabilities.image_input`, `capabilities.pdf_input` (`{supported: bool}`) [cite: 6] | `capabilities.server_tools`, `code_execution`, `clear_tool_uses_20250919` [cite: 6] | `capabilities.thinking`, `capabilities.effort`, `clear_thinking_20251015` [cite: 6] | `capabilities.structured_outputs` (`{supported: bool}`) [cite: 6] | `lifecycle` (`active`, `deprecated`, `retired`), `deprecated_at`, `retires_at`. **No pricing.** [cite: 6] |
| **Google Gemini API** | `GET https://generativelanguage.googleapis.com/v1beta/models` [cite: 14] | `inputTokenLimit` (int), `outputTokenLimit` (int) [cite: 14] | **Omitted** (only `supportedGenerationMethods[]` exposed) [cite: 14] | **Omitted** (empty param quirk unadvertised) [cite: 14, 21] | `thinking` (boolean) [cite: 14] | **Omitted** (sampling `temperature`, `maxTemperature`, `topP`, `topK` exposed) [cite: 14] | `version` string. **No deprecation dates or pricing.** [cite: 14] |
| **Ollama (Local & Cloud)** | `GET /api/tags` or `GET https://ollama.com/v1/models` + `POST /api/show` [cite: 13, 23, 24] | `parameters` (`num_ctx` runtime default), `model_info` (GGUF arch ctx); Cloud max output requires probing [cite: 13, 23] | `capabilities[]` includes `"vision"` [cite: 13, 23] | `capabilities[]` includes `"tools"`; `template_source` shows renderer [cite: 13, 23] | `capabilities[]` includes `"thinking"`; `thinking: {values, default}` [cite: 13] | Supported via `format` (JSON schema), unflagged per-model in `/api/show` [cite: 13, 22] | `modified_at`, `license`, `quantization_level`. Cloud pricing external (`ollama.com/pricing`) [cite: 13, 23] |
| **vLLM (OpenAI-Compatible)** | `GET {base_url}/v1/models` [cite: 9, 27] | `max_model_len` (int, exact KV-cache runtime limit) [cite: 8, 9, 27] | **Omitted** (vision models report as text-only without override) [cite: 9] | **Omitted** (depends on hidden `TOOL_CALL_PARSER` launch flag) [cite: 8, 9] | **Omitted** (depends on hidden `REASONING_PARSER` launch flag) [cite: 8] | **Omitted** (depends on `GUIDED_DECODING_BACKEND`) [cite: 8] | `created`. **No pricing.** Cache hits in `usage.prompt_tokens_details` [cite: 9] |
| **Academic Cloud (GWDG KISSKI / SAIA)** | `GET https://chat-ai.academiccloud.de/v1/models` [cite: 3, 29] | **Omitted** or backend-dependent (no guaranteed per-call token ceiling published) [cite: 3] | **Omitted** (Toolbox modalities restricted to GWDG-hosted models) [cite: 3, 32] | Supported on open-weight routes via OpenAI tool calls; disabled on external commercial routes [cite: 28, 32] | Model-dependent (e.g., `DeepSeek-V4-Flash`, `Qwen-3.5`), unflagged in `/v1/models` [cite: 3] | OpenAI-compatible where backed by vLLM, unflagged in `/v1/models` [cite: 3, 28] | Wrapper APIs expose `hosted_by`, `input_cost_per_token: 0` (fair-use research quota) [cite: 3, 35] |
| **Agent Client Protocol (ACP)** | JSON-RPC `initialize`, `session/new`, `session/resume` [cite: 42] | **Omitted** at wire level (underlying LLM limits hidden unless model ID mapped) [cite: 36, 42] | `agentCapabilities.promptCapabilities` [cite: 40] | Built-in agent tools via `session/update` (`tool_call`); MCP via `mcpCapabilities: {http, sse}` + mandatory `stdio` [cite: 42, 45] | Streams thought chunks via `session/update` notifications [cite: 4] | Markdown default; no native JSON schema wire parameter on `session/prompt` [cite: 4, 50] | `protocolVersion: 1`; `usage_update` notifications; auth via `agentclientprotocol/registry` [cite: 41, 45, 47] |
| **Model Context Protocol (MCP)** | JSON-RPC `initialize`, `tools/list`, `resources/list` [cite: 4, 42] | N/A (Tool/Resource server protocol) [cite: 4] | Tool input/output content block types (`text`, `image`, `resource`) [cite: 4] | Exposes callable `tools[]` with JSON Schema `inputSchema` [cite: 4, 21] | N/A | Tool inputs strictly typed via JSON Schema [cite: 21] | Server version negotiated on `initialize` [cite: 4] |

---

## Evaluation of Community and Commercial Capability Registries

Because native provider endpoints fail to supply a complete capability picture—particularly for OpenAI, Gemini modalities, vLLM model families, and token pricing—a resilient architecture must ingest external community and commercial metadata registries [cite: 9, 10, 12, 14]. Four primary registries currently anchor the ecosystem, each carrying distinct architectural strengths and operational failure modes [cite: 47, 51, 52, 53].

### 1. Models.dev (`https://models.dev`)

Maintained as an open-source community catalog (`github.com/anomalyco/models.dev`), Models.dev is architecturally the cleanest metadata registry for capability routing because it explicitly separates intrinsic model specifications from provider-specific serving overrides [cite: 10, 53]. The registry is authored in modular TOML files (`providers/<provider_id>/provider.toml` and `models/<model_id>.toml`) aligned with Vercel AI SDK model identifiers and compiled into three public, unauthenticated JSON endpoints [cite: 53, 54]. Specifically, `https://models.dev/models.json` provides provider-agnostic facts about canonical models (family, release date, knowledge cutoff, open-weight status, license, intrinsic modalities, and baseline capabilities); `https://models.dev/api.json` exposes provider-specific model definitions, authentication environment variable conventions (`env`), SDK compatibility (`npm`, such as `@ai-sdk/openai-compatible`), pricing, token limits, and feature overrides (supporting query filters like `?type=decision` or `?type=all`); and `https://models.dev/catalog.json` delivers a unified payload combining both canonical model metadata and provider endpoint overrides in a single request [cite: 10, 53].

A foundational strength of Models.dev is its normalization mechanism via `canonical_model_id` [cite: 53]. When multiple providers (e.g., Anthropic, AWS Bedrock, Google Vertex, OpenRouter, or a local vLLM host) serve the same underlying model with different context limits, modalities, or pricing, Models.dev links the provider-specific entry back to its originating lab model via the `canonical_model_id` property (derived from `base_model`) [cite: 10, 53]. Each model entry tracks explicit booleans for `attachment`, `reasoning`, `tool_call`, `structured_output`, and `temperature`, alongside granular modalities (`vision`, `audio`, `video`, `pdf`), token limits (`contextLimit`, `inputLimit`, `outputLimit`), and per-million-token pricing across input, output, cache read/write, and deliberative tokens [cite: 5, 10, 53]. However, because updates rely on community pull requests, CDN cache shifts, provider renames, numeric fields unexpectedly becoming `null`, or omitted cost fields require defensive schema parsing during ingestion [cite: 10, 53]. Crucially, if a cost field is absent in `api.json`, the ingestion pipeline must record it as `unknown` (`null`) rather than `0.0`, as conflating unmapped pricing with zero cost corrupts workflow budget estimators [cite: 10].

### 2. LiteLLM Model Cost and Capability Map (`BerriAI/litellm`)

LiteLLM maintains the largest single-file registry of LLM pricing, token limits, and capability flags in `model_prices_and_context_window.json` (`https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json`) [cite: 52, 55, 56]. Spanning roughly 2.78 MB and over 41,000 lines, the file maps thousands of model keys across OpenAI, Anthropic, Gemini, Azure, AWS Bedrock, SageMaker, HuggingFace, vLLM, and NVIDIA NIM [cite: 56, 57]. Entries include `max_input_tokens`, `max_output_tokens`, `input_cost_per_token`, `output_cost_per_token`, long-context tiered pricing (`input_cost_per_token_above_200k_tokens` and `tiered_pricing` tables), and capability booleans [cite: 11, 21]. For enterprise or academic networks that block outbound traffic to `raw.githubusercontent.com`, Robusta maintains regional, cached high-availability mirrors (`https://api.robusta.dev/litellm/model_prices_and_context_window.json`, plus `.eu` and `.ap` endpoints) that automatically serve the last-known-good snapshot if upstream GitHub fails [cite: 21].

Despite its breadth, relying directly on LiteLLM's raw GitHub file introduces severe operational risks [cite: 58, 59, 60]. Because LiteLLM processes fetch directly from the `main` branch on GitHub by default, a single unvalidated commit can break consumers globally [cite: 52, 58]. In a documented production incident, a contributor pull request introduced an extra `{` bracket (`562f0a0`), causing `JSONDecodeError` across all installations pulling the remote file and forcing a silent fallback to stale package-bundled copies (`model_prices_and_context_window_backup.json`) that lacked recent models such as `azure/gpt-5.2` [cite: 58, 59]. Furthermore, lookup keys require exact LiteLLM vendor prefixes (for example, `"xai/grok-4"` rather than `"grok/grok-4"`), meaning custom deployment names on Azure or self-hosted gateways fail lookup unless manually aliased [cite: 11, 59]. Finally, importing the LiteLLM Python library executes an eager synchronous HTTP GET for this 2.78 MB JSON file inside `litellm/__init__.py` unless `LITELLM_LOCAL_MODEL_COST_MAP=True` is set in the environment [cite: 52, 56, 60]. A standalone workflow engine should never depend on import-time network fetches; instead, it should ingest and validate the JSON asynchronously in a background worker [cite: 11, 58, 60].

### 3. OpenRouter Models API (`https://openrouter.ai/api/v1/models`)

OpenRouter exposes its entire live routing catalog via an unauthenticated REST endpoint (`GET https://openrouter.ai/api/v1/models`) that requires no API key [cite: 51, 61]. The endpoint returns a standardized JSON array containing model slugs (`id`), context lengths, live per-token pricing, supported request parameters (including `tools` and `structured_outputs` / JSON schema support), and explicit modality arrays under `architecture.input_modalities` and `output_modalities` (covering `text`, `image`, `audio`, `video`, `speech`, and `decisions`, with query-parameter filtering such as `?output_modalities=image` or `?output_modalities=decisions&input_modalities=audio`) [cite: 51, 61, 62, 63, 64]. The primary caveat of OpenRouter's catalog is that it aggregates multiple upstream inference providers behind a unified router; consequently, its reported context limits and parameter support reflect the union or lowest-common-denominator of its routed backends rather than the exact configuration of a user's direct Anthropic workspace or local vLLM instance [cite: 10, 61]. Model slugs must therefore be mapped via canonical model IDs before inferring intrinsic capabilities for self-hosted open-weight models [cite: 10, 65].

### 4. ACP Agent Registry (`github.com/agentclientprotocol/registry`)

For CLI coding agents driven via ACP, the community maintains a curated registry at `https://github.com/agentclientprotocol/registry` [cite: 46, 47]. Licensed under the Apache-2.0 ecosystem of the Agent Client Protocol, this registry standardizes package installation commands (such as `npm i -g @zed-industries/claude-code-acp`), binary entrypoints, and authentication prerequisites for ACP-compliant agents, though it does not track the token limits or pricing of the underlying LLMs powering those agents [cite: 1, 36, 41, 46, 47].

| Registry Source | Primary Access URL(s) | License & Governance | Update Cadence | Primary Strengths | Critical Caveats & Failure Modes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Models.dev** | `https://models.dev/catalog.json`<br>`https://models.dev/api.json`<br>`https://models.dev/models.json` [cite: 10, 53] | Open Source (GitHub `anomalyco/models.dev`, community PRs) [cite: 53] | Continuous via GitHub PRs & static CDN builds [cite: 10, 53] | Clean separation of intrinsic model facts vs provider overrides; `canonical_model_id` cross-linking; explicit `reasoning`, `tool_call`, `structured_output` booleans [cite: 10, 53]. | Missing cost fields must not be coerced to `0`; occasional `null` numeric fields or schema shifts require defensive ingestion [cite: 10]. |
| **LiteLLM Cost & Context Map** | `https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json`<br>Mirror: `https://api.robusta.dev/litellm/...` [cite: 21, 52] | Open Source (MIT / `BerriAI/litellm`) [cite: 11, 56] | Daily / multiple commits per day on `main` [cite: 52, 58] | Massive breadth (>41k lines); includes tiered long-context pricing (>200k tokens) and regional cached mirrors via Robusta [cite: 11, 21, 57]. | Direct commits to `main` have caused global `JSONDecodeError` outages (`562f0a0`); strict vendor key prefixes; 2.78 MB payload size [cite: 11, 56, 58]. |
| **OpenRouter Models API** | `GET https://openrouter.ai/api/v1/models` (No API key required) [cite: 51, 61] | Commercial Public API (OpenRouter) [cite: 51, 61] | Real-time (reflects live router state) [cite: 51, 61] | Zero-auth live REST API; rich `input_modalities` and `output_modalities` (`text`, `image`, `audio`, `video`, `speech`, `decisions`) and parameter arrays [cite: 61, 62, 64]. | Reflects OpenRouter's aggregated sub-providers rather than direct first-party or local vLLM limits; covers only OpenRouter-listed models [cite: 10, 61]. |
| **ACP Agent Registry** | `https://github.com/agentclientprotocol/registry` [cite: 47] | Open Source (Apache-2.0 ecosystem, `agentclientprotocol`) [cite: 1, 41, 47] | Community PRs per agent release [cite: 46, 47] | Authoritative installation, command binary, and auth-flow metadata for ACP coding agents [cite: 46, 47]. | Covers agent harness installation and auth only; does not track underlying LLM token limits or model pricing [cite: 46, 47]. |

---

## Architecture for Five-Year Resilience: Discovery, Overrides, Probing, and Provenance

To survive five years of model churn without code modifications, the capability resolution engine must abandon binary assumptions (`true`/`false`) and static lookup tables [cite: 10, 11]. Instead, the architecture must implement epistemic tri-state logic (`"supported"`, `"unsupported"`, `"unknown"`) combined with a five-layer hierarchical resolution pipeline and content-addressed provenance locking [cite: 3, 10, 11, 23].

http://googleusercontent.com/visual_element_1

### First-Class `"unknown"` Semantics and Null-Safety

In a dynamic multi-provider ecosystem, the absence of evidence in an API response is never evidence of absence [cite: 9, 10]. When vLLM's `/v1/models` omits modality fields for `Qwen/Qwen3.6-VL-30B-FP8`, or when OpenAI's `/v1/models` omits `tools` for a newly released model, treating omitted fields as `false` falsely disqualifies capable models, whereas treating them as `true` causes runtime crashes on unsupported endpoints [cite: 9, 12]. Every capability field in the resolver must therefore be represented as an epistemic state object containing a `status` (`"supported" | "unsupported" | "unknown"`, with numeric fields such as `max_input_tokens`, `max_output_tokens`, and `pricing` using `number | null`, where `null` explicitly denotes `"unknown"` rather than `0`), a `source_layer` identifying the exact resolution tier that established the value (`"bundled_baseline"`, `"external_registry"`, `"provider_api"`, `"active_probe"`, or `"user_override"`), and a verification timestamp or confidence tier [cite: 10, 11].

When a workflow step declares its execution requirements (for example, requiring `image_input`, a minimum context window of 64,000 tokens, and `structured_output`), the Step Requirement Gate evaluates the merged capability profile against these tri-state rules [cite: 9, 10]. If all required fields resolve to `"supported"` and numeric limits meet or exceed the step's thresholds, execution proceeds immediately. Conversely, if any required field resolves definitively to `"unsupported"` or `max_input_tokens` falls below the step's minimum context threshold, the engine halts pre-flight with an actionable diagnostic error or routes the step to a fallback provider [cite: 2, 9]. When a required field remains `"unknown"` after passive discovery, the engine either triggers lazy micro-probing to empirically resolve the `"unknown"` state into `"supported"` or `"unsupported"`, or—if active probing is disabled by user policy—proceeds optimistically while recording an explicit `unverified_assumption` entry in the run's provenance log [cite: 3, 23].

### The Five-Layer Discovery and Override Pipeline

Capabilities are resolved by merging five distinct layers in strictly increasing order of precedence (`Layer 1 < Layer 2 < Layer 3 < Layer 4 < Layer 5`), where a higher layer overwrites a lower layer's field only when the higher layer provides a concrete (`non-unknown`) assertion [cite: 10, 23, 52]. Layer 1 is the **Bundled Immutable Baseline Snapshot**, a compressed JSON catalog derived from `models.dev/catalog.json` and LiteLLM at release time and shipped inside the application binary [cite: 10, 52]. This baseline guarantees zero-network startup and uninterrupted operation in air-gapped HPC or university environments where outbound access to GitHub or external CDNs is blocked [cite: 21, 52, 58].

Layer 2 comprises the **Stale-While-Revalidate (SWR) External Registry Cache**, managed by a background daemon that periodically fetches `https://models.dev/catalog.json`, the Robusta-mirrored LiteLLM cost map (`https://api.robusta.dev/litellm/model_prices_and_context_window.json`), and `https://openrouter.ai/api/v1/models` [cite: 5, 10, 21, 61]. To prevent the LiteLLM `562f0a0` malformed-JSON failure mode, incoming payloads are parsed in isolation, validated against a strict JSON Schema, checked for monotonic sanity (rejecting any sync where catalog entry count drops precipitously), and written atomically to a local cache while retaining the last-known-good snapshot [cite: 10, 11, 58]. Layer 2 also performs **Canonical ID Normalization**, stripping vendor prefixes (`openai/`, `anthropic/`), date suffixes (`-20251001`), and quantization tags (`:q4_k_m`, `-FP8`), and matching `canonical_model_id` or HuggingFace repository paths so intrinsic capabilities (such as vision support on `Qwen/Qwen3.6-VL-30B-FP8`) transfer across providers [cite: 9, 53].

Layer 3 executes **Live Provider API and Protocol Introspection** using the user's configured credentials against the provider's native discovery surface: `GET /v1/models` (OpenAI, Anthropic, vLLM, KISSKI/AcademicCloud), `GET /v1beta/models` (Gemini), `POST /api/show` (Ollama), or JSON-RPC `initialize` + `session/new` (ACP) and `tools/list` (MCP) [cite: 3, 6, 12, 13, 14, 42]. A critical asymmetric precedence rule governs the boundary between Layer 2 and Layer 3: while Layer 2 supplies missing intrinsic facts omitted by minimalist endpoints (such as OpenAI modalities or vLLM vision support), Layer 3 always overrides Layer 2 on runtime capacity and lifecycle state [cite: 7, 9, 10]. If `models.dev` states that an open-weight model supports 128,000 tokens, but a local vLLM `/v1/models` response reports `"max_model_len": 32768` (or Ollama `/api/show` reports `num_ctx 2048`), Layer 3 prevails because the server's KV cache will hard-reject prompts exceeding its allocated memory [cite: 8, 9, 10, 13, 27]. Similarly, if Anthropic's `/v1/models` reports `"lifecycle": "retired"`, Layer 3 immediately marks the model uncallable regardless of external registry state [cite: 6, 7].

Layer 4 implements **Lazy Micro-Probing** via cheap test calls (`max_tokens: 5`, `temperature: 0`) triggered only when a workflow step requires a capability that remains `"unknown"` after Layer 3—such as a custom alias (`qwen36-ultimate`) on vLLM, an unmapped open-weight model (`Apertus-70B-Instruct-2509`) on GWDG KISSKI, or an unprobed output token limit on Ollama Cloud [cite: 3, 9, 23]. A tool-call and streaming parser probe sends a single-turn prompt with a trivial `ping` tool schema and `stream: true`, verifying whether the endpoint returns a valid `tool_calls` delta array (`"supported"`), returns HTTP 400 (`"unsupported"`), or leaks raw XML inside `delta.content` with `finish_reason: "stop"` (which detects the vLLM `hermes` streaming parser bug and automatically enables the client-side `TextToolCallParser` XML fallback) [cite: 9]. Similarly, a structured output probe tests `response_format: { type: "json_schema", ... }` or Ollama `format: schema`; a vision modality probe sends a 68-byte $1\times 1$ transparent PNG data URI with `max_tokens: 1` to check for HTTP 200 vs HTTP 400/422 rejection; and a parameter compatibility probe tests whether simultaneous `temperature` and `top_p` are rejected (catching Claude 4.x parameter constraints) [cite: 7, 9, 12, 22]. Probe results are persisted in a local ledger keyed by the SHA-256 hash of `(base_url, model_id, model_created_or_digest)` so each unknown capability is probed at most once per model deployment lifecycle [cite: 3, 22, 23].

Layer 5 applies **Declarative User and Project Overrides**, following the hierarchical configuration pattern established in `pi-ollama-cloud` and `netclaw` [cite: 9, 23]. The resolver loads user-global settings (`~/.config/workflow-tool/models.override.json`) followed by project-local overrides (`.workflow/models.override.json`, committed to version control) and environment variables [cite: 9, 23]. Project-local overrides hold highest authority, enabling research groups to explicitly declare modalities for aliased vLLM deployments, cap context windows to enforce budget ceilings, or mandate specific tool-call parsers for academic endpoints [cite: 9, 23].

### Versioning the Resolved Capability Set for Reproducible Runs

In scientific workflows, recording only the model string (such as `"claude-sonnet-4-6"` or `"gwdg/Qwen-3.5-122B-A10B"`) fails to guarantee reproducibility because a model's resolved capabilities, active stream parsers, and fallback adapters evolve across registry syncs and server reconfigurations [cite: 3, 8, 66]. Before executing any workflow step, the resolver serializes the merged capability profile using RFC 8785 Canonical JSON (deterministic lexicographical key ordering without insignificant whitespace) and computes its `SHA-256` digest (`manifest_hash`). This generates an immutable **`ResolvedCapabilityManifest`** attached to the step's execution record.

Through content-addressed deduplication, thousands of workflow steps executing under identical capability assumptions reference the same `manifest_hash` (`sha256:8f3a...`) while storing the full manifest payload once in the project's provenance store. The manifest embeds a complete `lineage` vector recording the exact version or cryptographic digest of every contributing layer (`bundled_baseline_version`, `models_dev_version`, `litellm_catalog_sha`, `openrouter_synced_at`, `provider_introspection_hash`, `probe_record_ids[]`, `user_override_hash`, and `project_override_hash`), alongside per-field source attribution and an explicit `assumptions_taken[]` array logging any `"unknown"` requirement that bypassed probing [cite: 3, 10, 58]. When auditing or replaying historical runs months or years later, researchers can diff two runs' `ResolvedCapabilityManifest` payloads to determine immediately whether an execution change stemmed from a provider altering `max_model_len`, a model retirement, or an updated project override [cite: 3, 7, 9].

---

## Proposed Capability and Provenance Schema

The following JSON Schema (Draft 2020-12) defines the normalized `ResolvedCapabilityManifest` persisted per workflow step run, incorporating first-class `"unknown"` epistemic wrappers, multi-layer provenance, agent protocol capabilities (ACP/MCP), and cross-provider normalization quirks.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schema.research-workflow.org/v1/resolved-capability-manifest.json",
  "title": "ResolvedCapabilityManifest",
  "type": "object",
  "required": [
    "schema_version",
    "manifest_hash",
    "resolved_at",
    "target",
    "lineage",
    "lifecycle",
    "limits",
    "modalities",
    "capabilities",
    "quirks_and_adapters",
    "pricing",
    "assumptions_taken"
  ],
  "properties": {
    "schema_version": {
      "type": "string",
      "const": "1.0.0"
    },
    "manifest_hash": {
      "type": "string",
      "pattern": "^sha256:[a-f0-9]{64}$",
      "description": "RFC 8785 canonical SHA-256 digest of the resolved capability payload."
    },
    "resolved_at": {
      "type": "string",
      "format": "date-time"
    },
    "target": {
      "type": "object",
      "required": ["execution_surface", "provider_id", "served_model_id"],
      "properties": {
        "execution_surface": {
          "type": "string",
          "enum": [
            "openai_chat_completions",
            "openai_responses",
            "anthropic_messages",
            "google_generate_content",
            "ollama_chat",
            "acp_agent_session"
          ]
        },
        "provider_id": { "type": "string" },
        "endpoint_url": { "type": "string", "format": "uri" },
        "served_model_id": { "type": "string" },
        "canonical_model_id": { "type": ["string", "null"] },
        "model_digest_or_version": { "type": ["string", "null"] }
      }
    },
    "lineage": {
      "type": "object",
      "properties": {
        "bundled_baseline_version": { "type": "string" },
        "models_dev_version": { "type": ["string", "null"] },
        "litellm_catalog_sha": { "type": ["string", "null"] },
        "openrouter_synced_at": { "type": ["string", "null"], "format": "date-time" },
        "provider_introspection_hash": { "type": ["string", "null"] },
        "probe_record_ids": { "type": "array", "items": { "type": "string" } },
        "user_override_hash": { "type": ["string", "null"] },
        "project_override_hash": { "type": ["string", "null"] }
      }
    },
    "lifecycle": {
      "type": "object",
      "required": ["stage"],
      "properties": {
        "stage": {
          "type": "string",
          "enum": ["active", "deprecated", "retired", "unknown"]
        },
        "deprecated_at": { "type": ["string", "null"], "format": "date-time" },
        "retires_at": { "type": ["string", "null"], "format": "date-time" },
        "replacement_model_id": { "type": ["string", "null"] }
      }
    },
    "limits": {
      "type": "object",
      "properties": {
        "max_context_tokens": { "$ref": "#/$defs/epistemicPositiveInt" },
        "max_input_tokens": { "$ref": "#/$defs/epistemicPositiveInt" },
        "max_output_tokens": { "$ref": "#/$defs/epistemicPositiveInt" }
      }
    },
    "modalities": {
      "type": "object",
      "properties": {
        "input": {
          "type": "object",
          "properties": {
            "text": { "$ref": "#/$defs/epistemicTriState" },
            "image": { "$ref": "#/$defs/epistemicTriState" },
            "pdf": { "$ref": "#/$defs/epistemicTriState" },
            "audio": { "$ref": "#/$defs/epistemicTriState" },
            "video": { "$ref": "#/$defs/epistemicTriState" }
          }
        },
        "output": {
          "type": "object",
          "properties": {
            "text": { "$ref": "#/$defs/epistemicTriState" },
            "image": { "$ref": "#/$defs/epistemicTriState" },
            "audio_speech": { "$ref": "#/$defs/epistemicTriState" },
            "structured_decisions": { "$ref": "#/$defs/epistemicTriState" }
          }
        }
      }
    },
    "capabilities": {
      "type": "object",
      "properties": {
        "deliberative_thinking": {
          "type": "object",
          "required": ["support", "control_mode", "trace_exposure"],
          "properties": {
            "support": { "$ref": "#/$defs/epistemicTriState" },
            "control_mode": {
              "type": "string",
              "enum": ["none", "effort_enum", "token_budget", "boolean_toggle", "always_on", "unknown"]
            },
            "allowed_efforts": {
              "type": "array",
              "items": { "type": "string" }
            },
            "trace_exposure": {
              "type": "string",
              "enum": ["full_streamed_blocks", "redacted_or_summary", "inline_xml_tags", "acp_thought_updates", "none", "unknown"]
            },
            "supports_context_clearing": { "$ref": "#/$defs/epistemicTriState" }
          }
        },
        "tool_use": {
          "type": "object",
          "required": ["client_functions", "parallel_calls", "server_hosted_tools", "mcp_transports"],
          "properties": {
            "client_functions": { "$ref": "#/$defs/epistemicTriState" },
            "parallel_calls": { "$ref": "#/$defs/epistemicTriState" },
            "server_hosted_tools": {
              "type": "array",
              "items": { "type": "string" },
              "description": "E.g., code_execution, web_search, citations."
            },
            "supports_tool_result_clearing": { "$ref": "#/$defs/epistemicTriState" },
            "mcp_transports": {
              "type": "object",
              "properties": {
                "stdio": { "$ref": "#/$defs/epistemicTriState" },
                "http": { "$ref": "#/$defs/epistemicTriState" },
                "sse": { "$ref": "#/$defs/epistemicTriState" }
              }
            }
          }
        },
        "structured_output": {
          "type": "object",
          "required": ["support", "enforcement_mechanism"],
          "properties": {
            "support": { "$ref": "#/$defs/epistemicTriState" },
            "enforcement_mechanism": {
              "type": "string",
              "enum": [
                "native_constrained_grammar",
                "json_object_mode",
                "tool_call_emulation",
                "mcp_submit_tool_injection",
                "prompt_and_retry",
                "unknown"
              ]
            },
            "requires_explicit_json_word_in_prompt": { "type": "boolean" }
          }
        },
        "agent_protocol": {
          "type": ["object", "null"],
          "properties": {
            "acp_protocol_version": { "type": "integer" },
            "load_session": { "type": "boolean" },
            "resume_session": { "type": "boolean" },
            "close_session": { "type": "boolean" },
            "additional_directories": { "type": "boolean" },
            "skills_support": { "$ref": "#/$defs/epistemicTriState" }
          }
        }
      }
    },
    "quirks_and_adapters": {
      "type": "object",
      "properties": {
        "forbid_simultaneous_temperature_and_top_p": { "type": "boolean" },
        "strip_empty_tool_parameter_objects": { "type": "boolean" },
        "enable_xml_tool_call_stream_fallback": { "type": "boolean" },
        "extract_inline_think_tags": { "type": "boolean" },
        "supports_temperature": { "$ref": "#/$defs/epistemicTriState" },
        "max_temperature": { "type": ["number", "null"] }
      }
    },
    "pricing": {
      "type": "object",
      "description": "USD per 1,000,000 tokens. Null indicates unknown pricing; 0.0 indicates verified zero-cost (local or fair-use academic).",
      "properties": {
        "currency": { "type": "string", "default": "USD" },
        "input_per_1m": { "$ref": "#/$defs/epistemicNullableNumber" },
        "output_per_1m": { "$ref": "#/$defs/epistemicNullableNumber" },
        "thinking_per_1m": { "$ref": "#/$defs/epistemicNullableNumber" },
        "cache_read_per_1m": { "$ref": "#/$defs/epistemicNullableNumber" },
        "cache_write_per_1m": { "$ref": "#/$defs/epistemicNullableNumber" },
        "tiers": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["threshold_input_tokens", "input_per_1m", "output_per_1m"],
            "properties": {
              "threshold_input_tokens": { "type": "integer" },
              "input_per_1m": { "type": "number" },
              "output_per_1m": { "type": "number" }
            }
          }
        }
      }
    },
    "assumptions_taken": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["capability_path", "assumed_value", "reason"],
        "properties": {
          "capability_path": { "type": "string" },
          "assumed_value": { "type": "string" },
          "reason": { "type": "string" }
        }
      }
    }
  },
  "$defs": {
    "resolutionLayer": {
      "type": "string",
      "enum": [
        "bundled_baseline",
        "external_registry_models_dev",
        "external_registry_litellm",
        "external_registry_openrouter",
        "provider_api",
        "active_probe",
        "user_override",
        "project_override",
        "unresolved"
      ]
    },
    "epistemicTriState": {
      "type": "object",
      "required": ["status", "source"],
      "properties": {
        "status": {
          "type": "string",
          "enum": ["supported", "unsupported", "unknown"]
        },
        "source": { "$ref": "#/$defs/resolutionLayer" },
        "verified_at": { "type": ["string", "null"], "format": "date-time" }
      }
    },
    "epistemicPositiveInt": {
      "type": "object",
      "required": ["value", "source"],
      "properties": {
        "value": { "type": ["integer", "null"], "minimum": 1 },
        "source": { "$ref": "#/$defs/resolutionLayer" }
      }
    },
    "epistemicNullableNumber": {
      "type": "object",
      "required": ["value", "source"],
      "properties": {
        "value": { "type": ["number", "null"], "minimum": 0 },
        "source": { "$ref": "#/$defs/resolutionLayer" }
      }
    }
  }
}
```

---

## Cross-Provider Semantic Normalization for Divergent Capabilities

Even after discovering that two providers support deliberative thinking, tool calling, or structured outputs, their wire-level semantics, failure modes, and side effects diverge substantially [cite: 6, 9, 16, 21]. A workflow step that requests `"reasoning": "high"`, `"tool_use": true`, or `"structured_output": <JSONSchema>` must be translated through a semantic normalization layer driven by the `capabilities` and `quirks_and_adapters` blocks of the `ResolvedCapabilityManifest` [cite: 6, 12, 13, 22].

### Normalizing Deliberative Inference ("Reasoning" / "Thinking")

Workflow steps typically declare a desired deliberative intensity using an abstract level (`"none"`, `"low"`, `"medium"`, `"high"`) or a boolean requirement, which the adapter must map across four distinct control and visibility paradigms [cite: 6, 12, 13, 67]. On OpenAI endpoints (`/v1/responses` and `/v1/chat/completions`), the adapter translates the abstract requirement directly to the `reasoning_effort` parameter (`"low"`, `"medium"`, `"high"`) while suppressing custom sampling parameters like `temperature` when deliberative mode is active [cite: 2, 12, 16, 53]. On Anthropic (`/v1/messages`), where `capabilities.thinking` and `capabilities.effort` are advertised in `/v1/models`, the adapter maps workflow effort levels into either Anthropic's native `effort` setting or a proportional `thinking.budget_tokens` allocation while enforcing `max_tokens > budget_tokens` [cite: 6, 68]. For multi-turn agentic workflows on Anthropic, the adapter also inspects `capabilities.context_management.clear_thinking_20251015`; when supported, it activates server-side stripping of historical thinking blocks on subsequent turns to preserve input context capacity [cite: 6].

On Google Gemini, where `/v1beta/models` exposes `"thinking": true`, the adapter maps workflow effort into Gemini's `thinkingConfig` while leaving sampling parameters at model defaults unless explicitly overridden [cite: 2, 14]. On Ollama, models supporting controllable deliberation advertise `"thinking": { "values": [false, true], "default": true }` alongside `"thinking"` in `capabilities[]` within `/api/show`, allowing the adapter to pass `think: true` for deliberative steps and `think: false` when latency constraints forbid thinking [cite: 13]. Self-hosted vLLM and academic KISSKI endpoints running open-weight reasoning models (`DeepSeek-V4-Flash-0731`, `Qwen-3.5`, `GLM-4.7`) emit deliberative traces inside raw `<think>...</think>` XML tags in the content stream unless the server operator configured `REASONING_PARSER` (`deepseek_r1`, `qwen3`, `granite`, `hunyuan_a13b`) [cite: 3, 8]. When `quirks_and_adapters.extract_inline_think_tags` is enabled, the client stream processor intercepts and strips `<think>...</think>` blocks from standard content and routes them to the step's deliberative trace log so downstream JSON parsers are not corrupted [cite: 8, 9]. Finally, when driving ACP coding agents, the orchestrator configures reasoning modes via `SessionConfigOptionCategory` on `session/new` (if exposed) and captures asynchronous `session/update` notifications carrying deliberative thought chunks as the step's thinking artifact [cite: 4, 42, 43, 45].

### Normalizing Tool Use, Skills, and MCP Execution

Tool invocation spans three distinct execution topologies—client-executed functions, provider-hosted cloud sandboxes, and agent-sandboxed execution—that must be unified behind the workflow engine's tool interface [cite: 4, 6, 16, 42]. When a workflow step declares custom tools or MCP servers against a direct HTTP API (OpenAI, Anthropic, Gemini, Ollama, vLLM, KISSKI), the workflow engine acts as the MCP Host: it connects to the configured MCP servers, executes `tools/list`, translates the MCP tool definitions into provider-specific function declarations, and manages the tool execution loop client-side [cite: 4, 28]. When targeting OpenAI `/v1/responses` or Anthropic `/v1/messages`, the adapter additionally checks whether requested capabilities match provider-hosted tools (`code_interpreter` and `web_search` on OpenAI `/v1/responses`; `code_execution`, `server_tools`, `citations`, and `Skills` via `/v1/skills` on Anthropic) [cite: 6, 16]. Because OpenAI's hosted tools are unavailable on `/v1/chat/completions`, the adapter routes steps requiring OpenAI-hosted tools exclusively to `/v1/responses` [cite: 2, 16]. On Anthropic, if `capabilities.context_management.clear_tool_uses_20250919` is advertised, the adapter enables automatic pruning of stale tool results across multi-step loops [cite: 6]. Conversely, when targeting an ACP Agent (Claude Code, Codex CLI, Gemini CLI), the workflow engine delegates the tool execution loop entirely to the agent subprocess [cite: 4, 37]. Rather than translating MCP tools into prompt schemas, the orchestrator passes the MCP server connection descriptors directly inside the ACP `session/new` or `session/resume` request, filtering transport types against `agentCapabilities.mcpCapabilities` (`stdio` is universally supported by specification, whereas `http` and `sse` are passed directly only if advertised as `true`, or proxied through a local stdio-to-HTTP bridge if omitted) [cite: 42]. As the agent executes, the orchestrator monitors `session/update` (`tool_call`, `tool_call_update`) and mediates ACP permission requests against the workflow step's security policy [cite: 4, 37, 45].

Across direct HTTP providers, the normalization layer must also sanitize critical schema and streaming quirks [cite: 9, 21, 32]. Because Google Gemini models reject tool schemas that include an empty `parameters: { "type": "object", "properties": {} }` block for zero-argument functions, enabling `strip_empty_tool_parameter_objects: true` causes the adapter to strip the `parameters` key from parameterless tool definitions prior to dispatch [cite: 21]. On vLLM deployments using the `hermes` `--tool-call-parser` (standard for Qwen3 models), non-streaming tool calls succeed, but setting `stream: true` triggers a persistent bug (open since vLLM v0.15.1) where raw `<tool_call>...</tool_call>` XML leaks into `delta.content` with `finish_reason: "stop"` instead of populating the OpenAI `tool_calls` array [cite: 8, 9]. When `enable_xml_tool_call_stream_fallback: true` is active, the client wraps the SSE stream in a state-machine parser (`TextToolCallParser`) that extracts inline XML tool blocks and synthesizes structured tool call events [cite: 9]. Similarly, on GWDG KISSKI (`chat-ai.academiccloud.de/v1`), where platform tools function only on GWDG-hosted open-weight models and fail on external commercial routes, the resolver marks hosted tools `"unsupported"` whenever a KISSKI model's `hosted_by` metadata indicates an external third-party provider [cite: 3, 32, 35].

### Normalizing Structured Output Enforcement

When a workflow step declares a required JSON Schema output, the normalization layer selects the highest-reliability enforcement mechanism supported by the target's `ResolvedCapabilityManifest` across four fallback tiers [cite: 6, 12, 22, 42]. The primary tier, **Native Constrained Grammar Decoding (`native_constrained_grammar`)**, is selected when targeting Anthropic models with `capabilities.structured_outputs.supported == true`, OpenAI models supporting `response_format: { type: "json_schema", strict: true }`, Gemini `responseSchema`, Ollama `format: <JSONSchema>`, or vLLM with `GUIDED_DECODING_BACKEND` (`outlines`) [cite: 6, 8, 12, 16, 22]. Before dispatch, a pre-flight JSON Schema Canonicalizer rewrites the step's schema to satisfy provider-specific grammar rules, such as recursively injecting `"additionalProperties": false` for OpenAI strict mode.

When an endpoint rejects schema-level grammar constraints but accepts syntactic JSON mode (`response_format: { type: "json_object" }` or Ollama `format: "json"`), the adapter falls back to the second tier, **Syntactic JSON Mode with Prompt Injection (`json_object_mode`)** [cite: 22]. Because Ollama and OpenAI require the prompt itself to explicitly instruct the model to emit JSON when operating in JSON mode—otherwise Ollama models may generate unbounded whitespace—the adapter automatically appends a deterministic developer instruction embedding the serialized JSON Schema and validates the returned payload client-side [cite: 22, 69]. For models where `client_functions` is `"supported"` but `structured_output` is `"unsupported"` or `"unknown"`, the third tier applies **Strict Tool-Call Emulation (`tool_call_emulation`)**, wrapping the target JSON Schema as the `inputSchema` of a synthetic `__workflow_return_structured_output` function and forcing tool selection.

Finally, the fourth tier addresses **Structured Output over ACP Agents (`mcp_submit_tool_injection`)** [cite: 42, 46, 50]. Because ACP `session/prompt` defaults to returning user-readable Markdown text and performs autonomous codebase edits rather than accepting a wire-level `response_format` schema parameter, structured output cannot be enforced via HTTP request flags on CLI agents like Claude Code or Codex [cite: 4, 50]. Instead, the workflow orchestrator dynamically attaches a lightweight local `stdio` MCP server during `session/new` exposing a single tool: `submit_workflow_step_output(payload: <StepJSONSchema>)` [cite: 42, 46]. The prompt instructs the agent to invoke `submit_workflow_step_output` as its final action. The ephemeral MCP server validates the payload against the schema directly inside the tool handler: if validation fails, the MCP tool returns the exact validation error to the agent so the agent self-corrects within its turn; once validation succeeds, the orchestrator captures the verified structured payload directly from the MCP callback server [cite: 4, 42, 46].

| Capability Dimension | OpenAI (`/v1/responses` & `/chat/completions`) | Anthropic (`/v1/messages`) | Google Gemini (`/v1beta/models`) | Ollama (`/api/chat` & `/api/show`) | vLLM & Academic Cloud (`chat-ai.academiccloud.de/v1`) | ACP Agents (`session/prompt` & `session/new`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Deliberative Control Parameter** | `reasoning_effort`: `"low" \| "medium" \| "high"` [cite: 12, 16] | `thinking: { type: "enabled", budget_tokens: N }` or `effort` [cite: 6] | `thinkingConfig` (enabled when `thinking: true` in model info) [cite: 14] | `think: true \| false` (validated via `thinking.values` in `/api/show`) [cite: 13] | Model-specific; requires server `REASONING_PARSER` or client `<think>` tag extraction [cite: 8] | Controlled via agent session config (`SessionConfigChoice`) or CLI flags [cite: 43, 44] |
| **Deliberative Trace Delivery** | Billed in usage; summary or redacted items on `/v1/responses` [cite: 16, 18] | Dedicated `thinking` content blocks + `clear_thinking_20251015` [cite: 6] | Separate thought part in candidate content when requested [cite: 14] | Separate `message.thinking` field when `renderer_parser` active [cite: 13] | Separate field if `REASONING_PARSER` set; otherwise inline `<think>` tags in `content` [cite: 8] | Streamed via `session/update` notifications carrying thought content [cite: 4, 45] |
| **Tool Use & MCP Attachment** | Client `tools[]` + hosted `code_interpreter`, `web_search` on `/v1/responses` only [cite: 16] | Client `tools[]`, `server_tools`, `code_execution`, `/v1/skills`, `clear_tool_uses_20250919` [cite: 6] | `functionDeclarations[]` (**Must strip `parameters` object if empty**) [cite: 21] | `tools[]` array (verified via `"tools"` in `/api/show` `capabilities[]`) [cite: 13, 22, 23] | OpenAI `tools[]` (**Must wrap stream with XML fallback parser for `hermes` bug**) [cite: 8, 9] | Pass MCP servers in `session/new` (`stdio` always; `http`/`sse` if in `mcpCapabilities`) [cite: 42] |
| **Structured Output Strategy** | `response_format: { type: "json_schema", strict: true }` (requires `additionalProperties: false`) [cite: 12, 16] | Native `structured_outputs` capability or forced single-tool input schema [cite: 6] | `generationConfig.responseSchema` (OpenAPI 3.0 subset) [cite: 14] | `format: <JSONSchema>` (or `format: "json"` + mandatory prompt JSON instruction) [cite: 22, 69] | `response_format` via `GUIDED_DECODING_BACKEND=outlines` or tool-call fallback [cite: 8] | Inject ephemeral `stdio` MCP server with `submit_workflow_step_output(schema)` tool [cite: 42, 46, 50] |
| **Sampling & Lifecycle Guards** | Check `shutdown_date` in `/v1/models`; omit `temperature` on reasoning models [cite: 2, 12] | Check `lifecycle != "retired"`; **never send both `temperature` and `top_p` on Claude 4+** [cite: 6, 7] | Clamp `temperature <= maxTemperature`; omit `topK` if empty in `/v1beta/models` [cite: 14] | Read default `num_ctx` from `/api/show` `parameters`; probe max output on Cloud [cite: 13, 23] | Enforce `max_model_len` from `/v1/models` as hard total token ceiling [cite: 8, 9, 27] | Refresh OAuth tokens (`CLAUDE_CODE_OAUTH_TOKEN` 1-yr token vs 8h session TTL) [cite: 49] |

---

## Architectural Synthesis and Recommendations

To ensure the research workflow application remains operational and self-healing across five years of provider evolution, capability discovery must be decoupled from application binary releases by combining an embedded baseline snapshot with asynchronous Stale-While-Revalidate synchronization against `https://models.dev/catalog.json`, the Robusta LiteLLM mirror (`https://api.robusta.dev/litellm/model_prices_and_context_window.json`), and `https://openrouter.ai/api/v1/models` [cite: 5, 10, 21, 52, 61]. Avoiding synchronous network fetches on startup and validating all ingested registry payloads against strict structural bounds prevents upstream registry syntax failures (such as the LiteLLM `562f0a0` incident) from cascading into workflow downtime [cite: 10, 58, 60].

Within the resolution engine, enforcing asymmetric precedence between external registries and live provider introspection resolves the tension between metadata completeness and runtime reality [cite: 9, 10]. External registries (matched via `canonical_model_id`) supply the intrinsic modality, tool-calling, and pricing metadata omitted by minimalist endpoints like OpenAI's `/v1/models` and vLLM, whereas live provider introspection (Anthropic `max_input_tokens` and `lifecycle`, Gemini `inputTokenLimit`, vLLM `max_model_len`, Ollama `/api/show` `num_ctx`, and ACP `mcpCapabilities`) holds absolute authority over runtime capacity ceilings and model retirement status [cite: 6, 9, 10, 12, 13, 14, 27].

Furthermore, maintaining strict epistemic separation between `"unknown"` (`null`) and `0.0` in budget and token arithmetic prevents unmapped models from corrupting cost estimation, reserving `0.0` strictly for verified local inference (Ollama) or authenticated fair-use academic allocations (such as GWDG KISSKI / AcademicCloud) [cite: 3, 10, 11, 23, 35]. When a workflow step requires a capability that remains `"unknown"` after live introspection, lazy 1-to-5-token micro-probes resolve the ambiguity empirically and cache the outcome by model digest, while stream-level adapters—stripping empty parameter objects for Gemini, extracting leaked `<tool_call>` and `<think>` XML tags on vLLM, and injecting ephemeral `stdio` MCP callback tools for structured output on ACP agents—absorb wire-level behavioral quirks [cite: 8, 9, 21, 23, 42]. Finally, locking every workflow step execution with a canonical SHA-256 `ResolvedCapabilityManifest` guarantees that even as providers deprecate models, reconfigure cluster KV caches, or update agent protocols over a five-year horizon, every historical research run preserves an immutable, auditable record of the exact capability assumptions under which its scientific outputs were generated [cite: 3, 7, 8, 10].

<!-- End of verbatim report body -->

## Captured citation map

- [cite: 1] Zed — Agent Client Protocol: <https://zed.dev/acp>
- [cite: 2] AI Assistant API - Distributed Unlimited Media Bridge: <https://dumbarr.com/api/ai/>
- [cite: 3] GWDG KISSKI Chat AI and SAIA - Free Inferencing: <https://freeinferencing.com/provider/gwdg_saia/>
- [cite: 4] Agent Client Protocol (ACP) - Agentic AI Knowledge Base: <https://agentic-ai.readthedocs.io/en/latest/Standards/agent-client-protocol/>
- [cite: 5] Models.dev - Raycast Store: <https://www.raycast.com/carlesandres/models-dev>
- [cite: 6] List Models - Claude API Reference: <https://platform.claude.com/docs/en/api/models/list>
- [cite: 7] claude-3-haiku-20240307 just started returning errors — here's what: <https://dev.to/flarecanary/claude-3-haiku-20240307-just-started-returning-errors-heres-what-happened-57he>
- [cite: 8] vLLM environment variables - Runpod Documentation: <https://docs.runpod.io/serverless/vllm/environment-variables>
- [cite: 9] vLLM Quirks | netclaw: <https://netclaw.dev/troubleshooting/vllm/>
- [cite: 10] Models.dev API: Routing, Pricing, and Capability Checks: <https://wavespeed.ai/blog/ai-api-pricing/models-dev-api-guide/>
- [cite: 11] catalog package - github.com/voocel/litellm/catalog - Go Packages: <https://pkg.go.dev/github.com/voocel/litellm/catalog>
- [cite: 12] List models | OpenAI API Reference: <https://developers.openai.com/api/reference/resources/models/methods/list>
- [cite: 13] Show model details - Ollama documentation: <https://docs.ollama.com/api-reference/show-model-details>
- [cite: 14] Models | Gemini API | Google AI for Developers: <https://ai.google.dev/api/models>
- [cite: 15] How to access the OpenAI API service through endpoints: <https://www.educative.io/answers/how-to-access-the-openai-api-service-through-endpoints>
- [cite: 16] OpenAI Language Models - Spice.ai Cloud Docs: <https://spice.ai/docs/building-blocks/model-providers/openai>
- [cite: 17] Feature Request: Machine-Readable Model Capabilities API - #5 by _j: <https://community.openai.com/t/feature-request-machine-readable-model-capabilities-api/1398256/5>
- [cite: 18] API Overview | OpenAI API Reference: <https://developers.openai.com/api/reference/overview>
- [cite: 19] Api models for a specific feature - OpenAI Developer Community: <https://community.openai.com/t/api-models-for-a-specific-feature/1128474>
- [cite: 20] issue: Auto-fetch models fails for Anthropic connection due to non: <https://github.com/open-webui/open-webui/issues/18929>
- [cite: 21] Environment Variables - HolmesGPT Documentation: <https://holmesgpt.dev/0.40.0/reference/environment-variables/>
- [cite: 22] ollama/docs/api.md at main - GitHub: <https://github.com/ollama/ollama/blob/main/docs/api.md>
- [cite: 23] pi-ollama-cloud · Packages - Pi coding agent: <https://pi.dev/packages/pi-ollama-cloud>
- [cite: 24] Using Ollama APIs to generate responses and much more [Part 3]: <https://geshan.com.np/blog/2025/02/ollama-api/>
- [cite: 25] Ollama Models API - Discover Amazon Bedrock Models via the: <https://stdapi.ai/api_ollama_models/>
- [cite: 26] In-Depth: Deploy with vLLM - Verda Documentation: <https://docs.verda.com/containers/tutorials/deploy-with-vllm-indepth/>
- [cite: 27] Deploying LLM inference on CPUs with Red Hat AI Inference - Red: <https://next.redhat.com/2026/10/06/deploying-llm-inference-on-cpu-with-red-hat-ai-inference/>
- [cite: 28] CoCo AI | Academic Cloud: <https://academiccloud.de/services/cocoai/>
- [cite: 29] Setting up AiChat with Academic Cloud (GWDG): <https://forum.dokuwiki.org/d/25728-setting-up-aichat-with-academic-cloud-gwdg>
- [cite: 30] Setting up your computer — SECAI LLM Training - GitHub Pages: <https://scads.github.io/secai_llm_training/00_setup/readme.html>
- [cite: 31] API Usage :: Documentation for HPC: <https://docs.hpc.gwdg.de/services/ai-services/arcana/api-usage/index.html>
- [cite: 32] Chat AI :: Documentation for HPC: <https://docs.hpc.gwdg.de/services/ai-services/chat-ai/index.html>
- [cite: 33] Institutional Access to AI Services - GWDG HPC Documentation: <https://docs.hpc.gwdg.de/start_here/using_ai_services/contracts_ai/index.html>
- [cite: 34] Components and implementations - MONAPipe: <https://textplus.pages.gwdg.de/collections/mona-pipe/getting_started/component_overview/>
- [cite: 35] AI-ToolLab: LLM API Access - AG: Generative KI: <https://gki.studiumdigitale.uni-frankfurt.de/ai-toollab-2-0/ai-toollab-llm-api-access/?lang=en>
- [cite: 36] Feature Request: Add support for Agent Client Protocol (ACP) #6686: <https://github.com/anthropics/claude-code/issues/6686>
- [cite: 37] The Agent Client Protocol Overview - Philschmid: <https://www.philschmid.de/acp-overview>
- [cite: 38] Zed ACP Guide: How to Use AI Agents Inside Your Editor - Kimi.ai: <https://www.kimi.ai/resources/zed-acp>
- [cite: 39] Copilot CLI ACP server - GitHub Docs: <https://docs.github.com/en/copilot/reference/copilot-cli-reference/acp-server>
- [cite: 40] ACP Streamable HTTP transport — implementation status, RFD: <https://github.com/QwenLM/qwen-code/issues/4782>
- [cite: 41] GitHub - agentclientprotocol/agent-client-protocol: <https://github.com/agentclientprotocol/agent-client-protocol>
- [cite: 42] session-setup.mdx - agentclientprotocol/agent-client-protocol - GitHub: <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/protocol/v1/session-setup.mdx>
- [cite: 43] CHANGELOG.md - agentclientprotocol/agent-client-protocol - GitHub: <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/CHANGELOG.md>
- [cite: 44] acpruntime package - github.com/saaskit-dev/acp-runtime-go - Go: <https://pkg.go.dev/github.com/saaskit-dev/acp-runtime-go>
- [cite: 45] Docs: prompt-turn page lists 5 SessionUpdate variants, schema v1: <https://github.com/agentclientprotocol/agent-client-protocol/issues/1694>
- [cite: 46] A Developer's Intro to the Agent Client Protocol (ACP) - Calum Murray: <https://www.calummurray.ca/blog/intro-to-acp>
- [cite: 47] Registry of agents implementing the Agent Client Protocol (ACP): <https://github.com/agentclientprotocol/registry>
- [cite: 48] auth-methods.mdx - agentclientprotocol/agent-client-protocol - GitHub: <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/rfds/auth-methods.mdx>
- [cite: 49] Anthropic subscription AI connections expire after ~8h: only ... - GitHub: <https://github.com/paperclipai/paperclip/issues/14182>
- [cite: 50] Agent Client Protocol: Introduction: <https://agentclientprotocol.com/get-started/introduction>
- [cite: 51] OpenRouter Models - Unified Access to 400+ AI Models: <https://openrouter.ai/docs/guides/overview/models>
- [cite: 52] Auto Sync New Models (Day-0 Launches) | liteLLM: <https://docs.litellm.ai/docs/proxy/sync_models_github>
- [cite: 53] GitHub - anomalyco/models.dev: An open-source database of AI: <https://github.com/anomalyco/models.dev>
- [cite: 54] Models.dev Makes Model Routing Feel Like Infrastructure: <https://www.developersdigest.tech/blog/models-dev-model-routing-infrastructure>
- [cite: 55] How Model Use Has Changed in 2025: <https://www.dbreunig.com/2025/12/19/how-model-use-has-changed-in-2025.html>
- [cite: 56] litellm/model_prices_and_context_window.json at main - GitHub: <https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json>
- [cite: 57] litellm-1/model_prices_and_context_window.json at ... - GitHub: <https://github.com/h2oai/litellm-1/blob/litellm_internal_staging/model_prices_and_context_window.json>
- [cite: 58] Incident Report: Invalid model cost map on main | liteLLM: <https://docs.litellm.ai/blog/model-cost-map-incident>
- [cite: 59] realtime-preview model_prices_and_context_window.json for Azure: <https://github.com/BerriAI/litellm/issues/9814>
- [cite: 60] [Bug]: on litellm import, an http request to ... - GitHub: <https://github.com/BerriAI/litellm/issues/10293>
- [cite: 61] OpenRouter API Base URL & OpenAI-Compatible Endpoints: <https://browsewiz.com/blog/expand-your-ai-assistant-with-custom-ai-chat-models-your-openai-api-compatible-services-guide>
- [cite: 62] For AI Crawlers (Text-Only) - OpenRouter: <https://openrouter.ai/for-ai>
- [cite: 63] SKILL - dmwasielewski: <https://www.dmwasielewski.me/braindump/11-AI-skills/meta-skills/openrouter/SKILL>
- [cite: 64] Multimodal Decisions: Images, Audio, and Video in the Decisions API: <https://openrouter.ai/docs/guides/community/multimodal-decisions>
- [cite: 65] Migrate to OpenRouter in One Prompt: <https://openrouter.ai/docs/cookbook/get-started/migrate-to-openrouter>
- [cite: 66] Anthropic API works via direct /v1/messages call, but OpenClaw: <https://github.com/openclaw/openclaw/issues/38465>
- [cite: 67] ScoreContent AI Writer – WordPress-Plugin: <https://de.wordpress.org/plugins/scorecontent-ai-writer/>
- [cite: 68] LLM provider configuration | TinyMCE Documentation: <https://www.tiny.cloud/docs/tinymce/latest/tinymceai-on-premises-providers/>
- [cite: 69] ollama/docs/api.md at main - GitHub: <https://github.com/ollama/ollama/blob/main/docs/api.md?plain=1>

## URLs in the public share data

- <http://googleusercontent.com/immersive_entry_chip/0>
- <http://googleusercontent.com/visual_element_1>
- <http://localhost:11434/api/tags>
- <http://localhost:11434/api/tags`>
- <https://academiccloud.de/services/>
- <https://academiccloud.de/services/cocoai/>
- <https://academiccloud.de/services/cocoai/#:~:text=Code%20Completion%20Service,We%20provide%20a%20documentation%20for%20the%20introduced%20usage%20with%20our%20service%20CoCo%2DAI%20here.>
- <https://agentclientprotocol.com/get-started/introduction>
- <https://agentclientprotocol.com/get-started/introduction#:~:text=Protocol%20%2A%20v1Latest,The%20default%20format%20for%20user%2Dreadable%20text%20is%20Markdown%2C%20which%20allows%20enough%20flexibility%20to%20represent%20rich%20formatting%20without%20requiring%20that%20the%20code%20editor%20is%20capable%20of%20rendering%20HTML.>
- <https://agentic-ai.readthedocs.io/en/latest/Standards/agent-client-protocol/>
- <https://agentic-ai.readthedocs.io/en/latest/Standards/agent-client-protocol/#:~:text=%2A%202.1%20Agent%20Harness,Zed%20%E2%80%94%20External%20Agents%20documentation%20%E2%80%94%20list%20of%20supported%20agents%20and%20setup%20instructions.>
- <https://ai.google.dev/api/models>
- <https://api.anthropic.com/v1/models>
- <https://api.anthropic.com/v1/models`>
- <https://api.openai.com/dashboard/models>
- <https://api.openai.com/dashboard/models`>
- <https://api.openai.com/v1/models>
- <https://api.openai.com/v1/models`>
- <https://api.robusta.dev/litellm/...>
- <https://api.robusta.dev/litellm/...`>
- <https://api.robusta.dev/litellm/model_prices_and_context_window.json>
- <https://api.robusta.dev/litellm/model_prices_and_context_window.json,>
- <https://api.robusta.dev/litellm/model_prices_and_context_window.json`>
- <https://api.robusta.dev/litellm/model_prices_and_context_window.json`,>
- <https://blog.ndepend.com/llm-chat-in-net-with-ichatclient-the-complete-guide/>
- <https://browsewiz.com/blog/expand-your-ai-assistant-with-custom-ai-chat-models-your-openai-api-compatible-services-guide>
- <https://browsewiz.com/blog/expand-your-ai-assistant-with-custom-ai-chat-models-your-openai-api-compatible-services-guide#:~:text=..,The%20full%20catalog%2C%20with%20the%20parameters%20each%20model%20supports%2C%20is%20at%20GET%20https%3A//openrouter.ai/api/v1/models%20%2C%20which%20needs%20no%20key.>
- <https://chat-ai.academiccloud.de/v1>
- <https://chat-ai.academiccloud.de/v1/arcanas/api/v1/openapi.json>
- <https://chat-ai.academiccloud.de/v1/arcanas/api/v1/openapi.json`>
- <https://chat-ai.academiccloud.de/v1/models>
- <https://chat-ai.academiccloud.de/v1/models`>
- <https://chat-ai.academiccloud.de/v1`>
- <https://community.onlyoffice.com/t/ai-plugin-loading-model-list-for-anthropic-fails/13552>
- <https://community.openai.com/t/api-models-for-a-specific-feature/1128474>
- <https://community.openai.com/t/api-models-for-a-specific-feature/1128474#:~:text=Models%20%7C%20OpenAI%20API,/v1/completions%20%28Legacy%29%20gpt%2D3.5%2Dturbo%2Dinstruct%2C%20davinci%2D002%2C%20babbage%2D002.>
- <https://community.openai.com/t/feature-request-machine-readable-model-capabilities-api/1398256/5>
- <https://community.openai.com/t/feature-request-machine-readable-model-capabilities-api/1398256/5#:~:text=Add%20a%20token%20limit%20attribute%20on%20api.openai.com/v1/models%20%C2%B7%20API%20%C2%B7%20api,Home%20%C2%B7%20Categories%20%C2%B7%20Guidelines%20%C2%B7%20Terms%20of%20Service%20%C2%B7%20Privacy%20Policy.>
- <https://community.openai.com/t/how-to-make-an-api-call-to-a-custom-gpt-model/491835>
- <https://de.wordpress.org/plugins/scorecontent-ai-writer/>
- <https://de.wordpress.org/plugins/scorecontent-ai-writer/#:~:text=Provider%3A%20OpenAI%20or%20Anthropic%20%28Claude%29%2C%20with%20a%20live%20model%20picker%20pulled%20from%20your%20own%20account,%2A%20Go%20to%20ScoreContent%20AI%20%E2%86%92%20Write.>
- <https://dev.to/_d7eb1c1703182e3ce1782/how-to-use-claude-api-complete-guide-for-developers-4ak3>
- <https://dev.to/flarecanary/claude-3-haiku-20240307-just-started-returning-errors-heres-what-happened-57he>
- <https://dev.to/flarecanary/claude-3-haiku-20240307-just-started-returning-errors-heres-what-happened-57he#:~:text=Anthropic%20retired%20Claude%20Haiku%203%20on%20April%2020%2C%202026,If%20claude%2Dhaiku%2D4%2D5%2D20251001%20disappears%20from%20that%20list%2C%20you%20want%20to%20know%20before%20your%20next%20deploy%2C%20not%20after.>
- <https://developer.cisco.com/docs/ai-defense-management/get-ai-validation-config/>
- <https://developers.openai.com/api/reference/overview>
- <https://developers.openai.com/api/reference/overview#:~:text=%2A%20API,%2A%20Streaming%20events.>
- <https://developers.openai.com/api/reference/resources/models/methods/list>
- <https://developers.openai.com/api/reference/resources/models/methods/list#:~:text=%2A%20API,formatdate.>
- <https://dl-wiso.blogs.uni-hamburg.de/datenschutzkonforme-und-kostenlose-ki-anwendungen-fuer-die-wissenschaft/>
- <https://docs.github.com/en/copilot/reference/copilot-cli-reference/acp-server>
- <https://docs.github.com/en/copilot/reference/copilot-cli-reference/acp-server#:~:text=ACP%20support%20in%20GitHub%20Copilot%20CLI%20is%20in%20public%20preview%20and%20subject%20to%20change,The%20Agent%20Client%20Protocol%20%28ACP%29%20is%20a%20protocol%20that%20standardizes>
- <https://docs.hpc.gwdg.de/services/ai-services/arcana/api-usage/index.html>
- <https://docs.hpc.gwdg.de/services/ai-services/arcana/api-usage/index.html#:~:text=%2A%20Base%20Route,%2A%20JupyterHPC%20Agentic%20AI%20Environment.>
- <https://docs.hpc.gwdg.de/services/ai-services/chat-ai/index.html>
- <https://docs.hpc.gwdg.de/services/ai-services/chat-ai/index.html#:~:text=Details%20are%20on%20this%20page,For%20more%20detailed%20information%20about%20all%20our%20models%2C%20please%20refer%20to%20available%20models.>
- <https://docs.hpc.gwdg.de/services/ai-services/saia/index.html>
- <https://docs.hpc.gwdg.de/start_here/using_ai_services/contracts_ai/index.html>
- <https://docs.hpc.gwdg.de/start_here/using_ai_services/contracts_ai/index.html#:~:text=Contract%20Selection%20%2A%20All%20AI%20Services%20are%20integrated%20to%20Academic%20Cloud,Generally%2C%20it%20is%20your%20choice%20how%20to%20deploy%20our%20services%3A%20%2A%20Deployment%201%29%20Using%20the%20existing%20Web%20interface%20for%20end%20users%20%28such%20as%20chat%2Dai.academiccloud.de%20%29%20%2A%20Deployment%202%29%20Integrating%20AI%20APIs%20into%20services%20you%20deploy%20locally%20%28such%20as%20your%20own%20chat%20interface%29>
- <https://docs.litellm.ai/blog/model-cost-map-incident>
- <https://docs.litellm.ai/blog/model-cost-map-incident#:~:text=Summary%E2%80%8B%20A%20malformed%20JSON%20entry%20in%20model_prices_and_context_window,Bad%20commit%20identified%20and%20reverted%20%28~20%20minutes%29>
- <https://docs.litellm.ai/docs/proxy/sync_models_github>
- <https://docs.litellm.ai/docs/proxy/sync_models_github#:~:text=With%20auto%2Dsync%2C%20LiteLLM%20automatically%20pulls%20the%20latest%20model%20data%20from%20GitHub%27s%20model_prices_and_context_window,export%20LITELLM_MODEL_COST_MAP_URL%3D%22https%3A//raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json%22%20Use%20local%20model%20cost%20map%20only%20%28disables%20the%20remote%20fetch%20at%20startup%20and%20on%20reload%3B%20the%20bundled%20backup%20file%20is%20used%29%3A>
- <https://docs.ollama.com/api-reference/show-model-details>
- <https://docs.ollama.com/api-reference/show-model-details#:~:text=API%20Reference%20%2A%20Introduction,%7B%20%22parameters%22%3A%20%22temperature%200.7%5Cnnum_ctx%202048%22%2C%20%22license%22%3A%20%22Gemma%20Terms%20of%20Use%20%5Cn%5CnLast%20modified%3A%20February%2021%2C%202024...%22%2C%20%22%20capabilities%22%3A%20%5B%20%22completion%22%2C%20%22thinking%22%2C%20%22vision%22%20%5D%2C%20%22thinking%22%3A%20%7B%20%22values%22%3A%20%5B%20false%2C%20true%20%5D%2C%20%22default%22%3A%20true%20%7D%2C%20%22modified_at%22%3A%20%222025%2D08%2D14T15%3A49%3A43.634137516%2D07%3A00%22%2C%20%22details%22%3A%20%7B%20%22parent_model%22%3A%20%22%22%2C%20%22format%22%3A%20%22gguf%22%2C%20%22family%22%3A%20%22gemma4%22%2C%20%22families%22%3A%20%5B%20%22gemma4%22%20%5D%2C%20%22parameter_size%22%3A%20%228.0B%22%2C%20%22quantization_level%22%3A%20%22>
- <https://docs.openclaw.ai/providers/openai/setup>
- <https://docs.opennebula.io/7.4/solutions/ai_factory_blueprints/direct_ai_execution/llm_inference_certification/>
- <https://docs.runpod.io/serverless/vllm/environment-variables>
- <https://docs.runpod.io/serverless/vllm/environment-variables#:~:text=Environment%20variables%20let%20you%20configure%20your%20vLLM%20workers%20without%20rebuilding%20your%20Docker%20image,False.>
- <https://docs.verda.com/containers/tutorials/deploy-with-vllm-indepth/>
- <https://docs.verda.com/containers/tutorials/deploy-with-vllm-indepth/#:~:text=%2A%20Prerequisites,In%20depth%3A%20deploy%20with%20SGLang.>
- <https://docs.vllm.ai/en/latest/examples/pooling/classify/>
- <https://docs.vllm.ai/en/latest/examples/pooling/embed/>
- <https://docs.vllm.ai/en/stable/examples/pooling/reward/>
- <https://dumbarr.com/api/ai/>
- <https://dumbarr.com/api/ai/#:~:text=GET%20/ai/settings,Sessions%3A>
- <https://fonts.gstatic.com/s/googlesans/v58/4UaRrENHsxJlGDuGo1OIlJfC6l_24rlCK1Yo_Iq2vgCI.woff2>
- <https://forum.dokuwiki.org/d/25728-setting-up-aichat-with-academic-cloud-gwdg>
- <https://forum.dokuwiki.org/d/25728-setting-up-aichat-with-academic-cloud-gwdg#:~:text=PHP%20is%20version%208.4,Does%20anyone%20have%20experience%20setting%20this%20up%3F>
- <https://freeinferencing.com/provider/gwdg_saia/>
- <https://freeinferencing.com/provider/gwdg_saia/#:~:text=GWDG%20KISSKI%20Chat%20AI%20and%20SAIA,Ffreeinferencing.>
- <https://generativelanguage.googleapis.com/v1beta/models>
- <https://generativelanguage.googleapis.com/v1beta/models`>
- <https://geshan.com.np/blog/2025/02/ollama-api/>
- <https://geshan.com.np/blog/2025/02/ollama-api/#:~:text=Click%20to%20expand%21%20%2A%20Quick%20review%20of%20the%20Ollama%20series,Below%20is%20an%20example%20call%20to%20the%20show%20model%20information%20endpoint%20without%20the%20verbose%20flag%20for%20the%20smollm2%3A135m%20model%2C%20some%20fields%20have%20been%20truncated%20for%20brevity%3A%20%7B>
- <https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json>
- <https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json#:~:text=Repository%20navigation%20%2A%20Code,Download%20raw%20file.>
- <https://github.com/BerriAI/litellm/issues/10293>
- <https://github.com/BerriAI/litellm/issues/10293#:~:text=%5BBug%5D%3A%20on%20litellm%20import%2C%20an%20http%20request%20to%20model_prices_and_context_window,Line%20377%20in%202290250.>
- <https://github.com/BerriAI/litellm/issues/9814>
- <https://github.com/BerriAI/litellm/issues/9814#:~:text=Repository%20navigation%20%2A%20Code,No%20branches%20or%20pull%20requests.>
- <https://github.com/QwenLM/qwen-code/issues/4782>
- <https://github.com/QwenLM/qwen-code/issues/4782#:~:text=The%20Solution,DragonnZhang.>
- <https://github.com/agentclientprotocol>
- <https://github.com/agentclientprotocol/agent-client-protocol>
- <https://github.com/agentclientprotocol/agent-client-protocol#:~:text=GitHub%20%2D%20agentclientprotocol/agent%2Dclient%2Dprotocol%3A%20A%20protocol%20for%20connecting%20any%20editor%20to%20any%20agent%20%C2%B7%20GitHub,You%20affirm%20that%20you%20have%20the%20legal%20right%20to%20submit%20your%20work%2C%20that%20you%20are%20not%20including%20code%20you%20do%20not%20have%20rights%20to%2C%20and%20that%20you%20understand%20contributions%20are%20made%20without%20requiring%20a%20Contributor%20License%20Agreement%20%28CLA%29.>
- <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/CHANGELOG.md>
- <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/CHANGELOG.md#:~:text=%28unstable%29%20Add%20missing%20session%20capabilities%20builder%20method%20%28%23380%29%3B%20%28unstable%29%20Add%20copy%20to%20SessionConfigOptionCategory%20%28%23368%29,%28rfd%29%20Session%20Config>
- <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/protocol/v1/session-setup.mdx>
- <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/protocol/v1/session-setup.mdx#:~:text=description,Clients%20MAY%20use%20this%20ability%20to%20provide%20tools%20directly%20to%20the%20underlying%20language%20model%20by%20including%20their%20own%20MCP%20server.>
- <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/rfds/auth-methods.mdx>
- <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/rfds/auth-methods.mdx#:~:text=Revision%20history%20%C2%B7%202026%2D08%2D20%3A%20Moved%20terminal%20authentication%20to%20Completed%20and%20stabilized%20its%20v1%20and%20v2%20SDK%20types%2C%20schemas%2C%20capabilities%2C%20and%20protocol>
- <https://github.com/agentclientprotocol/agent-client-protocol/discussions/1224>
- <https://github.com/agentclientprotocol/agent-client-protocol/issues/1694>
- <https://github.com/agentclientprotocol/agent-client-protocol/issues/1694#:~:text=prose%20docs%20at%20agentclientprotocol.com,sessionUpdate%20values%20for%20session/update%20notifications%3A%20plan%20%2C%20agent_message_chunk%20%2C%20tool_call%20%2C%20tool_call_update%20%2C%20usage_update.>
- <https://github.com/agentclientprotocol/python-sdk>
- <https://github.com/agentclientprotocol/registry>
- <https://github.com/agentclientprotocol/registry#:~:text=Registry%20of%20agents%20implementing%20the%20Agent%20Client%20Protocol%2C%20ACP,Authentication%20Required%3A%20This%20registry%20maintains%20a%20curated%20list%20of%20agents%20that%20support%20user>
- <https://github.com/agentclientprotocol/registry`>
- <https://github.com/anomalyco/models.dev>
- <https://github.com/anomalyco/models.dev#:~:text=Repository%20files%20navigation,Open%20a%20PR%20with%20a%20clear%20description.>
- <https://github.com/anthropics/claude-code/issues/6686>
- <https://github.com/anthropics/claude-code/issues/6686#:~:text=Additional%20context,js%22%29%3B%20%2A%20Works%20until%20you%20reinstall%20with%20npm%20i%20%2Dg%20%40zed%2Dindustries/claude%2Dcode%2Dacp.>
- <https://github.com/h2oai/litellm-1/blob/litellm_internal_staging/model_prices_and_context_window.json>
- <https://github.com/h2oai/litellm-1/blob/litellm_internal_staging/model_prices_and_context_window.json#:~:text=litellm%2D1/model_prices_and_context_window,Download%20raw%20file.>
- <https://github.com/multicloudlab/litellm/blob/main/model_prices_and_context_window.json>
- <https://github.com/ollama/ollama/blob/main/docs/api.md>
- <https://github.com/ollama/ollama/blob/main/docs/api.md#:~:text=JSON%20mode,Examples.>
- <https://github.com/ollama/ollama/blob/main/docs/api.md?plain=1>
- <https://github.com/ollama/ollama/blob/main/docs/api.md?plain=1#:~:text=The%20model%20will%20generate%20a%20response%20that%20matches%20the%20schema,%60%60%60json%20%7B%20%22models%22%3A%20%5B%20%7B%20%22name%22%3A%20%22deepseek%2Dr1%3Alatest%22%2C%20%22model%22%3A%20%22deepseek%2Dr1%3Alatest%22%2C%20%22modified_at%22%3A%20%222025%2D05%2D10T08%3A06%3A48.639712648%2D07%3A00%22%2C%20%22size%22%3A%204683075271%2C%20%22digest%22%3A%20%220a8c266910232fd3291e71e5ba1e058cc5af9d411192cf88b6d30e92b6e73163%22%2C%20%22details%22%3A%20%7B%20%22parent_model%22%3A%20%22%22%2C%20%22format%22%3A%20%22gguf%22%2C%20%22family%22%3A%20%22qwen2%22%2C%20%22families%22%3A%20%5B>
- <https://github.com/ollama/ollama/issues/10286>
- <https://github.com/open-webui/open-webui/issues/18929>
- <https://github.com/open-webui/open-webui/issues/18929#:~:text=Expected%20Behavior,Using%20%22display_name%22%20as%20the%20model%20name%20when%20available%2C%20falling%20back%20to%20id%20.>
- <https://github.com/openclaw/openclaw/issues/38465>
- <https://github.com/openclaw/openclaw/issues/38465#:~:text=Response%3A%20%7B%22model%22%3A%22claude%2Dsonnet%2D4%2D6%22%2C%20..,curl%20https%3A//api.anthropic.com/v1/models%20%5C%20%2D%2Dheader%20%22x%2Dapi%2Dkey>
- <https://github.com/paperclipai/paperclip/issues/14182>
- <https://github.com/paperclipai/paperclip/issues/14182#:~:text=Reproduce%20%2A%20Sign%20in%20to%20Claude%20Code%20on%20the%20host%20%28subscription%20account%29,%2A%20Terminate%20the%20old%20bound%20agents%20and%20move%20their%20open%20issues%20to%20the%20new%20ones.>
- <https://github.com/sciknoworg/llm-atlas>
- <https://github.com/simonw/llm/blob/main/llm/default_plugins/openai_models.py>
- <https://gki.studiumdigitale.uni-frankfurt.de/ai-toollab-2-0/ai-toollab-llm-api-access/?lang=en>
- <https://gki.studiumdigitale.uni-frankfurt.de/ai-toollab-2-0/ai-toollab-llm-api-access/?lang=en#:~:text=%F0%9F%94%91%20Requesting%20API%20Access%20%2A%20Meet%20the%20requirements%3A%20You%20must%3A%20have%20a%20valid%20HRZ%20account,%2A%20input_cost_per_token%20/%20output_cost_per_token%20%3A%20Cost%20structure%20%280%20%3D%20free%29>
- <https://holmesgpt.dev/0.40.0/reference/environment-variables/>
- <https://holmesgpt.dev/0.40.0/reference/environment-variables/#:~:text=TOOL_SCHEMA_NO_PARAM_OBJECT_IF_NO_PARAMS,Example%3A>
- <https://hysenlabs.com/projects/anomalyco-models-dev>
- <https://json-schema.org/draft/2020-12/schema>
- <https://leadgenjay.com/skills/cold-email-quickstart>
- <https://lh3.googleusercontent.com/gg/AJWXcNcbMDQkeB9IDlOZnISvrH6AhTImhTexm47oRI4T8YHQF_AsOAdvqJl-oZua2hhGxcxMhDX5vqGde44fmNExQiHy_Wwn3qCEIvhLOXuexpeNlmX6U5MRzjankgvrD7LmwqnvmkwEtz9jTK-CM-KP0wugWpOfN3L4tOnldUx63LePif0xs0FG=mp2>
- <https://lh3.googleusercontent.com/gg/AJWXcNcbMDQkeB9IDlOZnISvrH6AhTImhTexm47oRI4T8YHQF_AsOAdvqJl-oZua2hhGxcxMhDX5vqGde44fmNExQiHy_Wwn3qCEIvhLOXuexpeNlmX6U5MRzjankgvrD7LmwqnvmkwEtz9jTK-CM-KP0wugWpOfN3L4tOnldUx63LePif0xs0FG=s0>
- <https://lh3.googleusercontent.com/gg/AJWXcNfdV3a5mlSdnmXgPLdfSUdTR8IYZh-V7n5O0yyY6DyMmUxT4vMpvwcgq5ooKE0-A-Vi7XZRf_55wpvi9nCyYD30kS_b8fZPmTgq3cdIQJqpLrlZV84vZXy-KyR-E50VvR8BAQaMcA__dMjRnraWm78ysF5ikC_cIsTXIAK1mm6xdWekjGFZ=mp2>
- <https://lh3.googleusercontent.com/gg/AJWXcNfdV3a5mlSdnmXgPLdfSUdTR8IYZh-V7n5O0yyY6DyMmUxT4vMpvwcgq5ooKE0-A-Vi7XZRf_55wpvi9nCyYD30kS_b8fZPmTgq3cdIQJqpLrlZV84vZXy-KyR-E50VvR8BAQaMcA__dMjRnraWm78ysF5ikC_cIsTXIAK1mm6xdWekjGFZ=s0>
- <https://lh3.googleusercontent.com/gg/AJWXcNfv9AMgEGsOguCxHiLi606kHRiNfsUq00NPIngi6tM-TivjYZb7lSz8GbxiwubuV5pbsQVYqsYuTUnQJHwxgCBoXEId9UpA-NjEppwhqlHnnLQ0j89F_Gq8dQnI45BcsPRClMGdXXaq2kBdmtEDOrMF07LBVT59Hcp103cXL_OLC92A-nal=s1200>
- <https://models.dev>
- <https://models.dev/>
- <https://models.dev/api.json>
- <https://models.dev/api.json`>
- <https://models.dev/catalog.json>
- <https://models.dev/catalog.json,>
- <https://models.dev/catalog.json`>
- <https://models.dev/catalog.json`,>
- <https://models.dev/models.json>
- <https://models.dev/models.json`>
- <https://models.dev`>
- <https://netclaw.dev/troubleshooting/vllm/>
- <https://netclaw.dev/troubleshooting/vllm/#:~:text=On%20this%20page%20%2A%20Overview,%2A%20vLLM%20streaming%20tool%2Dcall%20bug%20%28hermes%20parser%29%20%E2%80%94%20open%20issue%20tracking%20XML%20leakage%20in%20streaming%20mode.>
- <https://next.redhat.com/2026/10/06/deploying-llm-inference-on-cpu-with-red-hat-ai-inference/>
- <https://next.redhat.com/2026/10/06/deploying-llm-inference-on-cpu-with-red-hat-ai-inference/#:~:text=..,Open%20WebUI%20provides%20an%20intuitive%2C%20self%2Dhosted%20chat%20interface%20for%20your%20vLLM%20deployments.>
- <https://nextautomationengineer.com/blog/verify-and-use-your-claude-api-key>
- <https://nextwork.ai/projects/70821c0b-d25b-4d99-8b03-6c1ad3c567ce>
- <https://ollama.com/v1/models>
- <https://ollama.com/v1/models`>
- <https://openrouter.ai/api/v1/models>
- <https://openrouter.ai/api/v1/models`>
- <https://openrouter.ai/docs/cookbook/get-started/migrate-to-openrouter>
- <https://openrouter.ai/docs/cookbook/get-started/migrate-to-openrouter#:~:text=%2D%20Validate%20chosen%20chat%20model%20slugs%20against%20%60https%3A//openrouter.ai/api/v1/models%60,Do%20not%20replace%20original%20JSON%20Schema%20parameters%20with%20generic>
- <https://openrouter.ai/docs/guides/community/multimodal-decisions>
- <https://openrouter.ai/docs/guides/community/multimodal-decisions#:~:text=output_modalities%3Ddecisions%26input_modalities%3Daudio%22%20%23%20Decisions%20models%20that%20take%20video%20curl%20%22https%3A//openrouter.ai/api/v1/models%3F%20output_modalities%3Ddecisions%26input_modalities%3Dvideo%22%20Each%20model%27s%20architecture,input_modalities%20in%20the%20response%20lists%20what%20it%20accepts.>
- <https://openrouter.ai/docs/guides/overview/models>
- <https://openrouter.ai/docs/guides/overview/models#:~:text=..,The%20Models%20API%20returns%20a%20standardized%20JSON%20response%20format%20that%20provides>
- <https://openrouter.ai/for-ai>
- <https://openrouter.ai/for-ai#:~:text=..,Its>
- <https://pi.dev/packages/pi-ollama-cloud>
- <https://pi.dev/packages/pi-ollama-cloud#:~:text=Dynamic%20model%20discovery%20%2D%20Fetches%20the%20full%20model%20list%20from%20ollama.com/v1/models%20%2C%20then%20fetches%20per%2Dmodel%20details%20via%20/api/show%20to%20determine%20capabilities%2C>
- <https://pkg.go.dev/github.com/narcoleptic-fox/goautogen/pkg/models/ollama>
- <https://pkg.go.dev/github.com/saaskit-dev/acp-runtime-go>
- <https://pkg.go.dev/github.com/saaskit-dev/acp-runtime-go#:~:text=..,const%20%28%20ProtocolVersion%20%3D%201%20ACPProtocolSourceRepo%20%3D%20%22https%3A//github.com/>
- <https://pkg.go.dev/github.com/voocel/litellm/catalog>
- <https://pkg.go.dev/github.com/voocel/litellm/catalog#:~:text=Details%20%2A%20Valid%20go.mod%20file,Vendors%20that%20charge%20more%20for%20long%20inputs%20price%20every%20token%20of%20such%20a%20call%20at%20a%20tier%27s%20rates.>
- <https://platform.claude.com/docs/en/api/models/list>
- <https://prismatic.io/docs/components/anthropic/>
- <https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json>
- <https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json`>
- <https://scads.github.io/secai_llm_training/00_setup/readme.html>
- <https://scads.github.io/secai_llm_training/00_setup/readme.html#:~:text=Ollama,as%20SCADSAI_API_KEY%20%2C%20BLABLADOR_API_KEY%20and/or%20KISSKI_API_KEY%20of%20your%20computer%20as%20explained%20on%20this%20page.>
- <https://schema.research-workflow.org/v1/resolved-capability-manifest.json>
- <https://spice.ai/docs/building-blocks/model-providers/openai>
- <https://spice.ai/docs/building-blocks/model-providers/openai#:~:text=%2A%20Federated%20SQL%20Query,Use%20the%20following%20configuration%3A%20models%3A%20%2D%20from%3A%20openai%3Amy_nim_model_id%20name%3A%20my_nim_model%20params%3A%20endpoint%3A%20https%3A//my_nim_host.com/v1%20openai_api_key%3A%20%24%7B%20secrets%3ASPICE_NIM_API_KEY%20%7D>
- <https://stdapi.ai/api_ollama_models/>
- <https://stdapi.ai/api_ollama_models/#:~:text=..,These%20are>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Facademiccloud.de%2Fservices%2Fcocoai%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Fget-started%2Fintroduction>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentic-ai.readthedocs.io%2Fen%2Flatest%2FStandards%2Fagent-client-protocol%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fai.google.dev%2Fapi%2Fmodels>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fbrowsewiz.com%2Fblog%2Fexpand-your-ai-assistant-with-custom-ai-chat-models-your-openai-api-compatible-services-guide>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fcommunity.openai.com%2Ft%2Fapi-models-for-a-specific-feature%2F1128474>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fcommunity.openai.com%2Ft%2Ffeature-request-machine-readable-model-capabilities-api%2F1398256%2F5>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fde.wordpress.org%2Fplugins%2Fscorecontent-ai-writer%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdev.to%2Fflarecanary%2Fclaude-3-haiku-20240307-just-started-returning-errors-heres-what-happened-57he>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdevelopers.openai.com%2Fapi%2Freference%2Foverview>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdevelopers.openai.com%2Fapi%2Freference%2Fresources%2Fmodels%2Fmethods%2Flist>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.github.com%2Fen%2Fcopilot%2Freference%2Fcopilot-cli-reference%2Facp-server>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.hpc.gwdg.de%2Fservices%2Fai-services%2Farcana%2Fapi-usage%2Findex.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.hpc.gwdg.de%2Fservices%2Fai-services%2Fchat-ai%2Findex.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.hpc.gwdg.de%2Fstart_here%2Fusing_ai_services%2Fcontracts_ai%2Findex.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.litellm.ai%2Fblog%2Fmodel-cost-map-incident>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.litellm.ai%2Fdocs%2Fproxy%2Fsync_models_github>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.ollama.com%2Fapi-reference%2Fshow-model-details>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.runpod.io%2Fserverless%2Fvllm%2Fenvironment-variables>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.verda.com%2Fcontainers%2Ftutorials%2Fdeploy-with-vllm-indepth%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdumbarr.com%2Fapi%2Fai%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fforum.dokuwiki.org%2Fd%2F25728-setting-up-aichat-with-academic-cloud-gwdg>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Ffreeinferencing.com%2Fprovider%2Fgwdg_saia%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgeshan.com.np%2Fblog%2F2025%2F02%2Follama-api%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2FBerriAI%2Flitellm%2Fblob%2Fmain%2Fmodel_prices_and_context_window.json>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2FBerriAI%2Flitellm%2Fissues%2F10293>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2FBerriAI%2Flitellm%2Fissues%2F9814>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2FQwenLM%2Fqwen-code%2Fissues%2F4782>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fagentclientprotocol%2Fagent-client-protocol>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fagentclientprotocol%2Fagent-client-protocol%2Fblob%2Fmain%2FCHANGELOG.md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fagentclientprotocol%2Fagent-client-protocol%2Fblob%2Fmain%2Fdocs%2Fprotocol%2Fv1%2Fsession-setup.mdx>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fagentclientprotocol%2Fagent-client-protocol%2Fblob%2Fmain%2Fdocs%2Frfds%2Fauth-methods.mdx>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fagentclientprotocol%2Fagent-client-protocol%2Fissues%2F1694>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fagentclientprotocol%2Fregistry>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fanomalyco%2Fmodels.dev>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fanthropics%2Fclaude-code%2Fissues%2F6686>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fh2oai%2Flitellm-1%2Fblob%2Flitellm_internal_staging%2Fmodel_prices_and_context_window.json>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Follama%2Follama%2Fblob%2Fmain%2Fdocs%2Fapi.md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Follama%2Follama%2Fblob%2Fmain%2Fdocs%2Fapi.md%3Fplain%3D1>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fopen-webui%2Fopen-webui%2Fissues%2F18929>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fopenclaw%2Fopenclaw%2Fissues%2F38465>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fpaperclipai%2Fpaperclip%2Fissues%2F14182>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgki.studiumdigitale.uni-frankfurt.de%2Fai-toollab-2-0%2Fai-toollab-llm-api-access%2F%3Flang%3Den>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fholmesgpt.dev%2F0.40.0%2Freference%2Fenvironment-variables%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fnetclaw.dev%2Ftroubleshooting%2Fvllm%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fnext.redhat.com%2F2026%2F10%2F06%2Fdeploying-llm-inference-on-cpu-with-red-hat-ai-inference%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fopenrouter.ai%2Fdocs%2Fcookbook%2Fget-started%2Fmigrate-to-openrouter>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fopenrouter.ai%2Fdocs%2Fguides%2Fcommunity%2Fmultimodal-decisions>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fopenrouter.ai%2Fdocs%2Fguides%2Foverview%2Fmodels>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fopenrouter.ai%2Ffor-ai>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fpi.dev%2Fpackages%2Fpi-ollama-cloud>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fpkg.go.dev%2Fgithub.com%2Fsaaskit-dev%2Facp-runtime-go>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fpkg.go.dev%2Fgithub.com%2Fvoocel%2Flitellm%2Fcatalog>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fplatform.claude.com%2Fdocs%2Fen%2Fapi%2Fmodels%2Flist>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fscads.github.io%2Fsecai_llm_training%2F00_setup%2Freadme.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fspice.ai%2Fdocs%2Fbuilding-blocks%2Fmodel-providers%2Fopenai>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fstdapi.ai%2Fapi_ollama_models%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Ftextplus.pages.gwdg.de%2Fcollections%2Fmona-pipe%2Fgetting_started%2Fcomponent_overview%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwavespeed.ai%2Fblog%2Fai-api-pricing%2Fmodels-dev-api-guide%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.calummurray.ca%2Fblog%2Fintro-to-acp>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.dbreunig.com%2F2025%2F12%2F19%2Fhow-model-use-has-changed-in-2025.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.developersdigest.tech%2Fblog%2Fmodels-dev-model-routing-infrastructure>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.dmwasielewski.me%2Fbraindump%2F11-AI-skills%2Fmeta-skills%2Fopenrouter%2FSKILL>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.educative.io%2Fanswers%2Fhow-to-access-the-openai-api-service-through-endpoints>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.kimi.ai%2Fresources%2Fzed-acp>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.philschmid.de%2Facp-overview>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.raycast.com%2Fcarlesandres%2Fmodels-dev>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.tiny.cloud%2Fdocs%2Ftinymce%2Flatest%2Ftinymceai-on-premises-providers%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fzed.dev%2Facp>
- <https://t0.gstatic.com/faviconV2?url=https://agentic-ai.readthedocs.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://ai.google.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://community.onlyoffice.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://de.wordpress.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://dev.to/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://developer.cisco.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://dumbarr.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://freeinferencing.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://platform.claude.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://prismatic.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://stdapi.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://wavespeed.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.developersdigest.tech/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.philschmid.de/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.verdent.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.youtube.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://browsewiz.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://developers.openai.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://docs.github.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://docs.opennebula.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://docs.verda.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://github.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://holmesgpt.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://leadgenjay.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://pi.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://www.datacamp.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://www.jetbrains.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://www.kimi.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://www.raycast.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://zed.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://academiccloud.de/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://agentclientprotocol.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://blog.ndepend.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://dl-wiso.blogs.uni-hamburg.de/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://docs.hpc.gwdg.de/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://docs.litellm.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://docs.runpod.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://models.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://next.redhat.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.analyticsvidhya.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.calummurray.ca/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.dbreunig.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.educative.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.itmz.uni-rostock.de/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.reddit.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.rz.uni-kiel.de/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.tiny.cloud/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://community.openai.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://docs.ollama.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://docs.openclaw.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://docs.vllm.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://forum.dokuwiki.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://geshan.com.np/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://gki.studiumdigitale.uni-frankfurt.de/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://hysenlabs.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://netclaw.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://nextautomationengineer.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://nextwork.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://openrouter.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://pkg.go.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://scads.github.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://spice.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://textplus.pages.gwdg.de/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://www.dmwasielewski.me/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://www.morphllm.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://textplus.pages.gwdg.de/collections/mona-pipe/getting_started/component_overview/>
- <https://textplus.pages.gwdg.de/collections/mona-pipe/getting_started/component_overview/#:~:text=This%20component%20implementation%20is%20based%20on%20LLM%20prompting,A%20list%20of%20available%20models%20for%20the%20GWDG%20LLM%20service%20is%20available%20here.>
- <https://wavespeed.ai/blog/ai-api-pricing/models-dev-api-guide/>
- <https://wavespeed.ai/blog/ai-api-pricing/models-dev-api-guide/#:~:text=json%20%2C%20and%20catalog,A%20catalog%20that%20tracks%20the%20fields%20used%20in%20routing%2C%20budget%20checks%2C%20and%20UI%20filtering%20is%20easier%20to%20keep%20honest.>
- <https://www.analyticsvidhya.com/blog/2026/03/a-guide-to-openrouter/>
- <https://www.calummurray.ca/blog/intro-to-acp>
- <https://www.calummurray.ca/blog/intro-to-acp#:~:text=Similarly%2C%20if%20I%20were%20to%20build%20my%20own%20agent%20and%20I%20wanted%20all%20the%20different%20IDEs%20to%20be%20able%20to%20use%20it%2C%20I%20would%20need%20to%20build%20an%20integration%20with%20each%20IDE,Link.>
- <https://www.datacamp.com/tutorial/openrouter>
- <https://www.dbreunig.com/2025/12/19/how-model-use-has-changed-in-2025.html>
- <https://www.dbreunig.com/2025/12/19/how-model-use-has-changed-in-2025.html#:~:text=From%20%27Naked%27%20Model%20Endpoints%20to%20Tool%2DUsing%2C%20Reasoning%20Environment%20Endpoints,json%20is%20a%20registry%20of%20all%20the%20models%20and%20inference%20providers%20you%20can%20call%20with%20LiteLLM.>
- <https://www.developersdigest.tech/blog/models-dev-model-routing-infrastructure>
- <https://www.developersdigest.tech/blog/models-dev-model-routing-infrastructure#:~:text=It%20stores%20provider%20and%20model%20data%20as%20TOML%20files%2C%20exposes%20an%20API%20at%20https%3A//models.dev/api.json%20%2C%20and%20uses%20model%20IDs%20that%20line%20up%20with%20AI%20SDK%20conventions,That>
- <https://www.dmwasielewski.me/braindump/11-AI-skills/meta-skills/openrouter/SKILL>
- <https://www.dmwasielewski.me/braindump/11-AI-skills/meta-skills/openrouter/SKILL#:~:text=Structured%20Outputs%3A%20Schema%2Dvalidated%20JSON%20responses,List%20Models%3A%20GET%20https%3A//openrouter.ai/api/v1/models%3B%20Generation%20Info%3A%20GET>
- <https://www.educative.io/answers/how-to-access-the-openai-api-service-through-endpoints>
- <https://www.educative.io/answers/how-to-access-the-openai-api-service-through-endpoints#:~:text=The%20response%20includes%20metadata%20to%20the%20specified%20model%20in%20the%20API%20request,GET%20https%3A//api.openai.com/v1/models/%7B>
- <https://www.itmz.uni-rostock.de/anwendungen/dienste-fuer-forschung/lehre/textgenerierungs-ki/>
- <https://www.jetbrains.com/acp/>
- <https://www.kimi.ai/resources/zed-acp>
- <https://www.kimi.ai/resources/zed-acp#:~:text=Get%20Kimi%20Code%20Read%20the%20Docs,Here%20are%20the%20common%20issues%20and%20their%20solutions%3A%20Issue.>
- <https://www.morphllm.com/agent-client-protocol>
- <https://www.philschmid.de/acp-overview>
- <https://www.philschmid.de/acp-overview#:~:text=The%20Agent%20Client%20Protocol%20Overview,Permission%20Request%20Flow.>
- <https://www.raycast.com/carlesandres/models-dev>
- <https://www.raycast.com/carlesandres/models-dev#:~:text=Models,%2A%20Quick%20access%20to%20provider%20documentation.>
- <https://www.reddit.com/r/ClaudeAI/comments/1n1lqeg/integrating_claude_code_with_the_agent_client/>
- <https://www.rz.uni-kiel.de/de/angebote/services-der-academic-cloud/chat-ai-academic-cloud>
- <https://www.tiny.cloud/docs/tinymce/latest/tinymceai-on-premises-providers/>
- <https://www.tiny.cloud/docs/tinymce/latest/tinymceai-on-premises-providers/#:~:text=Anthropic%20%2A%20JSON%20shape%3A%20%7B%20%22anthropic%22%3A%20%7B%20%22type%22%3A%20%22anthropic%22%2C%20%22apiKeys%22%3A%20%5B%22sk%2Dant%2DYOUR_KEY_HERE%22%5D%20%7D%20%7D%20json%20Copied%21%20%2A%20Reasoning%20models%3A%20Claude%204.x%20models%20%28Sonnet%204%2C%20Opus%204%29%20support%20extended%20thinking,Check%20Bedrock%20console%20%3E%20Model%20catalog%20before%20assuming.>
- <https://www.verdent.ai/guides/devtools/models-dev-for-developers>
- <https://www.youtube.com/watch?v=wXJl4IhIYVg>
- <https://zed.dev/acp>
- <https://zed.dev/acp#:~:text=Agent%20Client%20Protocol,Aug%2028%2C%202025.>
