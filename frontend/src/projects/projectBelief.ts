import type { ProjectSummary } from "../api/projectsApi";
import { isProblemWithCode, type UiError } from "../errors/uiError";

/**
 * What the window believes about each project, whichever read said it (a list, or the project's overview). The server
 * judges a read at some moment between its sending and its arrival, so of two reads on their way together either may
 * have been judged last. The rule (PRV-194): a refusal stands from the moment it arrives, and only a read sent after
 * that opens the project again. So nothing names a project once an answer judged after its loss has arrived. A read
 * takes its number from one counter of the window when it is sent, and a shared or kept answer keeps the number of the
 * read that fetched it. A read that fails says nothing.
 */
export interface WindowBelief {
  /** Of the lists the server answered, the one sent last: its rows and their order; `null` before the first. */
  readonly list: ListAnswer | null;
  /** How many reads the window had sent when a list last arrived: it refused every project not in `answers`. */
  readonly othersRefusedAfter: number | null;
  /** What is believed of each project the list that arrived last named, or an overview since. */
  readonly answers: ReadonlyMap<string, ProjectAnswer>;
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

/**
 * One answer about a project: `refused` carries the server's refusal, or `null` where a list lacks the project.
 * `arrivedAfter` is how many reads the window had sent when it arrived, or when the last one that said the same did.
 */
export type ProjectAnswer =
  | {
      readonly kind: "open";
      readonly sentAt: number;
      readonly arrivedAfter: number;
      readonly summary: ProjectSummary;
    }
  | { readonly kind: "refused"; readonly arrivedAfter: number; readonly error: UiError | null };

export const NOTHING_KNOWN: WindowBelief = { list: null, othersRefusedAfter: null, answers: new Map() };

/** What the window believes of `projectId`, or `null` while it has no answer about it. */
export function believed(belief: WindowBelief, projectId: string): ProjectAnswer | null {
  const answer = belief.answers.get(projectId);
  if (answer !== undefined) return answer;
  return belief.othersRefusedAfter === null
    ? null
    : { kind: "refused", arrivedAfter: belief.othersRefusedAfter, error: null };
}

/** Whether a read sent as number `sentAt` was surely judged after `known`: it was sent once that had arrived. */
function judgedAfter(known: ProjectAnswer, sentAt: number): boolean {
  return sentAt > known.arrivedAfter;
}

/** Whether a refusal stands against what a read sent as number `sentAt`, an inbox's too, says of the project. */
export function refusedSince(known: ProjectAnswer | null, sentAt: number): boolean {
  return known?.kind === "refused" && !judgedAfter(known, sentAt);
}

/** What is believed of a project once `told` arrives; of two that say open, the one sent last gives the row. */
function following(known: ProjectAnswer | null, told: ProjectAnswer): ProjectAnswer {
  if (known === null || told.kind === "refused") return told;
  if (known.kind === "refused") return refusedSince(known, told.sentAt) ? known : told;
  return told.sentAt > known.sentAt ? told : { ...known, arrivedAfter: told.arrivedAfter };
}

/** The belief after a list's answer: every project it lacks is refused, those it has may open. */
export function withList(belief: WindowBelief, list: ListAnswer): WindowBelief {
  const answers = [...list.byId.keys()].map(
    (projectId) => [projectId, following(believed(belief, projectId), saidBy(list, projectId))] as const,
  );
  return {
    list: belief.list !== null && belief.list.sentAt > list.sentAt ? belief.list : list,
    othersRefusedAfter: list.arrivedAfter,
    answers: new Map(answers),
  };
}

/** The belief after an overview's answer about `projectId`; the same one if a refusal stands against it. */
export function withOverview(belief: WindowBelief, projectId: string, answer: ProjectAnswer): WindowBelief {
  const known = believed(belief, projectId);
  const now = following(known, answer);
  return now === known ? belief : { ...belief, answers: new Map(belief.answers).set(projectId, now) };
}

function saidBy({ sentAt, arrivedAfter, byId }: ListAnswer, projectId: string): ProjectAnswer {
  const summary = byId.get(projectId);
  return summary === undefined
    ? { kind: "refused", arrivedAfter, error: null }
    : { kind: "open", sentAt, arrivedAfter, summary };
}

/** Whether it is open which was judged last: `known`, or an answer of the other kind that was on its way with it. */
function inDoubt(known: ProjectAnswer | null, sentAt: number, kind: ProjectAnswer["kind"]): boolean {
  return known !== null && known.kind !== kind && !judgedAfter(known, sentAt);
}

/**
 * Whether an answer leaves in doubt what only another list settles. Where a list refuses a project that an overview
 * alone opened, whichever arrives first, the project's page reads it again (`ProjectProvider`): a list asked for
 * beside that read would leave the next doubt, for good where the two always disagree.
 */
export function listInDoubt(belief: WindowBelief, list: ListAnswer): boolean {
  const named = [...belief.answers.keys()].filter((id) => belief.list?.byId.has(id));
  return [...named, ...list.byId.keys()].some((id) =>
    inDoubt(believed(belief, id), list.sentAt, saidBy(list, id).kind),
  );
}
export function overviewInDoubt(belief: WindowBelief, projectId: string, sentAt: number, kind: ProjectAnswer["kind"]) {
  return !refusedByList(belief, projectId) && inDoubt(believed(belief, projectId), sentAt, kind);
}

/** Whether a list refused the project: its page reads it again, for what would open it or to settle a doubt. */
export function refusedByList(belief: WindowBelief, projectId: string): boolean {
  const known = believed(belief, projectId);
  return known?.kind === "refused" && known.error === null;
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
  return [...belief.answers.values()].flatMap((answer) =>
    answer.kind === "open" && belief.list?.byId.has(answer.summary.projectId) === false ? [answer.summary] : [],
  );
}

/**
 * The projects among `among` (every project either belief knows, when not given) whose belief turned from open to
 * refused or back between `before` and `after`.
 */
export function flipped(before: WindowBelief, after: WindowBelief, among?: readonly string[]): readonly string[] {
  const ids = among ?? new Set([...before.answers.keys(), ...after.answers.keys()]);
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
