import fs from "node:fs";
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
/** Held while one answer is read and written, by `run` and the `tools` command alike. */
const lockFileName = "tool-consent.lock";
/** A write takes milliseconds: a lock older than this was left by a process that ended. */
const staleLockMilliseconds = 5000;
const lockWaitMilliseconds = 2000;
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
 * offers, and answers from the approval page and the web app; the `tools` command writes
 * answers typed in the terminal. A request with an answer is no longer open.
 * Every answer is read and written under one lock file, so an answer given while the
 * version still waits is given once: the first of the terminal, the page and the web app
 * wins (TA-6). Requests and offers are written without it: one lost is asked again.
 */
export class ToolConsentStore {
  private readonly answersFile: string;
  private readonly requestsFile: string;
  private readonly librariesFile: string;
  private readonly lockFile: string;

  constructor(serverDirectory: string) {
    this.answersFile = path.join(serverDirectory, answersFileName);
    this.requestsFile = path.join(serverDirectory, requestsFileName);
    this.librariesFile = path.join(serverDirectory, librariesFileName);
    this.lockFile = path.join(serverDirectory, lockFileName);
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
    this.locked(() => { this.answerAll([{ tool_ref: toolRef, tool_name: toolName }], answer, answeredAt, via, note); });
  }

  /**
   * Records the answer only while the version still waits, and, given `requestId`, still as
   * that request; whether it did. Checked and written in one step under the lock, so of two
   * answers to the same wait only the first counts (TA-6).
   */
  answerWhileWaiting(toolRef: string, toolName: string, answer: ToolConsentAnswer, answeredAt: Date, via: ToolConsentVia, requestId?: string): boolean {
    return this.locked(() => {
      const waiting = this.openRequests().some((open) => open.tool_ref === toolRef && (requestId === undefined || open.request_id === requestId));
      if (waiting) this.answerAll([{ tool_ref: toolRef, tool_name: toolName }], answer, answeredAt, via);
      return waiting;
    });
  }

  /**
   * Forgets the answer for a tool version, so it is asked again; whether there was one. The
   * request it answered goes too, so the next one gets a new ID and an answer relayed for
   * the old one finds nothing (TA-6).
   */
  forget(toolRef: string): boolean {
    return this.locked(() => {
      const answers = this.answers();
      const kept = answers.filter((record) => record.tool_ref !== toolRef);
      if (kept.length === answers.length) return false;
      const requests = this.requests().filter((request) => request.tool_ref !== toolRef);
      writeJsonFileAtomically(this.requestsFile, { format: "dmw-tool-consent-requests/1", requests } satisfies RequestsFile);
      writeJsonFileAtomically(this.answersFile, { format: "dmw-tool-consent/1", answers: kept } satisfies AnswersFile);
      return true;
    });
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
    return this.locked(() => {
      const answered = new Set(this.answers().map((record) => record.tool_ref));
      const unanswered = offer.tools.filter((tool) => !answered.has(tool.tool_ref));
      this.answerAll(unanswered, "approved", answeredAt, "library", `${offer.name} ${offer.version}`);
      return unanswered;
    });
  }

  /**
   * Runs `change` holding the lock file, which another process's answer holds only for
   * milliseconds; waits up to two seconds for it, and takes over one its process left.
   */
  private locked<T>(change: () => T): T {
    const deadline = Date.now() + lockWaitMilliseconds;
    for (;;) {
      try {
        fs.writeFileSync(this.lockFile, String(process.pid), { flag: "wx" });
        break;
      } catch (error) {
        if ((error as NodeJS.ErrnoException).code !== "EEXIST") throw error;
        if (lockAge(this.lockFile) > staleLockMilliseconds) fs.rmSync(this.lockFile, { force: true });
        else if (Date.now() > deadline) throw new Error("Another answer to a tool approval is being written; try again.", { cause: error });
        else Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 10);
      }
    }
    try {
      return change();
    } finally {
      fs.rmSync(this.lockFile, { force: true });
    }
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

/** How long ago the lock file was written; 0 when it is gone already. */
function lockAge(lockFile: string): number {
  try {
    return Date.now() - fs.statSync(lockFile).mtimeMs;
  } catch {
    return 0;
  }
}
