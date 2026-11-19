import { listCorpora } from "../../api/content/corporaApi";
import { getImportProposal } from "../../api/content/importProposalsApi";
import { getReview } from "../../api/content/reviewsApi";
import { findLatestDocumentVersion, readSourceDocument } from "../../api/content/sourcesApi";
import { getDataset } from "../../api/knowledgeData/knowledgeDataApi";
import { readBatch } from "../../api/threads/batchesApi";
import { readThread } from "../../api/threads/threadsApi";
import { readPreparationAddress } from "../../features/threads";
import { thingNamedBy, type ThingNamed } from "./legacyLinks";
import { pathParts } from "./workspaceAddress";
import type { AppPath } from "./workspaceTypes";

/**
 * The project of the thing a place names, by its kind (Q-37): the one resolver, asked by an
 * address without a project (`ProjectlessPlacePage`) and by a tab whose address names another
 * project than the thing's (`useThingInItsProject`). A document is looked for in `candidates`'
 * corpora. `null` when the place names no thing, or it can't be read now.
 */
export function projectsOfPlace(place: AppPath, candidates: readonly string[], signal: AbortSignal): Promise<readonly string[] | null> {
  const { pathname, search } = pathParts(place);
  return projectsOfThing(thingNamedBy(pathname), search, candidates, signal);
}

/** The part of `place` that names its thing (its path; a preparation's query too), or `null` when it names none: it changes exactly when the thing does. */
export function thingPlaceOf(place: AppPath): AppPath | null {
  const { pathname, search } = pathParts(place);
  const thing = thingNamedBy(pathname);
  if (thing === null) return null;
  return thing.kind === "preparation" ? `${pathname}${search}` : pathname;
}

async function projectsOfThing(thing: ThingNamed | null, search: string, candidates: readonly string[], signal: AbortSignal): Promise<readonly string[] | null> {
  try {
    switch (thing?.kind) {
      case undefined:
        return null;
      case "run":
        return [(await readThread(thing.threadId, signal)).projectId];
      case "preparation": {
        const intent = readPreparationAddress(new URLSearchParams(search))?.intent;
        return intent === undefined ? null : [intent.projectId];
      }
      case "batch":
        return [(await readBatch(thing.batchId, signal)).projectId];
      case "review":
        return [(await getReview(thing.changeSetId, signal)).changeSet.projectId];
      case "importProposal":
        return [(await getImportProposal(thing.changeSetId, signal)).changeSet.projectId];
      case "release":
        return [(await getDataset(thing.datasetId, signal)).projectId];
      case "document": {
        // A document lives in one corpus, and a corpus in one project: the candidate that holds it.
        const reference = thing.version === null ? await findLatestDocumentVersion(thing.documentId, signal) : { documentId: thing.documentId, version: thing.version };
        const { corpusId } = await readSourceDocument(reference, signal);
        const holding = await Promise.all(candidates.map(async (projectId) => ((await listCorpora(projectId, signal)).some((corpus) => corpus.corpusId === corpusId) ? projectId : null)));
        const projects = holding.filter((projectId): projectId is string => projectId !== null);
        return projects.length === 0 ? null : projects;
      }
    }
  } catch {
    // Unreadable now (no access, gone, offline): the address can't say, and the page says what it finds.
    return null;
  }
}
