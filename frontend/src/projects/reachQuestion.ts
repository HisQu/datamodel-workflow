import { LIVE_ACCESS_LOST, type Refusal } from "../api/http/refusedRequests";
import { isProblemWithCode } from "../errors/uiError";
import { PacedRead } from "../shared/loading/pacedRead";

/**
 * Whether a failed answer makes the window ask for its projects again. It is never a verdict: a refusal doesn't name
 * the project it is about (pinning a library may be refused for the library's), and a Run, a batch or a result in a
 * project the person can't open answers "not found". So any refusal asks, unless it says itself that the project is
 * open to the person: it names another permission than View, or that the project has no content yet. A plain 401 or
 * 403, a proxy's or one whose body broke off, asks too, and so does the live connection closed for lost access. The list
 * never asks for itself, and an overview's refusal by the server is a verdict already (`isProjectRefusal`).
 */
export function asksForReach(refusal: Refusal): boolean {
  if (refusal === LIVE_ACCESS_LOST) return true;
  const { error, decidesReach } = refusal;
  if (decidesReach === "projectList") return false;
  if (error.kind === "unexpectedResponse") return error.status === 401 || error.status === 403;
  if (error.kind !== "problem" || decidesReach === "projectOverview") return false;
  const { details } = error.problem;
  if (isProblemWithCode(error, "resource_not_found")) return details["resource_kind"] !== "project_content";
  return isProblemWithCode(error, "permission_denied") && [null, "view"].includes(neededPermission(details["remedy"]));
}

function neededPermission(remedy: unknown): string | null {
  const needs = typeof remedy === "object" && remedy !== null && "needs" in remedy ? remedy.needs : null;
  return typeof needs === "string" ? needs : null;
}

/**
 * The window's open question to the server, "which projects can the person open?", put after a refused answer, or two
 * that contradict each other, by reading the project list, at most every 15 seconds (30 after a failure), however many
 * answers raise it.
 *
 * Only a list sent after the last of them arrived answers it, whoever asked for that list: an older one may have been
 * judged before the person lost the project. It changes no belief itself; the list's answer does (`ProjectProvider`).
 */
export class ReachQuestion {
  /** How many reads the window had sent when the question was last raised; `null` while none is open. */
  private askedAfter: number | null = null;
  private readonly list = new PacedRead({ everyMilliseconds: 15_000, afterFailureMilliseconds: 30_000 });

  /** Puts the question through `readList` until the returned function is called; what is open then stays open. */
  start(readList: (signal: AbortSignal) => Promise<unknown>): () => void {
    return this.list.start(readList);
  }

  /** An answer that raises the question arrived, after the window had sent `readsSent` reads. */
  ask(readsSent: number): void {
    this.askedAfter = readsSent;
    this.list.want();
  }

  /** A project list answered, the question's own or any other, sent as the window's read number `sentAt`. */
  listAnswered(sentAt: number): void {
    if (this.askedAfter === null || sentAt <= this.askedAfter) return;
    this.askedAfter = null;
    this.list.satisfied();
  }
}
