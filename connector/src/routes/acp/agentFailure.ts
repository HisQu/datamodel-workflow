import { AgentAnswerTimeoutError, AgentProgramNotStartedError } from "./acpAgentConnection.js";
import { isAuthenticationRequired } from "./acpSessionOpener.js";
import type { AgentFailedCause, AgentFailureReason, ProblemDetails, SessionOpenStage } from "../../protocol/problems.js";
import { usageLimitOf } from "./usageLimit.js";
import { redactText } from "../../logging/redaction.js";
import { agentMessageMaximum } from "../../protocol/generated/problemSpecifications.js";

/** A failure's facts, of the type the server's registry gives `agent_failed` (F-2, NFR-5): plain values only, so the turn's problem and the log line carry the same ones. */
export type AgentFailureDetails = AgentFailedCause & ProblemDetails;

export interface AgentFailure {
  readonly reason: AgentFailureReason;
  readonly detail: string;
  readonly details: AgentFailureDetails;
  /** The agent's JSON-RPC error code, for the log (CN-13 allows error codes). */
  readonly agentErrorCode: number | null;
  /** The agent's own words, whole, for the PC's log, whose redaction holds keys and tokens. The Run gets them redacted and bounded in `details.agent_message` (D-4). */
  readonly agentMessage: string | null;
}

const reasonDetails: Readonly<Record<AgentFailureReason, string>> = {
  not_logged_in: "The agent is not logged in on the host's PC. Its owner logs in with `dmw-connector agents login <agent>` (dedicated profile) or the agent's own login, then runs the step again.",
  usage_limit: "The LLM account the agent uses reached a usage or rate limit. Sign in with another account, choose another agent, or try again after the limit resets.",
  model_unavailable: "The agent's provider does not offer the chosen model to this login. Choose another model.",
  context_too_long: "The agent's provider refused the turn: the conversation is longer than the model's context.",
  network: "The agent could not reach its provider. Check the host PC's network, then run the step again.",
  not_started: "The connector could not start the agent's program.",
  timed_out: "The agent's program did not answer in time.",
  exited: "The agent's program exited during the turn.",
  error: "The agent returned an error.",
};

/** Message patterns, checked in order after a usage limit (`usageLimitOf`); the first that matches names the reason. */
const reasonPatterns: readonly (readonly [AgentFailureReason, RegExp])[] = [
  ["not_logged_in", /auth(entication|orization)? required|not logged in|unauthori[sz]ed|\b401\b|log ?in again|invalid api key|token (has )?expired/i],
  ["context_too_long", /context (length|window)|too many tokens|prompt is too long|maximum context/i],
  ["model_unavailable", /model\b.*\b(not found|not supported|does not exist|unavailable|not available)|unknown model|invalid model/i],
  ["network", /ENOTFOUND|ECONNREFUSED|ECONNRESET|ETIMEDOUT|network|stream disconnected|connection (error|refused|reset)/i],
];

/**
 * Names the reason a prompt failed, from the agent's JSON-RPC error and whether its process
 * still runs. An error without a JSON-RPC code is the connection closing: the adapter
 * exited, often before Node reports it. The Run is told DMW's sentence for the reason, the
 * checked fields and the agent's own words redacted and bounded (D-4; Johannes, 2 Dec 17:22:
 * "Redacted and bounded (Recommended)"); the server redacts them again with its own patterns. The PC's log
 * keeps them whole as `agentMessage`.
 */
export function describeAgentFailure(error: unknown, adapterExited: boolean, now: Date = new Date()): AgentFailure {
  const { code, message, data } = errorParts(error);
  const limit = usageLimitOf(data, message, now);
  const reason: AgentFailureReason = isAuthenticationRequired(error)
    ? "not_logged_in"
    : error instanceof AgentProgramNotStartedError
      ? "not_started"
      : error instanceof AgentAnswerTimeoutError
        ? "timed_out"
        : limit !== null
          ? "usage_limit"
          : (reasonPatterns.find(([, pattern]) => pattern.test(message))?.[0] ?? (adapterExited || code === null ? "exited" : "error"));
  // Without a code the words are the connection's own ("ACP connection closed"), not the agent's.
  const agentMessage = code === null || message === "" ? null : message;
  const words = agentMessage === null ? "" : wordsForTheRun(agentMessage);
  const details: AgentFailureDetails = {
    reason,
    ...(code === null ? {} : { agent_error_code: code }),
    ...(limit === null ? {} : { limit: limit.limit, resets_at: limit.resetsAt }),
    ...(error instanceof AgentProgramNotStartedError && error.systemError !== null ? { system_error: error.systemError } : {}),
    ...(words === "" ? {} : { agent_message: words }),
  };
  return { reason, detail: reasonDetails[reason], details, agentErrorCode: code, agentMessage };
}

/** A user's folder in a path the agent names, up to the next separator: the PC owner's name stays on the PC. */
const homeFolder = /([\\/](?:home|Users)[\\/])[^\\/\r\n]+(?=[\\/])|([\\/](?:home|Users)[\\/])[^\\/\s]+/gi;

/** The agent's words as its Run may show them: keys, tokens and the owner's folder name redacted, then cut to the bound by character. */
function wordsForTheRun(message: string): string {
  const redacted = redactText(message).replace(homeFolder, (_match, before: string | undefined, end: string | undefined) => `${before ?? end ?? ""}[user]`);
  return Array.from(redacted).slice(0, agentMessageMaximum).join("");
}

/** What the agent's program was doing at each stage after it started, and what it refused there. */
const stageWords: Readonly<Record<Exclude<SessionOpenStage, "program_start">, { readonly when: string; readonly refused: string }>> = {
  initialize: { when: "when it was started", refused: "refused to start" },
  session_new: { when: "while it opened a session", refused: "refused to open a session" },
  session_config: { when: "while it set the session's LLM and mode", refused: "refused the session's LLM or mode" },
};


/** The agent program that ran and the one DMW was tested with, as the connector found them (agentPrograms/). */
export interface ProgramThatRan {
  /** The agent's ID on this PC, so the app can offer the tested program beside the failure (ADR-0046 D-5). */
  readonly agentId: string;
  readonly name: string;
  readonly choice: "bundled" | "own";
  readonly version: string | null;
  /** The bundled program's version; `null` where DMW bundles none for this system. */
  readonly testedVersion: string | null;
}

/**
 * Why a turn's session did not open, for the turn and the log: the stage, the reason the
 * agent's words name and its JSON-RPC code, in DMW's words as a prompt's failure is
 * (`describeAgentFailure`), and what the person can do: on the PC's page, use the tested
 * program, where their own install ran.
 */
export function describeSessionOpenFailure(stage: SessionOpenStage, error: unknown, program: ProgramThatRan | null): AgentFailure & { readonly stage: SessionOpenStage } {
  const { reason, details, agentErrorCode, agentMessage } = describeAgentFailure(error, stage === "program_start" || stage === "initialize");
  const systemError = details["system_error"];
  const cause = typeof systemError === "string" ? ` (${systemError})` : agentErrorCode === null ? "" : ` (ACP error ${String(agentErrorCode)})`;
  const programDetails: AgentFailureDetails = program === null ? {} : { agent_id: program.agentId, program_choice: program.choice, program_version: program.version, tested_version: program.testedVersion };
  return {
    stage,
    reason,
    detail: `${stageSentence(stage, reason)}${cause}. ${remedyFor(program)}`,
    details: { stage, ...details, ...programDetails },
    agentErrorCode,
    agentMessage,
  };
}

/** What happened at the stage, in the reason's words: the safe cause a Run shows. */
function stageSentence(stage: SessionOpenStage, reason: AgentFailureReason): string {
  if (stage === "program_start") return "The connector could not start the agent's program";
  const { when, refused } = stageWords[stage];
  if (reason === "timed_out") return `The agent's program did not answer in time ${when}`;
  if (reason === "exited") return `The agent's program exited ${when}`;
  return `The agent's program ${refused}`;
}

function remedyFor(program: ProgramThatRan | null): string {
  const again = "then run the step again.";
  if (program === null) return `The PC's owner can check the agent on the PC's page, ${again}`;
  const ran = [program.name, program.version].filter((part) => part !== null).join(" ");
  if (program.choice === "bundled") return `It ran the tested ${ran}. The PC's owner can check the agent on the PC's page, ${again}`;
  const action = program.testedVersion === null ? "check it" : `choose the tested ${program.name} ${program.testedVersion}`;
  return `It ran ${ran}, the PC owner's own install. Its owner can ${action} on the PC's page, ${again}`;
}

/** The JSON-RPC error's code, its message with the adapter's `data.details` if any, and its data. */
function errorParts(error: unknown): { readonly code: number | null; readonly message: string; readonly data: unknown } {
  if (error === null || typeof error !== "object") return { code: null, message: typeof error === "string" ? error : "", data: undefined };
  const { code, message, data } = error as { code?: unknown; message?: unknown; data?: unknown };
  const reportedData = data as { details?: unknown; message?: unknown } | null | undefined;
  const dataDetails = typeof data === "string" ? data : (reportedData?.details ?? reportedData?.message);
  const parts = [message, dataDetails].filter((part): part is string => typeof part === "string" && part !== "");
  return { code: typeof code === "number" ? code : null, message: parts.join(": "), data };
}
