import path from "node:path";

import type { ToolConsentConfiguration } from "../../config/generated/connectorConfiguration.js";
import type { ToolTurnStart } from "../../protocol/messages.js";
import { readJsonFile, writeJsonFileAtomically } from "../../storage/atomicJsonFile.js";
import { readScriptMetadata } from "../python/scriptMetadata.js";

/**
 * The PC owner's consent before a tool version runs on their PC for the first time
 * (security review H-1, Q-81 c; connector.md "Consent to each tool version"). Review on
 * the server says a project's curators accepted the code; consent says this PC's owner
 * accepts to run it, after seeing who wrote and who reviewed it.
 */
export type ToolConsentAnswer = "approved" | "denied";

/** What admission does with a tool version: run it, refuse it, or refuse it and ask the owner. */
export type ToolConsentDecision = "run" | "denied" | "ask";

/** What the owner is shown before answering. Names and versions only: no tool code, no paths. */
export interface ToolConsentRequest {
  readonly tool_ref: string;
  readonly tool_name: string;
  readonly runtime: string;
  /** The PEP 723 block's `requires-python` and pins; Node tools use the built-in modules only. */
  readonly requires_python: string | null;
  readonly dependencies: readonly string[];
  /** `null` when the version did not come through a merged change set, or the server did not say. */
  readonly author: string | null;
  readonly reviewers: readonly string[];
  readonly provenance_known: boolean;
  readonly project_id: string;
  readonly thread_id: string;
  readonly requested_at: string;
}

export interface ToolConsentRecord {
  readonly tool_ref: string;
  readonly tool_name: string;
  readonly answer: ToolConsentAnswer;
  readonly answered_at: string;
}

/**
 * The decision for one tool version: an answer the owner gave wins (a denied version stays
 * denied in every mode); without one, `never` runs it, `trusted_projects` runs versions of
 * the listed projects, and everything else is asked.
 */
export function consentDecision(settings: ToolConsentConfiguration, projectId: string, answer: ToolConsentAnswer | null): ToolConsentDecision {
  if (answer === "approved") return "run";
  if (answer === "denied") return "denied";
  if (settings.mode === "never") return "run";
  if (settings.mode === "trusted_projects" && settings.trusted_projects.includes(projectId)) return "run";
  return "ask";
}

/** The request the owner sees for this turn's tool version. */
export function consentRequestOf(turn: ToolTurnStart, requestedAt: Date): ToolConsentRequest {
  const { tool } = turn.tool;
  const metadata = turn.tool.runtime === "python" ? readScriptMetadata(tool.text) : null;
  const declared = metadata?.kind === "valid" ? metadata.metadata : null;
  const provenance = turn.provenance ?? null;
  return {
    tool_ref: tool.ref,
    tool_name: tool.name,
    runtime: turn.tool.runtime,
    requires_python: declared?.requiresPython ?? null,
    dependencies: declared?.dependencies ?? [],
    author: provenance?.author ?? null,
    reviewers: provenance?.reviewers ?? [],
    provenance_known: provenance !== null,
    project_id: turn.project_id,
    thread_id: turn.thread_id,
    requested_at: requestedAt.toISOString(),
  };
}

const answersFileName = "tool-consent.json";
const requestsFileName = "tool-consent-requests.json";

interface AnswersFile {
  readonly format: "dmw-tool-consent/1";
  readonly answers: readonly ToolConsentRecord[];
}

interface RequestsFile {
  readonly format: "dmw-tool-consent-requests/1";
  readonly requests: readonly ToolConsentRequest[];
}

/**
 * The owner's answers and the open requests, per paired server (its data folder), as two
 * JSON files replaced atomically. Each has one writer: `run` writes requests, the
 * `tools` command writes answers; a request with an answer is no longer open.
 */
export class ToolConsentStore {
  private readonly answersFile: string;
  private readonly requestsFile: string;

  constructor(serverDirectory: string) {
    this.answersFile = path.join(serverDirectory, answersFileName);
    this.requestsFile = path.join(serverDirectory, requestsFileName);
  }

  answers(): readonly ToolConsentRecord[] {
    const file = readJsonFile(this.answersFile) as AnswersFile | undefined;
    return file?.answers ?? [];
  }

  answerFor(toolRef: string): ToolConsentAnswer | null {
    return this.answers().find((record) => record.tool_ref === toolRef)?.answer ?? null;
  }

  /** Requests the owner has not answered yet, oldest first. */
  openRequests(): readonly ToolConsentRequest[] {
    const answered = new Set(this.answers().map((record) => record.tool_ref));
    return this.requests().filter((request) => !answered.has(request.tool_ref));
  }

  /** Keeps the newest request per tool version, and drops answered ones. */
  recordRequest(request: ToolConsentRequest): void {
    const open = this.openRequests().filter((existing) => existing.tool_ref !== request.tool_ref);
    writeJsonFileAtomically(this.requestsFile, { format: "dmw-tool-consent-requests/1", requests: [...open, request] } satisfies RequestsFile);
  }

  answer(toolRef: string, toolName: string, answer: ToolConsentAnswer, answeredAt: Date): void {
    const others = this.answers().filter((record) => record.tool_ref !== toolRef);
    const record: ToolConsentRecord = { tool_ref: toolRef, tool_name: toolName, answer, answered_at: answeredAt.toISOString() };
    writeJsonFileAtomically(this.answersFile, { format: "dmw-tool-consent/1", answers: [...others, record] } satisfies AnswersFile);
  }

  /** Forgets the answer for a tool version, so it is asked again; whether there was one. */
  forget(toolRef: string): boolean {
    const answers = this.answers();
    const kept = answers.filter((record) => record.tool_ref !== toolRef);
    if (kept.length === answers.length) return false;
    writeJsonFileAtomically(this.answersFile, { format: "dmw-tool-consent/1", answers: kept } satisfies AnswersFile);
    return true;
  }

  private requests(): readonly ToolConsentRequest[] {
    const file = readJsonFile(this.requestsFile) as RequestsFile | undefined;
    return file?.requests ?? [];
  }
}

/** Admission's view of consent: decides, and records the request when the owner must be asked. */
export interface ToolConsentGate {
  check(turn: ToolTurnStart): ToolConsentDecision;
}

export function toolConsentGate(
  settings: ToolConsentConfiguration,
  store: ToolConsentStore,
  onRequest: (request: ToolConsentRequest) => void,
  now: () => Date = () => new Date(),
): ToolConsentGate {
  return {
    check(turn) {
      const decision = consentDecision(settings, turn.project_id, store.answerFor(turn.tool.tool.ref));
      if (decision === "ask") {
        const request = consentRequestOf(turn, now());
        store.recordRequest(request);
        onRequest(request);
      }
      return decision;
    },
  };
}
