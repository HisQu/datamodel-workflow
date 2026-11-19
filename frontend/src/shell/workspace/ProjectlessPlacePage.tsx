import { useCallback, useEffect, useEffectEvent } from "react";
import { useTranslation } from "react-i18next";
import { useLocation } from "react-router";
import { readLastProject } from "../../projects/lastProject";
import { useProjects } from "../../projects/projectContext";
import { useLoad } from "../../shared/loading/useLoad";
import { placeAddress } from "../../shared/routing/appPaths";
import AppButton from "../../ui/buttons/AppButton";
import LoadStatus from "../../ui/feedback/LoadStatus";
import StatusMessage from "../../ui/feedback/StatusMessage";
import { currentPlaceOf, projectForPlace, type PlaceProject } from "./legacyLinks";
import { projectsOfPlace } from "./thingProjects";
import { useWorkspace } from "./useWorkspace";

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
    return projectForPlace(await projectsOfPlace(place, choices, signal), readLastProject(), choices);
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
