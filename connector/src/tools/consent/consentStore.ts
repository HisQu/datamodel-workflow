import path from "node:path";

import { readJsonFile, writeJsonFileAtomically } from "../../storage/atomicJsonFile.js";
import type { ToolDetails } from "./toolDetails.js";

/**
 * The PC owner's consent before a tool version runs on their PC for the first time
 * (security review H-1, Q-81 c; connector.md "Consent to each tool version" and "Tool
 * approval"). Review on the server says a project's curators accepted the code; consent
 * says this PC's owner accepts to run it, after seeing who wrote and who reviewed it.
 */
export type ToolConsentAnswer = "approved" | "denied";

/** How the answer was given: typed, clicked on this PC's page or in the web app (TA-6), or as part of a library version. */
export type ToolConsentVia = "terminal" | "page" | "web_app" | "library";

export interface ToolConsentRecord {
  readonly tool_ref: string;
  readonly tool_name: string;
  readonly answer: ToolConsentAnswer;
  readonly answered_at: string;
  /** Absent in answers written before the approval page (2026-10-21): typed in the terminal. */
  readonly via?: ToolConsentVia;
  /** The library version (`library`). */
  readonly note?: string;
}

/** A library version as the owner sees it named. */
export interface LibraryLabel {
  readonly project_id: string;
  readonly name: string;
  readonly version: string;
}

/** One turn waiting on a request, which an answer relayed from the web app must name (TA-6). */
export interface ToolConsentAsk {
  readonly turn_id: string;
  /** The turn's `input_digest`: the tool's code and this run's inputs. */
  readonly input_digest: string;
  /** This PC's clock: the answer must come within `webAppAnswerLifetimeMilliseconds`. */
  readonly asked_at: string;
}

/** What the owner is shown for a waiting tool version, and where it was asked for. */
export interface ToolConsentRequest extends ToolDetails {
  readonly project_id: string;
  readonly thread_id: string;
  /** The Workflow step that asked; `null` for a run without one (`ad_hoc`), or a request stored before steps were kept. */
  readonly step_key?: string | null;
  readonly requested_at: string;
  /** The library version the tool came from, when the server sent it and every file checked out. */
  readonly library: LibraryLabel | null;
  /** Made when the version is first asked, kept while it waits. Absent in requests stored before 29 Oct. */
  readonly request_id?: string;
  /** The turns that asked within the lifetime of an answer from the web app, newest last. */
  readonly asks?: readonly ToolConsentAsk[];
}

/** Every tool version of a library version, for one decision (connector.md TA-2). */
export interface LibraryOffer extends LibraryLabel {
  readonly offered_at: string;
  readonly tools: readonly ToolDetails[];
}

const answersFileName = "tool-consent.json";
const requestsFileName = "tool-consent-requests.json";
const librariesFileName = "tool-consent-libraries.json";
/** Library versions kept for the page; older ones are asked tool by tool again. */
const maximumKeptLibraryOffers = 10;

interface AnswersFile {
  readonly format: "dmw-tool-consent/1";
  readonly answers: readonly ToolConsentRecord[];
}

interface RequestsFile {
  readonly format: "dmw-tool-consent-requests/1";
  readonly requests: readonly Partial<ToolConsentRequest>[];
}

interface LibrariesFile {
  readonly format: "dmw-tool-consent-libraries/1";
  readonly offers: readonly LibraryOffer[];
}

/** Fields of requests written before the approval page, so old files still read. */
const requestDefaults = {
  model_use: "none",
  model: null,
  limits: null,
  input_kinds: [],
  workspace_files: [],
  reads_sources: false,
  library: null,
} as const satisfies Partial<ToolConsentRequest>;

/**
 * The owner's answers, the open requests and the library versions on offer, per paired
 * server (its data folder), as JSON files replaced atomically. `run` writes requests and
 * offers, and answers from the approval page; the `tools` command writes answers typed in
 * the terminal. A request with an answer is no longer open.
 * Both read and replace the answers file in one step, without a lock: two answers given in
 * the same few milliseconds from the terminal and from `run` can lose one. That fails safe,
 * since a version without an answer is asked again.
 */
export class ToolConsentStore {
  private readonly answersFile: string;
  private readonly requestsFile: string;
  private readonly librariesFile: string;

  constructor(serverDirectory: string) {
    this.answersFile = path.join(serverDirectory, answersFileName);
    this.requestsFile = path.join(serverDirectory, requestsFileName);
    this.librariesFile = path.join(serverDirectory, librariesFileName);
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

  answer(toolRef: string, toolName: string, answer: ToolConsentAnswer, answeredAt: Date, via: ToolConsentVia, note?: string): void {
    this.answerAll([{ tool_ref: toolRef, tool_name: toolName }], answer, answeredAt, via, note);
  }

  /**
   * Forgets the answer for a tool version, so it is asked again; whether there was one. The
   * request it answered goes too, so the next one gets a new ID and an answer relayed for
   * the old one finds nothing (TA-6).
   */
  forget(toolRef: string): boolean {
    const answers = this.answers();
    const kept = answers.filter((record) => record.tool_ref !== toolRef);
    if (kept.length === answers.length) return false;
    const requests = this.requests().filter((request) => request.tool_ref !== toolRef);
    writeJsonFileAtomically(this.requestsFile, { format: "dmw-tool-consent-requests/1", requests } satisfies RequestsFile);
    writeJsonFileAtomically(this.answersFile, { format: "dmw-tool-consent/1", answers: kept } satisfies AnswersFile);
    return true;
  }

  libraryOffers(): readonly LibraryOffer[] {
    const file = readJsonFile(this.librariesFile) as LibrariesFile | undefined;
    return file?.offers ?? [];
  }

  /** Library versions with a tool version the owner has not answered, oldest first. */
  openLibraryOffers(): readonly LibraryOffer[] {
    const answered = new Set(this.answers().map((record) => record.tool_ref));
    return this.libraryOffers().filter((offer) => offer.tools.some((tool) => !answered.has(tool.tool_ref)));
  }

  /** Keeps the newest offer per library version, and the newest few versions. */
  recordLibraryOffer(offer: LibraryOffer): void {
    const others = this.libraryOffers().filter((existing) => existing.version !== offer.version);
    const offers = [...others, offer].slice(-maximumKeptLibraryOffers);
    writeJsonFileAtomically(this.librariesFile, { format: "dmw-tool-consent-libraries/1", offers } satisfies LibrariesFile);
  }

  /**
   * Approves, in one decision, every tool version of the library version the owner has
   * not answered; a declined one stays declined. The approved versions, or `null` if no
   * such library version is on offer.
   */
  approveLibrary(version: string, answeredAt: Date): readonly ToolDetails[] | null {
    const offer = this.libraryOffers().find((candidate) => candidate.version === version);
    if (offer === undefined) return null;
    const answered = new Set(this.answers().map((record) => record.tool_ref));
    const unanswered = offer.tools.filter((tool) => !answered.has(tool.tool_ref));
    this.answerAll(unanswered, "approved", answeredAt, "library", `${offer.name} ${offer.version}`);
    return unanswered;
  }

  private answerAll(
    tools: readonly Pick<ToolConsentRecord, "tool_ref" | "tool_name">[],
    answer: ToolConsentAnswer,
    answeredAt: Date,
    via: ToolConsentVia,
    note?: string,
  ): void {
    const refs = new Set(tools.map((tool) => tool.tool_ref));
    const others = this.answers().filter((record) => !refs.has(record.tool_ref));
    const records = tools.map((tool): ToolConsentRecord => ({
      tool_ref: tool.tool_ref,
      tool_name: tool.tool_name,
      answer,
      answered_at: answeredAt.toISOString(),
      via,
      ...(note === undefined ? {} : { note }),
    }));
    writeJsonFileAtomically(this.answersFile, { format: "dmw-tool-consent/1", answers: [...others, ...records] } satisfies AnswersFile);
  }

  private requests(): readonly ToolConsentRequest[] {
    const file = readJsonFile(this.requestsFile) as RequestsFile | undefined;
    return (file?.requests ?? []).map((request) => ({ ...requestDefaults, ...request }) as ToolConsentRequest);
  }
}
