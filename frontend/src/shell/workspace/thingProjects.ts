import { createContext } from "react";
import { readCorpusProject } from "../../api/content/corporaApi";
import { getImportProposal } from "../../api/content/importProposalsApi";
import { getItemVersion } from "../../api/content/itemsApi";
import { getReview } from "../../api/content/reviewsApi";
import { findDocumentCorpus } from "../../api/content/sourcesApi";
import { listContentVersions } from "../../api/content/workflowsApi";
import { getDataset } from "../../api/knowledgeData/knowledgeDataApi";
import { readBatch } from "../../api/threads/batchesApi";
import { readThread } from "../../api/threads/threadsApi";
import { isProblemWithCode, toUiError, UiErrorException } from "../../errors/uiError";
import { readPreparationAddress } from "../../features/threads";
import { SharedReads } from "../../shared/loading/sharedReads";
import { parseDocumentAddress } from "../../shared/references/contentReferences";
import type { ThingNamed } from "../../shared/routing/routeScopes";

/**
 * Which projects hold a thing an address names (Q-37), or that it is in a project the person
 * can't open (`refused`); a thing that is not found throws its read's answer. An item (a
 * process schema too) names no project of its own: a library's item belongs to every project
 * that pins it, and one at a change set's version to none's latest content, so its read says
 * only whether the person may read it (`anyProject`); so does an address its page can't read.
 */
export type ThingProjects = { readonly kind: "held"; readonly projects: readonly string[] } | { readonly kind: "anyProject" } | { readonly kind: "refused" };

/** Where a place opens: in a project, by the person's choice among `choices`, or in none the person can open. */
export type PlaceProject = { readonly kind: "open"; readonly projectId: string } | { readonly kind: "choose"; readonly choices: readonly string[] } | { readonly kind: "refused" };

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
 * proposal and release name their project, a document its corpus, which names its project; an
 * item says whether the person may read it. A data model version names none: each project
 * among `readable` is asked whether it holds that commit, `preferred` first and the others only
 * when it doesn't. Throws when a read failed or found nothing.
 */
export function askThingProjects(cache: SharedReads<ThingProjects>, thing: ThingNamed, preferred: string | null, readable: readonly string[], signal: AbortSignal): Promise<ThingProjects> {
  const askedInProjects = thing.kind === "dataModelVersion";
  const key = `${thing.kind}:${thing.id}${askedInProjects ? `@${preferred ?? ""}` : ""}`;
  return cache.read(key, (readSignal) => (askedInProjects ? projectsHolding(thing, preferred, readable, readSignal) : projectNamedBy(thing, readSignal)), signal);
}

async function projectNamedBy(thing: ThingNamed, signal: AbortSignal): Promise<ThingProjects> {
  try {
    if (thing.kind === "item") {
      await getItemVersion(thing.id, signal);
      return { kind: "anyProject" };
    }
    const projectId = await namedProject(thing, signal);
    return projectId === null ? { kind: "anyProject" } : { kind: "held", projects: [projectId] };
  } catch (caught) {
    if (isProblemWithCode(toUiError(caught), "permission_denied")) return { kind: "refused" };
    throw caught;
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
  let own: boolean | UiErrorException = false;
  if (preferred !== null && readable.includes(preferred)) {
    own = await holdingIn(thing, preferred, signal);
    if (own === true) return { kind: "held", projects: [preferred] };
  }
  const others = readable.filter((projectId) => projectId !== preferred);
  const answers = await Promise.all(others.map((projectId) => holdingIn(thing, projectId, signal)));
  const projects = others.filter((_, index) => answers[index] === true);
  if (projects.length > 0) return { kind: "held", projects };
  // Held by none: a project's own answer says why.
  throw [own, ...answers].find((answer) => answer instanceof UiErrorException) ?? new UiErrorException({ kind: "invalidAddress", address: thing.id });
}

/** `true` when project `projectId`'s content holds data model version (commit) `thing.id`; `false` without content; else its read's refusal. */
async function holdingIn(thing: ThingNamed, projectId: string, signal: AbortSignal): Promise<boolean | UiErrorException> {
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
 * every project in `readable`. A thing that names no project of its own shows in the tab's
 * project; outside every project the person chooses, never the project last worked in.
 */
export function projectForPlace(answer: ThingProjects | null, tabProject: string | null, lastProject: string | null, readable: readonly string[]): PlaceProject {
  if (answer?.kind === "refused") return answer;
  if (answer?.kind === "anyProject") return tabProject === null ? { kind: "choose", choices: readable } : { kind: "open", projectId: tabProject };
  const preferred = tabProject ?? lastProject;
  const candidates = answer === null ? readable : answer.projects;
  if (preferred !== null && candidates.includes(preferred)) return { kind: "open", projectId: preferred };
  if (candidates.length === 1 && candidates[0] !== undefined) return { kind: "open", projectId: candidates[0] };
  return { kind: "choose", choices: candidates };
}
