import path from "node:path";

import { readJsonFile, writeJsonFileAtomically } from "../../storage/atomicJsonFile.js";
import { ExclusiveLock, LockBusyError } from "../../storage/exclusiveLock.js";
import type { ToolDetails } from "./toolDetails.js";

/**
 * The PC owner's consent before code runs on their PC for the first time (security review
 * H-1, Q-81 c; connector.md "Consent to each tool version" and "Tool approval"): each tool
 * version, and each version of the tool SDK the server sends with a run (the tool-agnostic
 * connector's design, T-1 (a)). Review on the server says a project's curators accepted the
 * tool's code; consent says this PC's owner accepts to run it, after seeing who wrote and who
 * reviewed it, and with it the SDK the server's release brings.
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

/** The owner's answer to one version of the tool SDK, by the digest of its files. */
export interface SdkConsentRecord {
  readonly sdk_digest: string;
  readonly sdk_version: string;
  readonly answer: ToolConsentAnswer;
  readonly answered_at: string;
  readonly via: Exclude<ToolConsentVia, "library">;
}

/**
 * What a request asks about: the keys that were unanswered when it was made. Fixed for the
 * request's life, so an answer applies to exactly what the owner was shown (design I-3).
 */
export interface ConsentTarget {
  readonly tool_ref?: string;
  readonly sdk_digest?: string;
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
  /** The turn's `input_digest`: the tool's code, its SDK and this run's inputs. */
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
  /** Made when the request is first asked, kept while it waits. Absent in requests stored before 29 Oct. */
  readonly request_id?: string;
  /** The turns that asked within the lifetime of an answer from the web app, newest last. */
  readonly asks?: readonly ToolConsentAsk[];
  /** What it asks about; a request stored before SDKs were asked about asks about its tool version. */
  readonly target: ConsentTarget;
}

/** Every tool version of a library version, for one decision (connector.md TA-2). */
export interface LibraryOffer extends LibraryLabel {
  readonly offered_at: string;
  readonly tools: readonly ToolDetails[];
}

const answersFileName = "tool-consent.json";
const requestsFileName = "tool-consent-requests.json";
const librariesFileName = "tool-consent-libraries.json";
/** Held while one answer is read and written, by `run` and the `tools` command alike (`ExclusiveLock`). */
const lockFileName = "tool-consent-lock.sqlite";
const lockWaitMilliseconds = 2000;
/** Library versions kept for the page; older ones are asked tool by tool again. */
const maximumKeptLibraryOffers = 10;

interface AnswersFile {
  readonly format: "dmw-tool-consent/1";
  readonly answers: readonly ToolConsentRecord[];
  /** Absent in files written before SDKs were asked about. */
  readonly sdk_answers?: readonly SdkConsentRecord[];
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

/** One request per target: the same keys, the same request. */
export function targetKey(target: ConsentTarget): string {
  return `${target.tool_ref ?? ""}|${target.sdk_digest ?? ""}`;
}

/**
 * The owner's answers, the open requests and the library versions on offer, per paired
 * server (its data folder), as JSON files replaced atomically. `run` writes requests and
 * offers, and answers from the approval page and the web app; the `tools` command writes
 * answers typed in the terminal. Every answer is read and written under one lock file, so an
 * answer given while a request waits is given once, and the first answer to a key wins: of
 * the terminal, the page and the web app, and of two requests that share a key (TA-6, design
 * I-3). Only `forget` and `forgetSdk`, the owner's explicit change, take an answer back.
 * Requests and offers are written without the lock: one lost is asked again.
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
    return this.answersDocument().answers;
  }

  sdkAnswers(): readonly SdkConsentRecord[] {
    return this.answersDocument().sdk_answers ?? [];
  }

  answerFor(toolRef: string): ToolConsentAnswer | null {
    return this.answers().find((record) => record.tool_ref === toolRef)?.answer ?? null;
  }

  sdkAnswerFor(sdkDigest: string): ToolConsentAnswer | null {
    return this.sdkAnswers().find((record) => record.sdk_digest === sdkDigest)?.answer ?? null;
  }

  /**
   * Requests the owner can still answer, oldest first: some key of their target is
   * unanswered, and none is declined (a declined key makes the request impossible, so it is
   * closed and its turns are refused).
   */
  openRequests(): readonly ToolConsentRequest[] {
    const tools = new Map(this.answers().map((record) => [record.tool_ref, record.answer]));
    const sdks = new Map(this.sdkAnswers().map((record) => [record.sdk_digest, record.answer]));
    return this.requests().filter((request) => {
      const answers = [
        ...(request.target.tool_ref === undefined ? [] : [tools.get(request.target.tool_ref) ?? null]),
        ...(request.target.sdk_digest === undefined ? [] : [sdks.get(request.target.sdk_digest) ?? null]),
      ];
      return answers.includes(null) && !answers.includes("denied");
    });
  }

  /** Keeps the newest request per target, and drops answered ones. */
  recordRequest(request: ToolConsentRequest): void {
    const key = targetKey(request.target);
    const open = this.openRequests().filter((existing) => targetKey(existing.target) !== key);
    writeJsonFileAtomically(this.requestsFile, { format: "dmw-tool-consent-requests/1", requests: [...open, request] } satisfies RequestsFile);
  }

  /** The owner's answer to one tool version, given directly: on the page's list of answers or with a library version. */
  answer(toolRef: string, toolName: string, answer: ToolConsentAnswer, answeredAt: Date, via: ToolConsentVia, note?: string): void {
    this.locked(() => { this.answerTools([{ tool_ref: toolRef, tool_name: toolName }], answer, answeredAt, via, note); });
  }

  /**
   * Records the answer to the open request with exactly this target (and, given `requestId`,
   * that ID) only while it waits; whether it did. Checked and written in one step under the
   * lock. The answer applies to its request's target only, and only to keys still unanswered:
   * approve sets each, decline declines the tool version when the target holds one unanswered,
   * else the SDK. A key answered meanwhile, through this request or another, keeps that answer
   * (TA-6, design I-3).
   */
  answerWhileWaiting(target: ConsentTarget, answer: ToolConsentAnswer, answeredAt: Date, via: Exclude<ToolConsentVia, "library">, requestId?: string): boolean {
    const key = targetKey(target);
    return this.locked(() => {
      const request = this.openRequests().find((open) => targetKey(open.target) === key && (requestId === undefined || open.request_id === requestId));
      if (request === undefined) return false;
      const { tool_ref: tool, sdk_digest: sdk } = request.target;
      const toolOpen = tool !== undefined && this.answerFor(tool) === null;
      const sdkOpen = sdk !== undefined && this.sdkAnswerFor(sdk) === null;
      const toolName = request.tool_name;
      if (answer === "approved") {
        if (toolOpen) this.answerTools([{ tool_ref: tool, tool_name: toolName }], "approved", answeredAt, via);
        if (sdkOpen) this.answerSdk(sdk, request.sdk?.version ?? "", "approved", answeredAt, via);
      } else if (toolOpen) {
        this.answerTools([{ tool_ref: tool, tool_name: toolName }], "denied", answeredAt, via);
      } else if (sdkOpen) {
        this.answerSdk(sdk, request.sdk?.version ?? "", "denied", answeredAt, via);
      }
      return true;
    });
  }

  /**
   * Forgets the answer for a tool version, so it is asked again; whether there was one. The
   * requests it answered go too, so the next one gets a new ID and an answer relayed for the
   * old one finds nothing (TA-6).
   */
  forget(toolRef: string): boolean {
    return this.locked(() => {
      const answers = this.answers();
      const kept = answers.filter((record) => record.tool_ref !== toolRef);
      if (kept.length === answers.length) return false;
      this.writeRequests(this.requests().filter((request) => request.target.tool_ref !== toolRef && request.tool_ref !== toolRef));
      this.writeAnswers(kept, this.sdkAnswers());
      return true;
    });
  }

  /** Forgets the answer for an SDK version, so it is asked again; whether there was one. */
  forgetSdk(sdkDigest: string): boolean {
    return this.locked(() => {
      const answers = this.sdkAnswers();
      const kept = answers.filter((record) => record.sdk_digest !== sdkDigest);
      if (kept.length === answers.length) return false;
      this.writeRequests(this.requests().filter((request) => request.target.sdk_digest !== sdkDigest));
      this.writeAnswers(this.answers(), kept);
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
   * such library version is on offer. The SDK a run brings is asked about on its own.
   */
  approveLibrary(version: string, answeredAt: Date): readonly ToolDetails[] | null {
    const offer = this.libraryOffers().find((candidate) => candidate.version === version);
    if (offer === undefined) return null;
    return this.locked(() => {
      const answered = new Set(this.answers().map((record) => record.tool_ref));
      const unanswered = offer.tools.filter((tool) => !answered.has(tool.tool_ref));
      this.answerTools(unanswered, "approved", answeredAt, "library", `${offer.name} ${offer.version}`);
      return unanswered;
    });
  }

  /**
   * Runs `change` holding the store's lock, which another process's answer holds only for
   * milliseconds; waits up to two seconds for it. A holder keeps it until it is done or ends.
   */
  private locked<T>(change: () => T): T {
    let lock: ExclusiveLock;
    try {
      lock = ExclusiveLock.acquire(this.lockFile, lockWaitMilliseconds);
    } catch (error) {
      if (error instanceof LockBusyError) throw new Error("Another answer to a tool approval is being written; try again.", { cause: error });
      throw error;
    }
    try {
      return change();
    } finally {
      lock.release();
    }
  }

  private answerTools(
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
    this.writeAnswers([...others, ...records], this.sdkAnswers());
  }

  private answerSdk(sdkDigest: string, sdkVersion: string, answer: ToolConsentAnswer, answeredAt: Date, via: Exclude<ToolConsentVia, "library">): void {
    const others = this.sdkAnswers().filter((record) => record.sdk_digest !== sdkDigest);
    const record: SdkConsentRecord = { sdk_digest: sdkDigest, sdk_version: sdkVersion, answer, answered_at: answeredAt.toISOString(), via };
    this.writeAnswers(this.answers(), [...others, record]);
  }

  private writeAnswers(answers: readonly ToolConsentRecord[], sdkAnswers: readonly SdkConsentRecord[]): void {
    writeJsonFileAtomically(this.answersFile, { format: "dmw-tool-consent/1", answers, sdk_answers: sdkAnswers } satisfies AnswersFile);
  }

  private writeRequests(requests: readonly ToolConsentRequest[]): void {
    writeJsonFileAtomically(this.requestsFile, { format: "dmw-tool-consent-requests/1", requests } satisfies RequestsFile);
  }

  private answersDocument(): AnswersFile {
    return (readJsonFile(this.answersFile) as AnswersFile | undefined) ?? { format: "dmw-tool-consent/1", answers: [] };
  }

  private requests(): readonly ToolConsentRequest[] {
    const file = readJsonFile(this.requestsFile) as RequestsFile | undefined;
    return (file?.requests ?? []).map((stored) => {
      const request = { ...requestDefaults, ...stored } as Omit<ToolConsentRequest, "target"> & { readonly target?: ConsentTarget };
      return { ...request, target: request.target ?? { tool_ref: request.tool_ref } };
    });
  }
}
