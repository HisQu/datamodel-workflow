import { createContext } from "react";
import { readCorpusProject } from "../../api/content/corporaApi";
import { getImportProposal } from "../../api/content/importProposalsApi";
import { getItemVersionById } from "../../api/content/itemsApi";
import { getReview } from "../../api/content/reviewsApi";
import { findDocumentCorpus } from "../../api/content/sourcesApi";
import { listContentVersions } from "../../api/content/workflowsApi";
import { getDataset } from "../../api/knowledgeData/knowledgeDataApi";
import { readBatch } from "../../api/threads/batchesApi";
import { readThread } from "../../api/threads/threadsApi";
import { isProblemWithCode, toUiError } from "../../errors/uiError";
import { readPreparationAddress } from "../../features/threads";
import { SharedReads } from "../../shared/loading/sharedReads";
import { parseDocumentAddress } from "../../shared/references/contentReferences";
import type { ThingNamed } from "../../shared/routing/routeScopes";

/** Which projects hold a thing an address names (Q-37), or why none can be named. */
export type ThingProjects =
  | { readonly kind: "held"; readonly projects: readonly string[] }
  | { readonly kind: "unreachable"; readonly reason: "notFound" | "refused" };

/** Where a place opens: in a project, by the person's choice among `choices`, or nowhere and why. */
export type PlaceProject =
  | { readonly kind: "open"; readonly projectId: string }
  | { readonly kind: "choose"; readonly choices: readonly string[] }
  | Extract<ThingProjects, { kind: "unreachable" }>;

const NOT_FOUND = { kind: "unreachable", reason: "notFound" } as const;

/**
 * Each work tab's answers, kept for the tab's life (`TabHost`): one read per thing per tab,
 * shared by the gate before and after it moves the tab to the thing's project. A failure is
 * not kept, so trying again reads again.
 */
export const ThingProjectsContext = createContext<SharedReads<ThingProjects> | null>(null);
const THINGS_PER_TAB = 32;
export const newThingProjectsCache = () => new SharedReads<ThingProjects>(THINGS_PER_TAB);

/**
 * Which projects hold `thing`, by its kind's read: a Run, preparation, batch, review, import
 * proposal and release name their project, a document its corpus, which names its project.
 * A data model version and an item (a process schema too) name none: each project among
 * `readable` is asked whether it holds it, `preferred` first and the others only when it doesn't.
 * Throws when a read failed (no answer, a server error).
 */
export function askThingProjects(cache: SharedReads<ThingProjects>, thing: ThingNamed, preferred: string | null, readable: readonly string[], signal: AbortSignal): Promise<ThingProjects> {
  const askedInProjects = thing.kind === "dataModelVersion" || thing.kind === "item";
  const key = `${thing.kind}:${thing.id}${askedInProjects ? `@${preferred ?? ""}` : ""}`;
  return cache.read(key, (readSignal) => (askedInProjects ? projectsHolding(thing, preferred, readable, readSignal) : projectNamedBy(thing, readSignal)), signal);
}

async function projectNamedBy(thing: ThingNamed, signal: AbortSignal): Promise<ThingProjects> {
  try {
    const projectId = await namedProject(thing, signal);
    return projectId === null ? NOT_FOUND : { kind: "held", projects: [projectId] };
  } catch (caught) {
    const absent = absence(caught);
    if (absent === null) throw caught;
    return { kind: "unreachable", reason: absent };
  }
}

async function namedProject(thing: ThingNamed, signal: AbortSignal): Promise<string | null> {
  switch (thing.kind) {
    case "run":
      return (await readThread(thing.id, signal)).projectId;
    case "preparation":
      return readPreparationAddress(new URLSearchParams(thing.id))?.intent.projectId ?? null;
    case "batch":
      return (await readBatch(thing.id, signal)).projectId;
    case "review":
      return (await getReview(thing.id, signal)).changeSet.projectId;
    case "importProposal":
      return (await getImportProposal(thing.id, signal)).changeSet.projectId;
    case "release":
      return (await getDataset(thing.id, signal)).projectId;
    case "document": {
      const document = parseDocumentAddress(thing.id);
      return document === null ? null : readCorpusProject(await findDocumentCorpus(document.documentId, signal), signal);
    }
    case "dataModelVersion":
    case "item":
      return null;
  }
}

async function projectsHolding(thing: ThingNamed, preferred: string | null, readable: readonly string[], signal: AbortSignal): Promise<ThingProjects> {
  if (preferred !== null && readable.includes(preferred) && (await holds(thing, preferred, signal))) return { kind: "held", projects: [preferred] };
  const others = readable.filter((projectId) => projectId !== preferred);
  const holding = await Promise.all(others.map(async (projectId) => ((await holds(thing, projectId, signal)) ? projectId : null)));
  const projects = holding.filter((projectId): projectId is string => projectId !== null);
  return projects.length === 0 ? NOT_FOUND : { kind: "held", projects };
}

/** Whether project `projectId` holds a data model version (its commit) or an item (at its latest content). */
async function holds(thing: ThingNamed, projectId: string, signal: AbortSignal): Promise<boolean> {
  try {
    if (thing.kind === "dataModelVersion") return (await listContentVersions(projectId, signal, thing.id)).length > 0;
    const itemId = parseDocumentAddress(thing.id)?.documentId;
    if (itemId === undefined) return false;
    await getItemVersionById(projectId, itemId, null, signal);
    return true;
  } catch (caught) {
    if (absence(caught) === null) throw caught;
    return false;
  }
}

/** Why a read named nothing; `null` for a failure (no answer, a server error), which is tried again. */
function absence(caught: unknown): "notFound" | "refused" | null {
  const error = toUiError(caught);
  if (isProblemWithCode(error, "permission_denied")) return "refused";
  return error.kind === "problem" && error.problem.status < 500 ? "notFound" : null;
}

/**
 * Where a place opens (Q-37), given which projects hold the thing it names (`null` for a
 * section): `preferred`, the tab's project or else the one last worked in, where that holds it;
 * else the one project that does; never a guess between two: then the person chooses. A section
 * is held by every project in `readable`.
 */
export function projectForPlace(answer: ThingProjects | null, preferred: string | null, readable: readonly string[]): PlaceProject {
  if (answer?.kind === "unreachable") return answer;
  const candidates = answer === null ? readable : answer.projects;
  if (preferred !== null && candidates.includes(preferred)) return { kind: "open", projectId: preferred };
  if (candidates.length === 1 && candidates[0] !== undefined) return { kind: "open", projectId: candidates[0] };
  return { kind: "choose", choices: candidates };
}
