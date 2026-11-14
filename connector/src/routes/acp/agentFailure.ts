import { redactText } from "../../logging/redaction.js";
import { AgentAnswerTimeoutError, AgentProgramNotStartedError } from "./acpAgentConnection.js";
import { isAuthenticationRequired } from "./acpSessionOpener.js";

/** Why an agent's prompt failed, in words a Thread can show (F-2, NFR-5). */
export type AgentFailureReason = "not_logged_in" | "usage_limit" | "model_unavailable" | "context_too_long" | "network" | "not_started" | "timed_out" | "exited" | "error";

/** A failure's facts: plain values only, so the turn's problem and the log line carry the same ones. */
export type AgentFailureDetails = Readonly<Record<string, string | number | boolean | null>>;

export interface AgentFailure {
  readonly reason: AgentFailureReason;
  readonly detail: string;
  readonly details: AgentFailureDetails;
  /** The agent's JSON-RPC error code, for the log (CN-13 allows error codes). */
  readonly agentErrorCode: number | null;
}

const reasonDetails: Readonly<Record<AgentFailureReason, string>> = {
  not_logged_in: "The agent is not logged in on the host's PC. Its owner logs in with `dmw-connector agents login <agent>` (dedicated profile) or the agent's own login, then runs the step again.",
  usage_limit: "The agent's provider refused the turn: a usage or rate limit is reached. Try again later or choose another agent.",
  model_unavailable: "The agent's provider does not offer the chosen model to this login. Choose another model.",
  context_too_long: "The agent's provider refused the turn: the conversation is longer than the model's context.",
  network: "The agent could not reach its provider. Check the host PC's network, then run the step again.",
  not_started: "The connector could not start the agent's program.",
  timed_out: "The agent's program did not answer in time.",
  exited: "The agent's program exited during the turn.",
  error: "The agent returned an error.",
};

/** Message patterns, checked in order; the first that matches names the reason. */
const reasonPatterns: readonly (readonly [AgentFailureReason, RegExp])[] = [
  ["not_logged_in", /auth(entication|orization)? required|not logged in|unauthori[sz]ed|\b401\b|log ?in again|invalid api key|token (has )?expired/i],
  ["usage_limit", /usage limit|rate limit|quota|too many requests|\b429\b|insufficient credit/i],
  ["context_too_long", /context (length|window)|too many tokens|prompt is too long|maximum context/i],
  ["model_unavailable", /model\b.*\b(not found|not supported|does not exist|unavailable|not available)|unknown model|invalid model/i],
  ["network", /ENOTFOUND|ECONNREFUSED|ECONNRESET|ETIMEDOUT|network|stream disconnected|connection (error|refused|reset)/i],
];

/** Removes what a Thread must not show: keys and tokens (redaction), local paths, line breaks. */
export function sanitizedAgentMessage(message: string): string {
  const withoutPaths = message
    // A Windows profile folder's name may hold a space or an apostrophe ("C:\Users\Alice O'Brien\…"): all of it goes.
    .replace(/[A-Za-z]:\\(?:Users|Documents and Settings)\\[^\\"`\r\n]+(?:\\[^\s"'`]*)?/gi, "[path]")
    .replace(/[A-Za-z]:\\[^\s"'`]*/g, "[path]")
    .replace(/(?<![\w.])\/(?:home|Users|tmp|var|private|root|mnt|opt)\/[^\s"'`]*/g, "[path]");
  const oneLine = redactText(withoutPaths).replace(/\s+/g, " ").trim();
  return oneLine.length > 200 ? `${oneLine.slice(0, 199)}…` : oneLine;
}

/**
 * Names the reason a prompt failed, from the agent's JSON-RPC error and whether its process
 * still runs. An error without a JSON-RPC code is the connection closing: the adapter
 * exited, often before Node reports it. The agent's own message goes into `details`,
 * sanitized, so an unknown failure still says what the agent reported; it never carries a
 * key, a token or a local path.
 */
export function describeAgentFailure(error: unknown, adapterExited: boolean): AgentFailure {
  const { code, message } = errorParts(error);
  const reason: AgentFailureReason = isAuthenticationRequired(error)
    ? "not_logged_in"
    : error instanceof AgentProgramNotStartedError
      ? "not_started"
      : error instanceof AgentAnswerTimeoutError
        ? "timed_out"
        : (reasonPatterns.find(([, pattern]) => pattern.test(message))?.[0] ?? (adapterExited || code === null ? "exited" : "error"));
  // Without a code the words are the connection's own ("ACP connection closed"), not the agent's.
  const reported = code === null ? "" : sanitizedAgentMessage(message);
  const details: AgentFailureDetails = {
    reason,
    ...(code === null ? {} : { agent_error_code: code }),
    ...(reported === "" ? {} : { agent_message: reported }),
    ...(error instanceof AgentProgramNotStartedError && error.systemError !== null ? { system_error: error.systemError } : {}),
  };
  const detail = reported === "" ? reasonDetails[reason] : `${reasonDetails[reason]} The agent said: "${reported}"`;
  return { reason, detail, details, agentErrorCode: code };
}

/**
 * Where opening a turn's session stopped: the adapter's process did not start, it did not answer
 * `initialize` (it ran past the time limit or exited), or it answered and refused `session/new`.
 */
export type SessionOpenStage = "program_start" | "initialize" | "session_new";


/** The agent program that ran and the one DMW was tested with, as the connector found them (agentPrograms/). */
export interface ProgramThatRan {
  readonly name: string;
  readonly choice: "bundled" | "own";
  readonly version: string | null;
  /** The bundled program's version; `null` where DMW bundles none for this system. */
  readonly testedVersion: string | null;
}

/**
 * Why a turn's session did not open, for the turn and the log: the stage, the reason the
 * agent's words name, its JSON-RPC code and its message, cleaned as a prompt's failure is
 * (`describeAgentFailure`), and what the person can do: on the PC's page, use the tested
 * program, where their own install ran.
 */
export function describeSessionOpenFailure(stage: SessionOpenStage, error: unknown, program: ProgramThatRan | null): AgentFailure & { readonly stage: SessionOpenStage } {
  const { reason, details, agentErrorCode } = describeAgentFailure(error, stage !== "session_new");
  const reported = typeof details["agent_message"] === "string" ? ` The agent said: "${details["agent_message"]}"` : "";
  const systemError = details["system_error"];
  const cause = typeof systemError === "string" ? ` (${systemError})` : agentErrorCode === null ? "" : ` (ACP error ${String(agentErrorCode)})`;
  const programDetails: AgentFailureDetails = program === null ? {} : { program_choice: program.choice, program_version: program.version, tested_version: program.testedVersion };
  return {
    stage,
    reason,
    detail: `${stageSentence(stage, reason)}${cause}.${reported} ${remedyFor(program)}`,
    details: { stage, ...details, ...programDetails },
    agentErrorCode,
  };
}

/** What happened at the stage, in the reason's words: the safe cause a Run shows. */
function stageSentence(stage: SessionOpenStage, reason: AgentFailureReason): string {
  if (stage === "program_start") return "The connector could not start the agent's program";
  const when = stage === "session_new" ? "while it opened a session" : "when it was started";
  if (reason === "timed_out") return `The agent's program did not answer in time ${when}`;
  if (reason === "exited") return `The agent's program exited ${when}`;
  return stage === "session_new" ? "The agent's program refused to open a session" : "The agent's program refused to start";
}

function remedyFor(program: ProgramThatRan | null): string {
  const again = "then run the step again.";
  if (program === null) return `The PC's owner can check the agent on the PC's page, ${again}`;
  const ran = [program.name, program.version].filter((part) => part !== null).join(" ");
  if (program.choice === "bundled") return `It ran the tested ${ran}. The PC's owner can check the agent on the PC's page, ${again}`;
  const action = program.testedVersion === null ? "check it" : `choose the tested ${program.name} ${program.testedVersion}`;
  return `It ran ${ran}, the PC owner's own install. Its owner can ${action} on the PC's page, ${again}`;
}

/** The JSON-RPC error's code, and its message with the adapter's `data.details` if any. */
function errorParts(error: unknown): { readonly code: number | null; readonly message: string } {
  if (error === null || typeof error !== "object") return { code: null, message: typeof error === "string" ? error : "" };
  const { code, message, data } = error as { code?: unknown; message?: unknown; data?: unknown };
  const reportedData = data as { details?: unknown; message?: unknown } | null | undefined;
  const dataDetails = typeof data === "string" ? data : (reportedData?.details ?? reportedData?.message);
  const parts = [message, dataDetails].filter((part): part is string => typeof part === "string" && part !== "");
  return { code: typeof code === "number" ? code : null, message: parts.join(": ") };
}
