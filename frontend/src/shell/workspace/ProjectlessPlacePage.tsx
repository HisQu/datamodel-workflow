import { useCallback, useEffect, useEffectEvent } from "react";
import { useTranslation } from "react-i18next";
import { useLocation } from "react-router";
import { listCorpora } from "../../api/content/corporaApi";
import { getImportProposal } from "../../api/content/importProposalsApi";
import { getReview } from "../../api/content/reviewsApi";
import { findLatestDocumentVersion, readSourceDocument } from "../../api/content/sourcesApi";
import { getDataset } from "../../api/knowledgeData/knowledgeDataApi";
import { readBatch } from "../../api/threads/batchesApi";
import { readThread } from "../../api/threads/threadsApi";
import { readPreparationAddress } from "../../features/threads";
import { readLastProject } from "../../projects/lastProject";
import { useProjects } from "../../projects/projectContext";
import { useLoad } from "../../shared/loading/useLoad";
import { placeAddress } from "../../shared/routing/appPaths";
import AppButton from "../../ui/buttons/AppButton";
import LoadStatus from "../../ui/feedback/LoadStatus";
import StatusMessage from "../../ui/feedback/StatusMessage";
import { currentPlaceOf, projectForPlace, thingNamedBy, type PlaceProject, type ThingNamed } from "./legacyLinks";
import { useWorkspace } from "./useWorkspace";
import { pathParts } from "./workspaceAddress";

/**
 * An address that names a place but no project: one saved, bookmarked or written before the
 * project was part of every address (Q-37), or a place opened from a page outside every
 * project. It opens the place in its project (`projectForPlace`), replacing this address;
 * where that would be a guess between projects, the person chooses, and the choice completes
 * the address.
 */
export default function ProjectlessPlacePage() {
  const { t } = useTranslation();
  const workspace = useWorkspace();
  const openIn = useEffectEvent((projectId: string, place: string) => { workspace.open(placeAddress(projectId, place), { placement: "active", replace: true }); });
  const location = useLocation();
  const { projects, mayChoose, reloadProjects } = useProjects();
  const place = currentPlaceOf(location);
  const openable = projects.status === "loaded" ? projects.value.filter(mayChoose).map(({ projectId }) => projectId) : null;
  const openableKey = openable?.join("\n") ?? null;
  // Finding the project runs once per address and list of projects, not per render.
  const decide = useCallback(async (signal: AbortSignal): Promise<PlaceProject | null> => {
    if (openableKey === null) return null;
    const choices = openableKey === "" ? [] : openableKey.split("\n");
    const { pathname, search } = pathParts(place);
    const thingProjects = await projectsOfThing(thingNamedBy(pathname), search, choices, signal);
    return projectForPlace(thingProjects, readLastProject(), choices);
  }, [place, openableKey]);
  const { state: decision } = useLoad(decide);
  const decided = decision.status === "loaded" ? decision.value : null;
  useEffect(() => {
    if (decided?.kind === "open") openIn(decided.projectId, place);
  }, [decided, place]);

  if (projects.status !== "loaded") return <LoadStatus state={projects} loadingLabel={t("common.loading")} onRetry={reloadProjects} />;
  if (decided?.kind !== "choose") return <LoadStatus state={{ status: "loading" }} loadingLabel={t("common.loading")} />;
  const names = new Map(projects.value.map((project) => [project.projectId, project.name]));
  return (
    <div className="space-y-4 p-4">
      <StatusMessage tone="info" title={t("projects.placeChooser.title")}>
        {decided.choices.length === 0 ? t("projects.placeChooser.none") : t("projects.placeChooser.text")}
      </StatusMessage>
      <ul className="space-y-1">
        {decided.choices.map((projectId) => (
          <li key={projectId}>
            <AppButton variant="secondary" size="sm" onClick={() => { workspace.open(placeAddress(projectId, place), { placement: "active", replace: true }); }}>
              {names.get(projectId) ?? projectId}
            </AppButton>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** The projects the thing an address (`search`: its query) names lives in; `null` when it names none or can't be read now. */
async function projectsOfThing(thing: ThingNamed | null, search: string, openable: readonly string[], signal: AbortSignal): Promise<readonly string[] | null> {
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
        // A document lives in one corpus, and a corpus in one project: the project among those the person can open that holds it.
        const reference = thing.version === null ? await findLatestDocumentVersion(thing.documentId, signal) : { documentId: thing.documentId, version: thing.version };
        const { corpusId } = await readSourceDocument(reference, signal);
        const holding = await Promise.all(openable.map(async (projectId) => ((await listCorpora(projectId, signal)).some((corpus) => corpus.corpusId === corpusId) ? projectId : null)));
        const projects = holding.filter((projectId): projectId is string => projectId !== null);
        return projects.length === 0 ? null : projects;
      }
    }
  } catch {
    // Unreadable now (no access, gone, offline): the place opens where the address can't say, and its page says what it finds.
    return null;
  }
}
