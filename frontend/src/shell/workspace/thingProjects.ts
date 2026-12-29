import { createContext } from "react";
import { readCorpusProject } from "../../api/content/corporaApi";
import { getImportProposal } from "../../api/content/importProposalsApi";
import { readItemProjects } from "../../api/content/itemsApi";
import { getReview } from "../../api/content/reviewsApi";
import { findDocumentCorpus } from "../../api/content/sourcesApi";
import { listContentVersions } from "../../api/content/workflowsApi";
import { withinDeadline } from "../../api/http/deadline";
import { getDataset, getExtraction } from "../../api/knowledgeData/knowledgeDataApi";
import type { ProjectSummary } from "../../api/projectsApi";
import { readBatch } from "../../api/threads/batchesApi";
import { listIncomingHostOffers } from "../../api/threads/threadHostingApi";
import { readThread } from "../../api/threads/threadsApi";
import { isProblemWithCode, toUiError, UiErrorException } from "../../errors/uiError";
import { readPreparationAddress } from "../../features/threads";
import { SharedReads } from "../../shared/loading/sharedReads";
import { parseDocumentAddress } from "../../shared/references/contentReferences";
import { parseResultKey } from "../../shared/references/threadReferences";
import type { ThingNamed } from "../../shared/routing/routeScopes";

/**
 * Which projects hold a thing an address names (Q-37), or that it is in a project the person
 * can't open (`refused`); a thing that is not found throws its read's answer. An item (a
 * process schema too) is held by its own project and each project that pins it, among those
 * the person may read.
 */
export type ThingProjects =
  { readonly kind: "held"; readonly projects: readonly string[] } | { readonly kind: "refused" };

/** Where a place opens: in a project, by the person's choice among `choices`, or in none the person can open. */
export type PlaceProject =
  | { readonly kind: "open"; readonly projectId: string }
  | { readonly kind: "choose"; readonly choices: readonly string[] }
  | { readonly kind: "refused" };

/**
 * Each work tab's answers, kept for the tab's life (`TabHost`): one read per thing per tab,
 * shared by the gate before and after it moves the tab to the thing's project. It keeps only
 * which projects hold a thing: a failure is not kept, so trying again reads again, and nor is
 * a refusal, which is about access and so the window's belief's (`askThingProjects`).
 */
export const ThingProjectsContext = createContext<SharedReads<readonly string[]> | null>(null);
const THINGS_PER_TAB = 32;
export const newThingProjectsCache = () => new SharedReads<readonly string[]>(THINGS_PER_TAB);

/** How long a tab waits for a thing's project before it says the check failed, with a retry, rather than wait on. */
export const PROJECT_LOOKUP_DEADLINE_MS = 15_000;

/**
 * Which projects hold `thing`, by its kind's read: a Run, preparation, batch, review, import
 * proposal, result and release name their project, a host offer waiting for the person its own and any other its
 * Run's, a document its corpus, which names its project; an
 * item's projects are those that show it to the person. A data model version names none: each project
 * among `readable` is asked whether it holds that commit, `preferred` first and the others only
 * when it doesn't. Throws when a read failed or found nothing, or gave no answer within
 * `PROJECT_LOOKUP_DEADLINE_MS`.
 */
export async function askThingProjects(
  cache: SharedReads<readonly string[]>,
  thing: ThingNamed,
  preferred: string | null,
  readable: readonly string[],
  signal: AbortSignal,
): Promise<ThingProjects> {
  const askedInProjects = thing.kind === "dataModelVersion";
  const key = `${thing.kind}:${thing.id}${askedInProjects ? `@${preferred ?? ""}` : ""}`;
  const ask = (askSignal: AbortSignal) =>
    askedInProjects ? projectsHolding(thing, preferred, readable, askSignal) : projectNamedBy(thing, askSignal);
  try {
    const read = (readSignal: AbortSignal) => withinDeadline(PROJECT_LOOKUP_DEADLINE_MS, readSignal, ask);
    return { kind: "held", projects: await cache.read(key, read, signal) };
  } catch (caught) {
    // A refusal leaves the shared read as a failure, which it never keeps: once access is granted, the next visit asks.
    if (caught instanceof RefusedThing) return { kind: "refused" };
    throw caught;
  }
}

/** The server refused the thing's read: it is in a project the person can't open. */
class RefusedThing extends Error {}

async function projectNamedBy(thing: ThingNamed, signal: AbortSignal): Promise<readonly string[]> {
  try {
    return await namedProjects(thing, signal);
  } catch (caught) {
    if (isProblemWithCode(toUiError(caught), "permission_denied")) throw new RefusedThing();
    throw caught;
  }
}

async function namedProjects(thing: ThingNamed, signal: AbortSignal): Promise<readonly string[]> {
  const unreadable = () => {
    throw new UiErrorException({ kind: "invalidAddress", address: thing.id });
  };
  switch (thing.kind) {
    case "run":
      return [(await readThread(thing.id, signal)).projectId];
    case "hostOffer": {
      const [threadId = "", offerId] = thing.id.split("/");
      const waiting = (await listIncomingHostOffers(signal)).find(
        (offer) => offer.threadId === threadId && offer.offerId === offerId,
      );
      return [waiting?.projectId ?? (await readThread(threadId, signal)).projectId];
    }
    case "preparation":
      return [readPreparationAddress(new URLSearchParams(thing.id))?.intent.projectId ?? unreadable()];
    case "batch":
      return [(await readBatch(thing.id, signal)).projectId];
    case "review":
      return [(await getReview(thing.id, signal)).changeSet.projectId];
    case "importProposal":
      return [(await getImportProposal(thing.id, signal)).changeSet.projectId];
    case "result":
      return [parseResultKey(thing.id) === null ? unreadable() : (await getExtraction(thing.id, signal)).projectId];
    case "release":
      return [(await getDataset(thing.id, signal)).projectId];
    case "document": {
      const document = parseDocumentAddress(thing.id) ?? unreadable();
      return [await readCorpusProject(await findDocumentCorpus(document.documentId, signal), signal)];
    }
    case "item":
      return readItemProjects(thing.id, signal);
    case "dataModelVersion": // asked of each project instead (`projectsHolding`)
      return unreadable();
  }
}

async function projectsHolding(
  thing: ThingNamed,
  preferred: string | null,
  readable: readonly string[],
  signal: AbortSignal,
): Promise<readonly string[]> {
  let own: boolean | UiErrorException = false;
  if (preferred !== null && readable.includes(preferred)) {
    own = await holdingIn(thing, preferred, signal);
    if (own === true) return [preferred];
  }
  const others = readable.filter((projectId) => projectId !== preferred);
  const answers = await Promise.all(others.map((projectId) => holdingIn(thing, projectId, signal)));
  const projects = others.filter((_, index) => answers[index] === true);
  if (projects.length > 0) return projects;
  // Held by none: a project's own answer says why.
  throw (
    [own, ...answers].find((answer) => answer instanceof UiErrorException) ??
    new UiErrorException({ kind: "invalidAddress", address: thing.id })
  );
}

/** `true` when project `projectId`'s content holds data model version (commit) `thing.id`; `false` without content; else its read's refusal. */
async function holdingIn(
  thing: ThingNamed,
  projectId: string,
  signal: AbortSignal,
): Promise<boolean | UiErrorException> {
  try {
    return (await listContentVersions(projectId, signal, thing.id)).length > 0;
  } catch (caught) {
    const error = toUiError(caught);
    // No answer, or a server error: the check failed, and is tried again.
    if (error.kind !== "problem" || error.problem.status >= 500) throw caught;
    return new UiErrorException(error);
  }
}

/**
 * Where a place opens (Q-37), given which projects hold the thing it names (`null` for a
 * section): the tab's project, else the one last worked in, where that holds it; else the one
 * project that does; never a guess between two: then the person chooses. A section is held by
 * every project in `readable`.
 */
export function projectForPlace(
  answer: ThingProjects | null,
  tabProject: string | null,
  lastProject: string | null,
  readable: readonly string[],
): PlaceProject {
  if (answer?.kind === "refused") return answer;
  const preferred = tabProject ?? lastProject;
  const candidates = answer === null ? readable : answer.projects;
  if (preferred !== null && candidates.includes(preferred)) return { kind: "open", projectId: preferred };
  if (candidates.length === 1 && candidates[0] !== undefined) return { kind: "open", projectId: candidates[0] };
  return { kind: "choose", choices: candidates };
}

/** The projects a section opens in without asking (IM-PROJECTS, 24 Nov): DMW's own is read-only, so only where no other can be opened. */
export function sectionProjects(openable: readonly ProjectSummary[]): readonly string[] {
  const others = openable.filter((project) => !project.installationOwned);
  return (others.length === 0 ? openable : others).map(({ projectId }) => projectId);
}
