import type { ProjectSummary } from "../api/projectsApi";
import { isProblemWithCode, type UiError } from "../errors/uiError";

/**
 * What the window believes about each project: the newest answer about it, whichever read gave it (a list, or a
 * project's overview). "Newest" is the order in which the reads were sent, never the order their answers arrived:
 * a read takes its number from one counter of the window when it is sent, and a shared or kept answer keeps the
 * number of the read that fetched it. So a refusal is never undone by an older or kept success, a newer success is
 * never lost to an older list, and a read that fails says nothing.
 */
export interface WindowBelief {
  /** The newest list the server answered, or `null` before the first. */
  readonly list: ListAnswer | null;
  /**
   * The overviews' answers newer than `list`, by project. Every list answers for every project (listed: open; not
   * listed: refused), so a list drops the answers older than itself: the map holds only projects whose overview a
   * page read since the newest list, never every id the window has seen.
   */
  readonly overviews: ReadonlyMap<string, ProjectAnswer>;
}

export interface ListAnswer {
  readonly sentAt: number;
  /** How many reads the window had sent when the answer arrived. */
  readonly arrivedAfter: number;
  /** In the server's order. */
  readonly projects: readonly ProjectSummary[];
  /** The same, by id, so each project is looked up once. */
  readonly byId: ReadonlyMap<string, ProjectSummary>;
}

export function listAnswer(sentAt: number, arrivedAfter: number, projects: readonly ProjectSummary[]): ListAnswer {
  return { sentAt, arrivedAfter, projects, byId: new Map(projects.map((project) => [project.projectId, project])) };
}

/** One answer about a project: `refused` carries the server's refusal, or `null` where a list lacks the project. */
export type ProjectAnswer =
  | { readonly sentAt: number; readonly kind: "open"; readonly summary: ProjectSummary }
  | {
      readonly sentAt: number;
      /** How many reads the window had sent when the refusal arrived (`refusedSince`). */
      readonly arrivedAfter: number;
      readonly kind: "refused";
      readonly error: UiError | null;
    };

export const NOTHING_KNOWN: WindowBelief = { list: null, overviews: new Map() };

/** The newest answer about `projectId`, or `null` while the window has none. */
export function believed(belief: WindowBelief, projectId: string): ProjectAnswer | null {
  const overview = belief.overviews.get(projectId) ?? null;
  const list = belief.list;
  if (list === null || (overview !== null && overview.sentAt > list.sentAt)) return overview;
  const summary = list.byId.get(projectId);
  return summary === undefined
    ? { sentAt: list.sentAt, arrivedAfter: list.arrivedAfter, kind: "refused", error: null }
    : { sentAt: list.sentAt, kind: "open", summary };
}

/**
 * Whether what another read, sent as the window's number `sentAt`, says of a project no longer shows: the refusal
 * arrived once that read was sent, and of two reads on their way together the server may judge either first. A read
 * sent after the refusal arrived was judged after it, so it is right about a project the person was put into since.
 */
export function refusedSince(known: ProjectAnswer | null, sentAt: number): boolean {
  return known?.kind === "refused" && known.arrivedAfter >= sentAt;
}

/** The belief after a list's answer; an answer older than the newest list changes nothing. */
export function withList(belief: WindowBelief, list: ListAnswer): WindowBelief {
  if (belief.list !== null && belief.list.sentAt > list.sentAt) return belief;
  const newer = [...belief.overviews].filter(([, answer]) => answer.sentAt > list.sentAt);
  return { list, overviews: new Map(newer) };
}

/**
 * The belief after an overview's answer about `projectId`; one older than what is known about it changes nothing: a
 * success sent before a newer list that lacks the project would otherwise name it again (`openedSinceList`).
 */
export function withOverview(belief: WindowBelief, projectId: string, answer: ProjectAnswer): WindowBelief {
  const known = believed(belief, projectId);
  if (known !== null && known.sentAt > answer.sentAt) return belief;
  return { ...belief, overviews: new Map(belief.overviews).set(projectId, answer) };
}

/**
 * The projects a reader may name: the newest list's, without those refused since, and with those opened since by a
 * newer overview (at the end, until the next list orders them). `null` before the first list.
 */
export function shownProjects(belief: WindowBelief): readonly ProjectSummary[] | null {
  if (belief.list === null) return null;
  const listed = belief.list.projects.filter(({ projectId }) => believed(belief, projectId)?.kind === "open");
  return [...listed, ...openedSinceList(belief)];
}

/** The projects a newer overview opened that the newest list lacks: their rows are the overview's, without a basis. */
export function openedSinceList(belief: WindowBelief): readonly ProjectSummary[] {
  return [...belief.overviews.values()].flatMap((answer) =>
    answer.kind === "open" && belief.list?.byId.has(answer.summary.projectId) === false ? [answer.summary] : [],
  );
}

/**
 * The projects among `among` (every project either belief knows, when not given) whose belief turned from open to
 * refused or back between `before` and `after`.
 */
export function flipped(before: WindowBelief, after: WindowBelief, among?: readonly string[]): readonly string[] {
  const ids =
    among ??
    new Set([
      ...(before.list?.byId.keys() ?? []),
      ...(after.list?.byId.keys() ?? []),
      ...before.overviews.keys(),
      ...after.overviews.keys(),
    ]);
  return [...ids].filter((projectId) => {
    const was = believed(before, projectId);
    const is = believed(after, projectId);
    return was !== null && is !== null && was.kind !== is.kind;
  });
}

/** Whether a failed read of a project is the server's refusal of it: it is gone, or not the person's (anymore). */
export function isProjectRefusal(error: UiError): boolean {
  return isProblemWithCode(error, "resource_not_found") || isProblemWithCode(error, "permission_denied");
}
