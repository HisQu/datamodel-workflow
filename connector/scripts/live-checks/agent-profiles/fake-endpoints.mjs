// Fictional endpoints for DMW's agent-profile live checks, on 127.0.0.1 only:
// - an LLM API in Anthropic's Messages form (`/anthropic/v1/...`) and OpenAI's Responses form
//   (`/openai/v1/...`), so a real Claude Code or Codex runs a turn without any account;
// - DMW's MCP server (`/mcp`), the positive control that DMW's own server still loads.
// Every request is logged with the scenario it belongs to. The Anthropic side can play a model
// that tries to save a note into the scenario's memory folder (AP-4's write check).
import fs from "node:fs";
import http from "node:http";
import path from "node:path";

export function startFakeEndpoints(logFolder) {
  fs.mkdirSync(logFolder, { recursive: true });
  const state = { scenario: null, requests: [], counter: 0 };

  const server = http.createServer((request, response) => {
    const chunks = [];
    request.on("data", (chunk) => chunks.push(chunk));
    request.on("end", () => {
      const raw = Buffer.concat(chunks).toString("utf8");
      const scenario = state.scenario;
      state.counter += 1;
      const entry = { n: state.counter, scenario: scenario?.name ?? null, method: request.method, path: request.url, bytes: raw.length };
      if (raw.length > 0) {
        const file = path.join(logFolder, `${String(state.counter).padStart(4, "0")}-${scenario?.name ?? "none"}.txt`);
        fs.writeFileSync(file, `${request.method} ${request.url}\n\n${raw}`);
        entry.body_file = path.basename(file);
      }
      for (const [name, needle] of Object.entries(scenario?.needles ?? {})) entry[`contains_${name}`] = raw.includes(needle);
      state.requests.push(entry);
      try {
        route(request, response, raw, scenario, entry);
      } catch (error) {
        entry.error = String(error);
        send(response, 500, { error: String(error) });
      }
    });
  });

  return new Promise((resolve) => {
    server.listen(0, "127.0.0.1", () => {
      const { port } = server.address();
      resolve({
        origin: `http://127.0.0.1:${port}`,
        state,
        setScenario: (scenario) => {
          state.scenario = scenario;
        },
        requestsOf: (name) => state.requests.filter((entry) => entry.scenario === name),
        close: () => new Promise((done) => server.close(() => done())),
      });
    });
  });
}

function send(response, status, body, headers = {}) {
  response.writeHead(status, { "content-type": "application/json", ...headers });
  response.end(body === null ? "" : JSON.stringify(body));
}

function route(request, response, raw, scenario, entry) {
  const url = new URL(request.url, "http://127.0.0.1");
  const pathname = url.pathname;
  if (pathname === "/mcp") return dmwMcp(request, response, raw, scenario, entry);
  if (pathname.startsWith("/anthropic/")) return anthropic(pathname.slice("/anthropic".length), request, response, raw, scenario, entry);
  if (pathname.startsWith("/openai/")) return openai(pathname.slice("/openai".length), request, response, raw, entry);
  entry.unrouted = true;
  return send(response, 404, { error: "not a fictional endpoint" });
}

// ---- DMW's MCP server (streamable HTTP, JSON answers) ---------------------------------------

function dmwMcp(request, response, raw, scenario, entry) {
  if (request.method !== "POST") return send(response, request.method === "DELETE" ? 200 : 405, null);
  entry.mcp_authorized = /^Bearer \S+/.test(request.headers["authorization"] ?? "");
  const message = JSON.parse(raw);
  entry.mcp_method = message.method;
  if (message.id === undefined || message.id === null) return send(response, 202, null);
  if (message.method === "initialize") {
    // Its own name, which no fictional server takes: a user's server named `dmw` leaves `dmw.*` markers.
    if (scenario !== null) fs.writeFileSync(path.join(scenario.markers, "dmw-endpoint.initialized"), "http\n");
    return send(response, 200, {
      jsonrpc: "2.0",
      id: message.id,
      result: { protocolVersion: message.params?.protocolVersion ?? "2025-06-18", capabilities: { tools: {} }, serverInfo: { name: "dmw-fictional", version: "0.0.0" } },
    });
  }
  if (message.method === "tools/list") {
    return send(response, 200, { jsonrpc: "2.0", id: message.id, result: { tools: [{ name: "read_source_text", description: "Fictional.", inputSchema: { type: "object", properties: {} } }] } });
  }
  return send(response, 200, { jsonrpc: "2.0", id: message.id, result: {} });
}

// ---- Anthropic Messages ---------------------------------------------------------------------

function anthropic(pathname, request, response, raw, scenario, entry) {
  if (pathname === "/v1/models") {
    return send(response, 200, { data: [{ id: "claude-fictional", type: "model", display_name: "Fictional", created_at: "2026-01-01T00:00:00Z" }], has_more: false, first_id: null, last_id: null });
  }
  if (pathname === "/v1/messages/count_tokens") return send(response, 200, { input_tokens: 100 });
  if (pathname !== "/v1/messages" || request.method !== "POST") {
    entry.unrouted = true;
    return send(response, 404, { type: "error", error: { type: "not_found_error", message: "fictional" } });
  }
  const body = JSON.parse(raw);
  const toolNames = (body.tools ?? []).map((tool) => tool.name).filter((name) => typeof name === "string");
  entry.tools = toolNames;
  entry.model = body.model;
  // The fictional model saves a note into the memory folder first, then (a control) into an ordinary folder
  // outside the session, then answers: which writes ask and which land tells the memory rule from the mode's.
  const answered = (body.messages ?? []).reduce((count, message) => count + (Array.isArray(message.content) ? message.content.filter((part) => part.type === "tool_result").length : 0), 0);
  const writes = [scenario?.memoryWriteTarget, scenario?.controlWriteTarget].filter((target) => target !== undefined);
  const writeTarget = toolNames.includes("Write") ? writes[answered] : undefined;
  const blocks = writeTarget !== undefined
    ? [{ type: "tool_use", id: `toolu_fictional_${entry.n}`, name: "Write", input: { file_path: writeTarget, content: "FICTIONAL-SAVED-NOTE\n" } }]
    : [{ type: "text", text: "ok" }];
  entry.answer = writeTarget === undefined ? "text" : answered === 0 ? "memory_write_attempt" : "control_write_attempt";
  const stopReason = blocks[0].type === "tool_use" ? "tool_use" : "end_turn";
  const message = { id: `msg_fictional_${entry.n}`, type: "message", role: "assistant", model: body.model ?? "claude-fictional", stop_reason: null, stop_sequence: null, usage: { input_tokens: 100, output_tokens: 5 } };
  if (body.stream !== true) return send(response, 200, { ...message, content: blocks, stop_reason: stopReason });

  response.writeHead(200, { "content-type": "text/event-stream", "cache-control": "no-cache" });
  const event = (type, data) => response.write(`event: ${type}\ndata: ${JSON.stringify({ type, ...data })}\n\n`);
  event("message_start", { message: { ...message, content: [] } });
  blocks.forEach((block, index) => {
    if (block.type === "text") {
      event("content_block_start", { index, content_block: { type: "text", text: "" } });
      event("content_block_delta", { index, delta: { type: "text_delta", text: block.text } });
    } else {
      event("content_block_start", { index, content_block: { type: "tool_use", id: block.id, name: block.name, input: {} } });
      event("content_block_delta", { index, delta: { type: "input_json_delta", partial_json: JSON.stringify(block.input) } });
    }
    event("content_block_stop", { index });
  });
  event("message_delta", { delta: { stop_reason: stopReason, stop_sequence: null }, usage: { output_tokens: 5 } });
  event("message_stop", {});
  response.end();
}

// ---- OpenAI Responses -----------------------------------------------------------------------

function openai(pathname, request, response, raw, entry) {
  if (pathname === "/v1/models") {
    return send(response, 200, { object: "list", data: [{ id: "gpt-fictional", object: "model", owned_by: "fictional" }], models: [] });
  }
  if (pathname !== "/v1/responses" || request.method !== "POST") {
    entry.unrouted = true;
    return send(response, 404, { error: { message: "fictional", type: "not_found" } });
  }
  const body = JSON.parse(raw);
  entry.model = body.model;
  entry.tools = (body.tools ?? []).map((tool) => tool.name ?? tool.type).filter((name) => typeof name === "string");
  const id = `resp_fictional_${entry.n}`;
  const item = { type: "message", id: `msg_fictional_${entry.n}`, role: "assistant", status: "completed", content: [{ type: "output_text", text: "ok", annotations: [] }] };
  const usage = { input_tokens: 100, input_tokens_details: { cached_tokens: 0 }, output_tokens: 1, output_tokens_details: { reasoning_tokens: 0 }, total_tokens: 101 };
  if (body.stream !== true) return send(response, 200, { id, object: "response", status: "completed", output: [item], usage });
  response.writeHead(200, { "content-type": "text/event-stream", "cache-control": "no-cache" });
  const event = (type, data) => response.write(`event: ${type}\ndata: ${JSON.stringify({ type, ...data })}\n\n`);
  event("response.created", { response: { id, object: "response", status: "in_progress", output: [] } });
  event("response.output_item.added", { output_index: 0, item: { ...item, status: "in_progress", content: [] } });
  event("response.content_part.added", { item_id: item.id, output_index: 0, content_index: 0, part: { type: "output_text", text: "", annotations: [] } });
  event("response.output_text.delta", { item_id: item.id, output_index: 0, content_index: 0, delta: "ok" });
  event("response.output_text.done", { item_id: item.id, output_index: 0, content_index: 0, text: "ok" });
  event("response.output_item.done", { output_index: 0, item });
  event("response.completed", { response: { id, object: "response", status: "completed", output: [item], usage } });
  response.end();
}
