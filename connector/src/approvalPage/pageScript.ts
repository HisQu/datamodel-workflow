/**
 * The approval page's script (connector.md TA-1), served as a file. Text from the server
 * (tool names, reviewers) is only ever set as `textContent`, never parsed as HTML. The
 * session lives in this origin's `localStorage`; the sign-in token arrives in the fragment
 * and is removed from the address bar before it is used.
 */
export const pageScript = `"use strict";
const sessionKey = "dmw-approval-session";
const root = document.getElementById("app");
const setAside = new Set();
let notice = null;
let lastShown = null;
const noticeMilliseconds = 15000;

function el(tag, attributes, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes || {})) {
    if (name === "onclick") node.addEventListener("click", value);
    else if (value !== null && value !== undefined && value !== false) node.setAttribute(name, value === true ? "" : String(value));
  }
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

/** Replaces the page's content; skips what is absent, as \`el\` does. */
function show(...children) {
  root.replaceChildren(el("div", {}, children));
}

async function call(method, path, body) {
  const headers = { "Content-Type": "application/json" };
  const session = localStorage.getItem(sessionKey);
  if (session) headers.Authorization = "Bearer " + session;
  const response = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body), credentials: "omit", cache: "no-store" });
  const data = await response.json().catch(() => ({}));
  return { status: response.status, data };
}

async function start() {
  // A sign-in link may name the part of the page to show: #unlock=<token>&section=agents.
  const match = /^#unlock=([A-Za-z0-9_-]+)(?:&section=(agents|approvals|keys))?$/.exec(location.hash);
  if (match) {
    history.replaceState(null, "", match[2] ? "/#" + match[2] : "/");
    const { status, data } = await call("POST", "/api/session", { token: match[1] });
    if (status === 200) localStorage.setItem(sessionKey, data.session);
    else notice = { problem: true, text: data.problem || "That sign-in link no longer works.", until: Date.now() + noticeMilliseconds };
  }
  await refresh();
  setInterval(() => { if (document.visibilityState === "visible" && localStorage.getItem(sessionKey)) refresh(); }, 5000);
}

/** Re-renders only when something changed, so open details and focus survive the polling. */
async function refresh(force) {
  if (!localStorage.getItem(sessionKey)) return renderLocked();
  const { status, data } = await call("GET", "/api/view");
  if (status === 401) { localStorage.removeItem(sessionKey); return renderLocked(); }
  if (status !== 200) return renderLocked(data.problem);
  const shown = JSON.stringify(data);
  if (force || shown !== lastShown || (notice && Date.now() > notice.until)) render(data);
}

/** back: where the notice leads afterwards, such as the step that asked (TR-B1b-03). */
async function act(path, body, done, back) {
  const { status, data } = await call("POST", path, body);
  if (status === 401) { localStorage.removeItem(sessionKey); return renderLocked(); }
  notice = status === 200 ? { text: done, back: back || null, until: Date.now() + noticeMilliseconds } : { problem: true, text: data.problem || "That did not work.", until: Date.now() + noticeMilliseconds };
  if (status === 200) render(data); else refresh(true);
}

function renderLocked(problem) {
  const message = el("p", { "aria-live": "polite" });
  const button = el("button", { class: "approve", type: "button", onclick: async () => {
    button.disabled = true;
    const { status, data } = await call("POST", "/api/sign-in-link", {});
    message.textContent = status !== 202 ? (data.problem || "The connector could not send a link.")
      : data.browser_opened ? "The connector opened a signed-in page in your browser. If none opened, use the link printed in the connector's window."
      : "The connector printed a one-time sign-in link in its window. Open that link in this browser.";
    setTimeout(() => { button.disabled = false; }, 10000);
  } }, "Sign in from this PC");
  show(
    header(),
    el("section", { class: "locked" },
      el("h2", {}, "This page is locked"),
      problem ? el("p", { class: "notice problem" }, problem) : null,
      notice ? el("p", { class: "notice" + (notice.problem ? " problem" : "") }, notice.text) : null,
      el("p", {}, "Only someone at this PC can open it. The connector sends a one-time sign-in link to this PC's browser; nobody else receives it."),
      el("div", { class: "actions" }, button),
      message,
    ),
  );
  notice = null;
}

function header() {
  return el("header", {},
    el("h1", {}, "DMW on this PC"),
    el("p", { class: "lock" }, el("strong", {}, "Only you, at this PC, decide what runs here."), " The DMW server and the web app cannot approve a tool or connect an agent; they can only ask."),
  );
}

function vouch(tool) {
  return el("p", { class: "vouch" + (tool.vouch.thin ? " thin" : "") }, tool.vouch.text);
}

/** The rows the terminal shows too; versions are set as references. */
function details(tool) {
  return el("dl", {}, tool.rows.map(([term, value]) => [el("dt", {}, term), el("dd", term === "Version" ? { class: "ref" } : {}, value)]));
}

/** Back to the Thread and step that asked, in the DMW web app. */
function backLink(url) {
  return el("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, "Back to the step");
}

/** Version, project, library, runtime and dependencies: there for whoever checks them, not in the way (P-I). */
function technicalDetails(tool) {
  return el("details", {}, el("summary", {}, "Details"), el("p", { class: "ref" }, tool.tool_name), details(tool));
}

/** One tool asking to run here: what it does, who vouches for it, and the decision, first (TR-B1b-03). */
function waitingSlip(request) {
  const ref = request.tool_ref;
  const name = request.description || request.tool_name;
  return el("article", { class: "slip", "aria-label": request.tool_name },
    el("h3", {}, name),
    vouch(request),
    el("div", { class: "actions" },
      el("button", { class: "approve", type: "button", onclick: () => act("/api/answer", { tool_ref: ref, answer: "approved" }, "Approved.", request.back_url) }, "Approve"),
      el("button", { class: "decline", type: "button", onclick: () => act("/api/answer", { tool_ref: ref, answer: "denied" }, "Declined. Steps that use it don't run on this PC.", request.back_url) }, "Decline"),
      el("button", { class: "later", type: "button", onclick: () => { setAside.add(ref); refresh(true); } }, "Later"),
    ),
    el("p", {}, backLink(request.back_url)),
    technicalDetails(request),
  );
}

/**
 * A library's other tools at once: a second choice, folded away, after the single request
 * (TR-B1b-03). Approving them answers a waiting request too, so the notice keeps its way back.
 */
function librarySlip(offer, waiting) {
  const answered = waiting.find((request) => offer.tools.some((tool) => tool.tool_ref === request.tool_ref));
  const tools = offer.tools.map((tool) => el("details", {},
    el("summary", {}, el("strong", {}, tool.description || tool.tool_name), " ", el("span", { class: "state" }, tool.answer === null ? "waiting" : tool.answer === "approved" ? "already approved" : "declined; stays declined")),
    vouch(tool),
    technicalDetails(tool),
  ));
  const versions = offer.unanswered + " tool" + (offer.unanswered === 1 ? "" : "s");
  return el("details", { class: "slip library", "aria-label": offer.name },
    el("summary", {}, "Approve all " + versions + " of " + offer.name + " at once"),
    el("p", {}, "Each is recorded on its own. Library version ", el("span", { class: "ref" }, offer.version), "."),
    tools,
    el("div", { class: "actions" },
      el("button", { class: "later", type: "button", onclick: () => act("/api/library", { version: offer.version }, "Approved " + versions + " of " + offer.name + ".", answered ? answered.back_url : null) }, "Approve all " + versions),
    ),
  );
}

const viaText = { terminal: "typed in the terminal", page: "on this page", library: "with its library version" };

function answerRow(record) {
  const button = record.answer === "approved"
    ? el("button", { class: "decline", type: "button", onclick: () => act("/api/answer", { tool_ref: record.tool_ref, answer: "denied" }, "Revoked " + record.tool_name + ". It does not run here until you ask again.") }, "Revoke")
    : el("button", { type: "button", onclick: () => act("/api/forget", { tool_ref: record.tool_ref }, record.tool_name + " will be asked again next time.") }, "Ask again");
  return el("tr", {},
    el("td", {}, el("strong", {}, record.tool_name), el("div", { class: "ref" }, record.tool_ref)),
    el("td", {}, el("span", { class: "answer-" + record.answer }, record.answer === "approved" ? "Approved" : "Declined"), el("div", { class: "note" }, viaText[record.via || "terminal"])),
    el("td", { class: "note" }, new Date(record.answered_at).toLocaleString(), record.note ? el("div", {}, record.note) : null),
    el("td", {}, button),
  );
}

const agentStateText = { off: "Off", ready: "Ready", not_installed: "Not installed", not_logged_in: "Sign-in needed", failed: "Not working" };

function megabytes(bytes) {
  return Math.round(bytes / 1e6) + " MB";
}

/** Claude Code's or Codex's program, bundled or the person's own, side by side; choosing the bundled one downloads it, shown with its size. */
function programChoice(agent) {
  const program = agent.program;
  if (!program) return null;
  const name = agent.title || agent.agent_id;
  const id = agent.agent_id;
  const bundled = program.bundled;
  const option = (choice, label, detail, available) => el("div", { class: "note" },
    program.choice === choice ? el("strong", {}, label + " (in use)") : label,
    detail ? " " + detail : null, " ",
    program.choice !== choice && available ? el("button", { class: "later", type: "button", onclick: () => act("/api/agents/program", { agent_id: id, program: choice }, name + ": " + label + " is in use.") }, "Use") : null);
  const download = program.choice === "bundled" && bundled && bundled.downloadable && !bundled.present
    ? (bundled.download === "downloading"
      ? el("div", { class: "note" }, "Downloading " + megabytes(bundled.received_bytes) + (bundled.size_bytes ? " of " + megabytes(bundled.size_bytes) : "") + "…")
      : el("div", { class: "note" },
        bundled.download === "failed" ? "Download failed: " + bundled.problem + " " : null,
        el("button", { class: "approve", type: "button", onclick: () => act("/api/agents/download", { agent_id: id }, "Downloading " + name + " " + bundled.version + "…") },
          "Download " + name + " " + bundled.version + (bundled.size_bytes ? " (" + megabytes(bundled.size_bytes) + ")" : ""))))
    : null;
  return [
    option("bundled", "Bundled", bundled ? bundled.version + (program.choice !== "bundled" && bundled.downloadable && !bundled.present && bundled.size_bytes ? ", download " + megabytes(bundled.size_bytes) : "") : "none for this system", bundled !== null),
    option("own", "Your install", program.own ? [program.own.version, program.own.path].filter(Boolean).join(", ") : "not found", program.own !== null),
    download,
  ];
}

/**
 * Tool approval (TA-3): the agent's own permission modes, by its own names; DMW's tools it runs
 * follow the same one. Beside its mode that never asks, the agent's own description of it is
 * its warning, shown as the agents show theirs.
 */
function permissionChoice(agent) {
  const permission = agent.permission;
  if (!permission) return null;
  const name = agent.title || agent.agent_id;
  return el("div", { class: "note", title: "DMW tools this agent runs ask as this mode does." }, "Tool approval: ",
    permission.chosen === null ? el("strong", {}, "as " + name + " opens") : null,
    permission.modes.map((mode) => el("div", { title: mode.description || null },
      permission.chosen === mode.value ? el("strong", {}, mode.name + " (in use)") : mode.name, " ",
      mode.value === permission.never_asks && mode.description ? el("span", { class: "warning" }, mode.description + " ") : null,
      permission.chosen !== mode.value ? el("button", { class: "later", type: "button", onclick: () => act("/api/agents/permission-mode", { agent_id: agent.agent_id, mode: mode.value }, name + ": " + mode.name + " from its next turn.") }, "Use") : null)));
}

/** One agent: its state, and connecting it here, never in connector.toml (F49). */
function agentRow(agent) {
  const name = agent.title || agent.agent_id;
  const id = agent.agent_id;
  const turn = (enabled) => el("button", { class: enabled ? "approve" : "later", type: "button", onclick: () => act("/api/agents/enabled", { agent_id: id, enabled }, name + (enabled ? " is on." : " is off. Threads no longer start turns on it here.")) }, enabled ? "Turn on" : "Turn off");
  const canSignIn = agent.state === "not_logged_in" || agent.state === "failed";
  return el("tr", {},
    el("td", {}, el("strong", {}, name), agent.version ? el("div", { class: "ref" }, "Version " + agent.version) : null, agent.title && agent.title !== id ? el("div", { class: "ref" }, id) : null,
      agent.program_path ? el("div", { class: "ref" }, (agent.ownership === "managed" ? "Managed by DMW: " : "Your install: ") + agent.program_path) : null,
      agent.adapter ? el("div", { class: "ref" }, "Adapter " + agent.adapter) : null),
    el("td", {}, el("span", { class: "agent-" + agent.state }, agent.signing_in ? "Signing in…" : agentStateText[agent.state] || agent.state),
      agent.compatibility === "incompatible" || agent.compatibility === "unknown" ? el("div", { class: "note" }, (agent.compatibility === "incompatible" ? "Can't run DMW turns: " : "Not confirmed yet: ") + agent.compatibility_detail) : null,
      agent.program_line ? el("div", { class: "note" }, agent.program_line, " ", agent.install_url ? el("a", { href: agent.install_url, target: "_blank", rel: "noopener noreferrer" }, "Open the install page") : null) : null,
      programChoice(agent),
      permissionChoice(agent),
      agent.state !== "ready" && agent.state !== "off" && agent.detail ? el("div", { class: "note" }, agent.detail) : null,
      agent.state !== "ready" && agent.state !== "off" && agent.hint ? el("div", { class: "note" }, agent.hint) : null),
    el("td", {}, el("div", { class: "actions" },
      canSignIn && !agent.signing_in ? el("button", { class: "approve", type: "button", onclick: () => act("/api/agents/sign-in", { agent_id: id }, "Finish signing in to " + name + " in the browser window that opened.") }, "Sign in") : null,
      agent.state === "off" ? turn(true) : turn(false),
    )),
  );
}

function agentsSection(view) {
  if (!view.agents || view.agents.length === 0) return null;
  return [el("h2", { id: "agents" }, "Agents on this PC"),
    el("p", {}, "Each agent signs in with its own account, only for DMW. Your other setups of it stay as they are. ",
      el("button", { class: "later", type: "button", onclick: () => act("/api/agents/check", {}, "Looking for the agents again…") }, "Check again")),
    el("table", { class: "answers" }, el("tbody", {}, view.agents.map(agentRow)))];
}

const providerNames = { anthropic: "Anthropic", gemini: "Gemini", openai: "OpenAI", openai_compatible: "OpenAI-compatible" };

/** One API key: who it is for, whether it is stored, and a field to store it, checked with the provider first. */
function keyRow(entry) {
  const providers = entry.providers.map((provider) => (providerNames[provider.api] || provider.api) + " (" + provider.host + ")").join(", ");
  const field = el("input", { type: "password", autocomplete: "off", spellcheck: "false", "aria-label": "Key for " + providers });
  const save = el("button", { class: "approve", type: "button", onclick: async () => {
    if (field.value.trim() === "") return;
    save.disabled = true;
    save.textContent = "Checking with the provider…";
    await act("/api/keys/save", { key_name: entry.key_name, key: field.value }, "Stored. " + providers + " can run now.");
  } }, entry.stored ? "Replace" : "Save");
  return el("tr", {},
    el("td", {}, el("strong", {}, providers), el("div", { class: "ref" }, entry.key_name)),
    el("td", {}, el("span", { class: entry.stored ? "agent-ready" : "agent-not_installed" }, entry.stored ? "Stored" : "No key yet")),
    el("td", {}, el("div", { class: "actions" }, field, save)));
}

function keysSection(view) {
  if (!view.api_keys || view.api_keys.length === 0) return null;
  return [el("h2", { id: "keys" }, "API keys on this PC"),
    el("p", {}, "A key stays on this PC, in its keychain. DMW checks it with the provider before it is stored; nothing is billed."),
    el("table", { class: "answers" }, el("tbody", {}, view.api_keys.map(keyRow)))];
}

/** Python tools: ready, or what DMW downloads for them (plan CI-4.6), in words for the person at this PC. */
function toolRuntimeRow(runtime) {
  const size = runtime.size_bytes ? " (" + megabytes(runtime.size_bytes) + ")" : "";
  const setUp = (label) => el("button", { class: "approve", type: "button", onclick: () => act("/api/tool-runtimes/download", { runtime: runtime.runtime }, "Setting up Python tools…") }, label);
  const state = {
    ready: ["agent-ready", "Ready", null, null],
    not_downloaded: ["agent-not_installed", "Not set up yet", "DMW downloads what they need" + size + " when the first one runs.", setUp("Set up now")],
    downloading: ["agent-not_installed", "Setting up…", "Downloading " + megabytes(runtime.received_bytes) + (runtime.size_bytes ? " of " + megabytes(runtime.size_bytes) : "") + "…", null],
    failed: ["agent-failed", "Not working", "The download failed: " + runtime.problem, setUp("Try again")],
    unavailable: ["agent-failed", "Not available", "DMW can't set them up on this system.", null],
  }[runtime.state];
  return el("tr", {},
    el("td", {}, el("strong", {}, "Python tools"), runtime.version ? el("div", { class: "ref" }, runtime.version) : null),
    el("td", {}, el("span", { class: state[0] }, state[1]), state[2] ? el("div", { class: "note" }, state[2]) : null),
    el("td", {}, el("div", { class: "actions" }, state[3])));
}

function toolRuntimesSection(view) {
  if (!view.tool_runtimes || view.tool_runtimes.length === 0) return null;
  return [el("h2", { id: "tool-runtimes" }, "Tools on this PC"),
    el("p", {}, "Tools that import your documents run in Python."),
    el("table", { class: "answers" }, el("tbody", {}, view.tool_runtimes.map(toolRuntimeRow)))];
}

let scrolledToHash = false;

function render(view) {
  lastShown = JSON.stringify(view);
  if (notice && Date.now() > notice.until) notice = null;
  const waiting = view.waiting.filter((request) => !setAside.has(request.tool_ref));
  const aside = view.waiting.length - waiting.length;
  show(
    header(),
    notice ? el("p", { class: "notice" + (notice.problem ? " problem" : ""), role: "status" }, notice.text, notice.back ? [" ", backLink(notice.back)] : null) : null,
    el("h2", { id: "approvals" }, view.waiting.length === 0 ? "Nothing waits for you" : view.waiting.length + " waiting"),
    waiting.length === 0 && aside === 0 ? el("p", { class: "empty" }, "When a step needs a tool this PC has not run, it shows up here.") : null,
    waiting.map(waitingSlip),
    aside > 0 ? el("p", {}, aside + " set aside for later. ", el("button", { class: "later", type: "button", onclick: () => { setAside.clear(); refresh(true); } }, "Show them")) : null,
    view.libraries.length > 0 ? view.libraries.map((offer) => librarySlip(offer, view.waiting)) : null,
    agentsSection(view),
    keysSection(view),
    toolRuntimesSection(view),
    el("h2", {}, "Your answers"),
    view.answers.length === 0 ? el("p", { class: "empty" }, "No answers yet.") : el("table", { class: "answers" }, el("tbody", {}, view.answers.map(answerRow))),
  );
  // A link to a part of the page (#agents, #approvals, #keys) goes there once.
  const section = { "#agents": "agents", "#approvals": "approvals", "#keys": "keys" }[location.hash];
  if (!scrolledToHash && section) {
    scrolledToHash = true;
    document.getElementById(section)?.scrollIntoView();
  }
}

start();
`;
