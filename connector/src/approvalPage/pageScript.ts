import { pageTexts } from "./pageTexts.js";

/**
 * The approval page's script (connector.md TA-1), served as a file. Its words come from
 * pageTexts, in German when the browser prefers German, else English. Text from the server
 * (tool names, reviewers) is only ever set as `textContent`, never parsed as HTML. The
 * session lives in this origin's `localStorage`; the sign-in token arrives in the fragment
 * and is removed from the address bar before it is used.
 */
export const pageScript = `"use strict";
const texts = ${JSON.stringify(pageTexts)};
// The connector chose the language from the browser's Accept-Language and wrote it into the page.
const lang = document.documentElement.lang;
const words = texts[lang] || texts.en;
/** One text of the page, its {placeholders} filled in as text. */
function t(key, values) {
  return (words[key] || texts.en[key]).replace(/\\{(\\w+)\\}/g, (all, name) => (values && name in values ? String(values[name]) : all));
}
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
    else notice = { problem: true, text: data.problem || t("linkUsed"), until: Date.now() + noticeMilliseconds };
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

/** back: where the notice leads afterwards, such as the step that asked (TR-B1b-03); refused: the page's own words when it is refused. */
async function act(path, body, done, back, refused) {
  const { status, data } = await call("POST", path, body);
  if (status === 401) { localStorage.removeItem(sessionKey); return renderLocked(); }
  notice = status === 200 ? { text: done, back: back || null, until: Date.now() + noticeMilliseconds } : { problem: true, text: refused || data.problem || t("notWorked"), until: Date.now() + noticeMilliseconds };
  if (status === 200) render(data); else refresh(true);
}

function renderLocked(problem) {
  const message = el("p", { "aria-live": "polite" });
  const button = el("button", { class: "approve", type: "button", onclick: async () => {
    button.disabled = true;
    const { status, data } = await call("POST", "/api/sign-in-link", {});
    message.textContent = status !== 202 ? (data.problem || t("linkNotSent"))
      : data.browser_opened ? t("linkOpened")
      : t("linkPrinted");
    setTimeout(() => { button.disabled = false; }, 10000);
  } }, t("signIn"));
  show(
    header(),
    el("section", { class: "locked" },
      el("h2", {}, t("locked")),
      problem ? el("p", { class: "notice problem" }, problem) : null,
      notice ? el("p", { class: "notice" + (notice.problem ? " problem" : "") }, notice.text) : null,
      el("p", {}, t("lockedBody")),
      el("div", { class: "actions" }, button),
      message,
    ),
  );
  notice = null;
}

function header() {
  return el("header", {},
    el("h1", {}, t("title")),
    el("p", { class: "lock" }, el("strong", {}, t("lockLead")), t("lockRest")),
  );
}

function vouch(tool) {
  return el("p", { class: "vouch" + (tool.vouch.thin ? " thin" : "") }, tool.vouch.text);
}

/** The rows the terminal shows too; the first, the version, is set as a reference. */
function details(tool) {
  return el("dl", {}, tool.rows.map(([term, value], index) => [el("dt", {}, term), el("dd", index === 0 ? { class: "ref" } : {}, value)]));
}

/** Back to the Thread and step that asked, in the DMW web app. */
function backLink(url) {
  return el("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, t("backToStep"));
}

/** Version, project, library, runtime and dependencies: there for whoever checks them, not in the way (P-I). */
function technicalDetails(tool) {
  return el("details", {}, el("summary", {}, t("details")), el("p", { class: "ref" }, tool.tool_name), details(tool));
}

/** One tool asking to run here: what it does, who vouches for it, and the decision, first (TR-B1b-03). */
/** A request by what it asks about: a tool version, the tool helpers, or both. */
function targetKey(request) {
  return (request.target.tool_ref || "") + "|" + (request.target.sdk_digest || "");
}

function waitingSlip(request) {
  const ref = request.tool_ref;
  const name = request.description || request.tool_name;
  // The answer is for exactly what this card shows (design I-3).
  const answer = (choice, done) => act("/api/answer", { tool_ref: ref, target: request.target, answer: choice, waiting_only: true }, done, request.back_url);
  return el("article", { class: "slip", "aria-label": request.tool_name },
    el("h3", {}, name),
    vouch(request),
    el("div", { class: "actions" },
      el("button", { class: "approve", type: "button", onclick: () => answer("approved", t("approved")) }, t("approve")),
      el("button", { class: "decline", type: "button", onclick: () => answer("denied", t("declined")) }, t("decline")),
      el("button", { class: "later", type: "button", onclick: () => { setAside.add(targetKey(request)); refresh(true); } }, t("later")),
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
    el("summary", {}, el("strong", {}, tool.description || tool.tool_name), " ", el("span", { class: "state" }, tool.answer === null ? t("stateWaiting") : tool.answer === "approved" ? t("stateApproved") : t("stateDeclined"))),
    vouch(tool),
    technicalDetails(tool),
  ));
  const one = offer.unanswered === 1;
  const counted = { count: offer.unanswered, library: offer.name };
  return el("details", { class: "slip library", "aria-label": offer.name },
    el("summary", {}, t(one ? "approveOneOf" : "approveManyOf", counted)),
    el("p", {}, t("eachRecorded", { version: offer.version })),
    tools,
    el("div", { class: "actions" },
      el("button", { class: "later", type: "button", onclick: () => act("/api/library", { version: offer.version }, t(one ? "approvedOne" : "approvedMany", counted), answered ? answered.back_url : null) }, t(one ? "approveOne" : "approveMany", counted)),
    ),
  );
}

const viaText = { terminal: t("viaTerminal"), page: t("viaPage"), web_app: t("viaWebApp"), library: t("viaLibrary") };

function answerRow(record) {
  const button = record.answer === "approved"
    ? el("button", { class: "decline", type: "button", onclick: () => act("/api/answer", { tool_ref: record.tool_ref, answer: "denied" }, t("revoked", { tool: record.tool_name })) }, t("revoke"))
    : el("button", { type: "button", onclick: () => act("/api/forget", { tool_ref: record.tool_ref }, t("askedAgain", { tool: record.tool_name })) }, t("askAgain"));
  return el("tr", {},
    el("td", {}, el("strong", {}, record.tool_name), el("div", { class: "ref" }, record.tool_ref)),
    el("td", {}, el("span", { class: "answer-" + record.answer }, record.answer === "approved" ? t("answerApproved") : t("answerDeclined")), el("div", { class: "note" }, viaText[record.via || "terminal"])),
    el("td", { class: "note" }, new Date(record.answered_at).toLocaleString(lang), record.note ? el("div", {}, record.note) : null),
    el("td", {}, button),
  );
}

const agentStateText = { off: t("agentOff"), ready: t("agentReady"), not_installed: t("agentNotInstalled"), not_logged_in: t("agentNotLoggedIn"), failed: t("agentFailed") };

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
    program.choice === choice ? el("strong", {}, t("inUse", { label })) : label,
    detail ? " " + detail : null, " ",
    program.choice !== choice && available ? el("button", { class: "later", type: "button", onclick: () => act("/api/agents/program", { agent_id: id, program: choice }, t("nowInUse", { agent: name, label })) }, t("use")) : null);
  const download = program.choice === "bundled" && bundled && bundled.downloadable && !bundled.present
    ? (bundled.download === "downloading"
      ? el("div", { class: "note" }, bundled.size_bytes ? t("downloadingOf", { received: megabytes(bundled.received_bytes), size: megabytes(bundled.size_bytes) }) : t("downloading", { received: megabytes(bundled.received_bytes) }))
      : el("div", { class: "note" },
        bundled.download === "failed" ? t("downloadFailed", { problem: bundled.problem }) : null,
        el("button", { class: "approve", type: "button", onclick: () => act("/api/agents/download", { agent_id: id }, t("downloadingAgent", { agent: name, version: bundled.version })) },
          t("downloadAgent", { agent: name, version: bundled.version }) + (bundled.size_bytes ? " (" + megabytes(bundled.size_bytes) + ")" : ""))))
    : null;
  return [
    option("bundled", t("bundled"), bundled ? (program.choice !== "bundled" && bundled.downloadable && !bundled.present && bundled.size_bytes ? t("downloadSize", { version: bundled.version, size: megabytes(bundled.size_bytes) }) : [bundled.version, program.choice === "bundled" ? agent.program_path : null].filter(Boolean).join(", ")) : t("noneForSystem"), bundled !== null),
    option("own", t("ownInstall"), program.own ? [program.own.version, program.own.path].filter(Boolean).join(", ") : t("notFound"), program.own !== null),
    chooseProgram(agent),
    download,
  ];
}

/** "Choose the program…" (4 Nov): the person points at their own install once; an empty field lets the connector find it again. */
function chooseProgram(agent) {
  const name = agent.title || agent.agent_id;
  const field = el("input", { type: "text", autocomplete: "off", spellcheck: "false", "aria-label": t("programPathFor", { agent: name }) });
  const save = el("button", { class: "approve", type: "button", onclick: () => {
    const chosen = field.value.trim();
    act("/api/agents/program-path", { agent_id: agent.agent_id, path: chosen }, chosen === "" ? t("programFoundAgain", { agent: name }) : t("programChosen", { agent: name, path: chosen }), null, t("notTheProgram", { agent: name }));
  } }, t("save"));
  return el("details", { class: "note" }, el("summary", {}, t("chooseProgram")), el("div", { class: "actions" }, field, save));
}

/**
 * The agent permission mode (TA-3): the agent's own permission modes, by its own names; DMW's tools
 * it runs follow the same one while the PC's New tool versions setting in the web app asks (#205). Beside its mode that never asks, the agent's own description of it is
 * its warning, shown as the agents show theirs.
 */
function permissionChoice(agent) {
  const permission = agent.permission;
  if (!permission) return null;
  const name = agent.title || agent.agent_id;
  return el("div", { class: "note", title: t("permissionModeTitle") }, t("permissionMode"),
    permission.chosen === null ? el("strong", {}, t("asAgentOpens", { agent: name })) : null,
    permission.modes.map((mode) => el("div", { title: mode.description || null },
      permission.chosen === mode.value ? el("strong", {}, t("inUse", { label: mode.name })) : mode.name, " ",
      mode.value === permission.never_asks && mode.description ? el("span", { class: "warning" }, mode.description + " ") : null,
      permission.chosen !== mode.value ? el("button", { class: "later", type: "button", onclick: () => act("/api/agents/permission-mode", { agent_id: agent.agent_id, mode: mode.value }, t("modeFromNextTurn", { agent: name, mode: mode.name })) }, t("use")) : null)));
}

/** Why the agent's program is missing (O-3); the download button says it already for a bundled one not downloaded yet. */
function programMissingNote(agent) {
  const missing = agent.program_missing;
  if (!missing || missing.kind === "bundled_not_downloaded") return null;
  const key = { own_not_installed: "programNotInstalled", no_bundled: "programNoBundled", bundled_missing: "programBundledMissing" }[missing.kind];
  return el("div", { class: "note" }, t(key, { program: missing.program, version: missing.version || "" }), " ",
    agent.install_url ? el("a", { href: agent.install_url, target: "_blank", rel: "noopener noreferrer" }, t("installPage")) : null);
}

/** One agent: its state, and connecting it here, never in connector.toml (F49). */
function agentRow(agent) {
  const name = agent.title || agent.agent_id;
  const id = agent.agent_id;
  const turn = (enabled) => el("button", { class: enabled ? "approve" : "later", type: "button", onclick: () => act("/api/agents/enabled", { agent_id: id, enabled }, t(enabled ? "agentOn" : "agentOffNow", { agent: name })) }, enabled ? t("turnOn") : t("turnOff"));
  const canSignIn = agent.state === "not_logged_in" || agent.state === "failed";
  return el("tr", {},
    // An agent with a program choice shows its version and path there, once (F122).
    el("td", {}, el("strong", {}, name), agent.version && !agent.program ? el("div", { class: "ref" }, t("version", { version: agent.version })) : null, agent.title && agent.title !== id ? el("div", { class: "ref" }, id) : null,
      agent.program_path && !agent.program ? el("div", { class: "ref" }, t(agent.ownership === "managed" ? "managed" : "yourInstall", { path: agent.program_path })) : null,
      agent.adapter ? el("div", { class: "ref" }, t("adapter", { adapter: agent.adapter })) : null),
    el("td", {}, el("span", { class: "agent-" + agent.state }, agent.signing_in ? t("signingIn") : agentStateText[agent.state] || agent.state),
      agent.compatibility === "incompatible" || agent.compatibility === "unknown" ? el("div", { class: "note" }, t(agent.compatibility === "incompatible" ? "incompatible" : "unconfirmed", { detail: agent.compatibility_detail })) : null,
      programMissingNote(agent),
      programChoice(agent),
      permissionChoice(agent),
      agent.state !== "ready" && agent.state !== "off" && agent.detail ? el("div", { class: "note" }, agent.detail) : null,
      agent.state !== "ready" && agent.state !== "off" && agent.hint ? el("div", { class: "note" }, agent.hint) : null),
    el("td", {}, el("div", { class: "actions" },
      canSignIn && !agent.signing_in ? el("button", { class: "approve", type: "button", onclick: () => act("/api/agents/sign-in", { agent_id: id }, t("finishSignIn", { agent: name })) }, t("signInAgent")) : null,
      agent.state === "off" ? turn(true) : turn(false),
    )),
  );
}

function agentsSection(view) {
  if (!view.agents || view.agents.length === 0) return null;
  return [el("h2", { id: "agents" }, t("agentsTitle")),
    el("p", {}, t("agentsBody"),
      el("button", { class: "later", type: "button", onclick: () => act("/api/agents/check", {}, t("lookingAgain")) }, t("checkAgain"))),
    el("table", { class: "answers" }, el("tbody", {}, view.agents.map(agentRow))),
    // The PC's other setting, kept in the web app, is named here so the two are told apart (#205).
    el("p", { class: "note" }, t("newToolVersionsElsewhere")),
    agentsAtOnceRow(view.agents_at_once)];
}

/** How many agents run here at once (connector.md CN-14): a number, or no limit. */
function agentsAtOnceRow(setting) {
  if (setting === null || setting === undefined) return null;
  const unlimited = setting === "unlimited";
  const field = el("input", { type: "number", min: "1", step: "1", value: unlimited ? null : String(setting), "aria-label": t("agentsAtOnce") });
  const save = el("button", { class: "approve", type: "button", onclick: () => {
    const value = Number(field.value);
    if (Number.isInteger(value) && value >= 1) act("/api/agents/at-once", { agents_at_once: value }, t("agentsAtOnceSaved"));
  } }, t("save"));
  const noLimit = el("button", { class: "later", type: "button", disabled: unlimited, onclick: () => act("/api/agents/at-once", { agents_at_once: "unlimited" }, t("agentsAtOnceSaved")) }, t("agentsAtOnceNoLimit"));
  return el("div", { class: "actions" }, el("strong", {}, t("agentsAtOnce")), unlimited ? t("agentsAtOnceUnlimited") : null, field, save, noLimit);
}

const providerNames = { anthropic: "Anthropic", gemini: "Gemini", openai: "OpenAI", openai_compatible: "OpenAI-compatible" };

/** One API key: who it is for, whether it is stored, and a field to store it, checked with the provider first. */
function keyRow(entry) {
  const providers = entry.providers.map((provider) => (providerNames[provider.api] || provider.api) + " (" + provider.host + ")").join(", ");
  const field = el("input", { type: "password", autocomplete: "off", spellcheck: "false", "aria-label": t("keyFor", { providers }) });
  const save = el("button", { class: "approve", type: "button", onclick: async () => {
    if (field.value.trim() === "") return;
    save.disabled = true;
    save.textContent = t("checkingKey");
    await act("/api/keys/save", { key_name: entry.key_name, key: field.value }, t("keyStored", { providers }));
  } }, entry.stored ? t("replace") : t("save"));
  return el("tr", {},
    el("td", {}, el("strong", {}, providers), el("div", { class: "ref" }, entry.key_name)),
    el("td", {}, el("span", { class: entry.stored ? "agent-ready" : "agent-not_installed" }, entry.stored ? t("stored") : t("noKey"))),
    el("td", {}, el("div", { class: "actions" }, field, save)));
}

function keysSection(view) {
  if (!view.api_keys || view.api_keys.length === 0) return null;
  return [el("h2", { id: "keys" }, t("keysTitle")),
    el("p", {}, t("keysBody")),
    el("table", { class: "answers" }, el("tbody", {}, view.api_keys.map(keyRow)))];
}

/** Python tools: ready, or what DMW downloads for them (plan CI-4.6), in words for the person at this PC. */
function toolRuntimeRow(runtime) {
  const size = runtime.size_bytes ? " (" + megabytes(runtime.size_bytes) + ")" : "";
  const setUp = (label) => el("button", { class: "approve", type: "button", onclick: () => act("/api/tool-runtimes/download", { runtime: runtime.runtime }, t("settingUpPython")) }, label);
  const state = {
    ready: ["agent-ready", t("ready"), null, null],
    not_downloaded: ["agent-not_installed", t("notSetUp"), t("downloadsWhenFirst", { size }), setUp(t("setUpNow"))],
    downloading: ["agent-not_installed", t("settingUp"), runtime.size_bytes ? t("downloadingOf", { received: megabytes(runtime.received_bytes), size: megabytes(runtime.size_bytes) }) : t("downloading", { received: megabytes(runtime.received_bytes) }), null],
    failed: ["agent-failed", t("notWorking"), t("runtimeFailed", { problem: runtime.problem }), setUp(t("tryAgain"))],
    unavailable: ["agent-failed", t("notAvailable"), t("cannotSetUp"), null],
  }[runtime.state];
  return el("tr", {},
    el("td", {}, el("strong", {}, t("pythonTools")), runtime.version ? el("div", { class: "ref" }, runtime.version) : null),
    el("td", {}, el("span", { class: state[0] }, state[1]), state[2] ? el("div", { class: "note" }, state[2]) : null),
    el("td", {}, el("div", { class: "actions" }, state[3])));
}

function toolRuntimesSection(view) {
  if (!view.tool_runtimes || view.tool_runtimes.length === 0) return null;
  return [el("h2", { id: "tool-runtimes" }, t("toolsTitle")),
    el("p", {}, t("toolsBody")),
    el("table", { class: "answers" }, el("tbody", {}, view.tool_runtimes.map(toolRuntimeRow)))];
}

let scrolledToHash = false;

function render(view) {
  lastShown = JSON.stringify(view);
  if (notice && Date.now() > notice.until) notice = null;
  const waiting = view.waiting.filter((request) => !setAside.has(targetKey(request)));
  const aside = view.waiting.length - waiting.length;
  show(
    header(),
    notice ? el("p", { class: "notice" + (notice.problem ? " problem" : ""), role: "status" }, notice.text, notice.back ? [" ", backLink(notice.back)] : null) : null,
    el("h2", { id: "approvals" }, view.waiting.length === 0 ? t("nothingWaits") : t("waiting", { count: view.waiting.length })),
    waiting.length === 0 && aside === 0 ? el("p", { class: "empty" }, t("emptyWaiting")) : null,
    waiting.map(waitingSlip),
    aside > 0 ? el("p", {}, t("setAside", { count: aside }), el("button", { class: "later", type: "button", onclick: () => { setAside.clear(); refresh(true); } }, t("showThem"))) : null,
    view.libraries.length > 0 ? view.libraries.map((offer) => librarySlip(offer, view.waiting)) : null,
    agentsSection(view),
    keysSection(view),
    toolRuntimesSection(view),
    el("h2", {}, t("answersTitle")),
    view.answers.length === 0 ? el("p", { class: "empty" }, t("noAnswers")) : el("table", { class: "answers" }, el("tbody", {}, view.answers.map(answerRow))),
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
