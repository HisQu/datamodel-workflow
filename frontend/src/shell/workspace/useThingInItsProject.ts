import { useCallback, useEffect, useEffectEvent } from "react";
import { createPath, useLocation } from "react-router";
import { useProjects } from "../../projects/projectContext";
import { useLoad } from "../../shared/loading/useLoad";
import { placeAddress } from "../../shared/routing/appPaths";
import { projectsOfPlace, thingPlaceOf } from "./thingProjects";
import { useWorkspace } from "./useWorkspace";

/**
 * In a tab of one project, a place that names a thing of another project (a link written
 * there) moves to the thing's own project's address, in place of this one (Q-37). Asked of the
 * one resolver once per thing the tab shows, not per step within it. A document is looked for
 * in the tab's project only: browsing documents reads no other project's corpora.
 */
export function useThingInItsProject(): void {
  const { selectedProjectId: tabProject } = useProjects();
  const { open } = useWorkspace();
  const place = createPath(useLocation());
  const thingPlace = thingPlaceOf(place);
  const moveTo = useEffectEvent((projectId: string) => { open(placeAddress(projectId, place), { placement: "active", replace: true }); });
  const resolve = useCallback(
    (signal: AbortSignal) => (thingPlace === null || tabProject === null ? Promise.resolve(null) : projectsOfPlace(thingPlace, [tabProject], signal)),
    [thingPlace, tabProject],
  );
  const { state } = useLoad(resolve);
  const owner = state.status === "loaded" && state.value?.length === 1 ? state.value[0] : undefined;
  useEffect(() => {
    if (owner !== undefined && tabProject !== null && owner !== tabProject) moveTo(owner);
  }, [owner, tabProject]);
}
