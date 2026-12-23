import {
  useCallback,
  useContext,
  useEffect,
  useEffectEvent,
  useMemo,
  useRef,
  useState,
  type ReactElement,
} from "react";
import { useTranslation } from "react-i18next";
import { createPath, useLocation } from "react-router";
import ErrorNotice from "../../errors/ErrorNotice";
import ProjectOutOfReach from "../../projects/ProjectOutOfReach";
import { readLastProject } from "../../projects/lastProject";
import { useProjectList, useProjects } from "../../projects/projectContext";
import { useLoad } from "../../shared/loading/useLoad";
import { placeAddress } from "../../shared/routing/appPaths";
import { isOutsideProjects, thingNamedBy, type ThingKind, type ThingNamed } from "../../shared/routing/routeScopes";
import LoadStatus from "../../ui/feedback/LoadStatus";
import { currentPlaceOf } from "./legacyLinks";
import ProjectChooser from "./ProjectChooser";
import {
  askThingProjects,
  projectForPlace,
  sectionProjects,
  ThingProjectsContext,
  type PlaceProject,
} from "./thingProjects";
import { useWorkspace } from "./useWorkspace";
import { pathParts } from "./workspaceAddress";

/**
 * A work tab's place shows only in its own project (Q-37). Under a project's address, a place
 * that names a thing (`ROUTE_SCOPES`) waits until the thing's project is known: this tab's,
 * it shows; another the person can read, the address becomes that project's; one they can't,
 * the tab says so as a tab of that project does; not found, or the check failed, the shared
 * error notice says so (a failure with a retry). Outside every project, a place opens in its
 * thing's project, a section in the default one (the last worked in, else the only one), and
 * otherwise the person chooses.
 *
 * Returns what the tab shows instead of its place until then (waiting, the chooser, a refusal
 * or a failure), and `null` once the place shows here: the tab's page and its sidebar both
 * wait for it (`TabPage`), so neither reads anything of a thing before its project is known.
 */
export function usePlaceGate(): ReactElement | null {
  const { selectedProjectId: tabProject } = useProjects();
  const location = useLocation();
  // Outside every project, the address may be one from before Q-37, whose renamed sections open as they are now.
  const place = tabProject === null ? currentPlaceOf(location) : createPath(location);
  const { pathname, search } = pathParts(place);
  const thing = thingNamedBy(pathname, search);
  const asked = tabProject === null ? !isOutsideProjects(pathname) : thing !== null;
  const held = useProjectOfPlace(
    asked ? { place, thingKind: thing?.kind ?? null, thingId: thing?.id ?? "", tabProject } : null,
  );
  return asked ? held : null;
}

interface PlaceAsked {
  readonly place: string;
  readonly thingKind: ThingKind | null;
  readonly thingId: string;
  readonly tabProject: string | null;
}

/** What the tab shows while `asked`'s project is decided or isn't this tab's; `null` once the place opens here, or when nothing is asked. */
function useProjectOfPlace(asked: PlaceAsked | null): ReactElement | null {
  const { t } = useTranslation();
  const workspace = useWorkspace();
  const cache = useContext(ThingProjectsContext);
  const { projects, mayChoose, reloadProjects } = useProjectList();
  const readable = useMemo(
    () => (projects.status === "loaded" ? projects.value.filter(mayChoose).map(({ projectId }) => projectId) : null),
    [projects, mayChoose],
  );
  // DMW's own project is read-only: a section opens there only when it is the one project the person can open (IM-PROJECTS, 24 Nov).
  const sections = useMemo(
    () => (projects.status === "loaded" ? sectionProjects(projects.value.filter(mayChoose)) : null),
    [projects, mayChoose],
  );
  const sectionsNow = useRef(sections);
  useEffect(() => {
    if (sections !== null) sectionsNow.current = sections;
  });
  // The decision reads the list as it was last read, but runs again only when the thing does: a list
  // read again (a project renamed) keeps the tab's place, its page and its sidebar.
  const readableNow = useRef(readable);
  useEffect(() => {
    if (readable !== null) readableNow.current = readable;
  });
  const [listLoaded, setListLoaded] = useState(false);
  if (readable !== null && !listLoaded) setListLoaded(true);
  const isAsked = asked !== null;
  const tabProject = asked?.tabProject ?? null;
  const thingKind = asked?.thingKind ?? null;
  const thingId = asked?.thingId ?? "";
  const decide = useCallback(
    async (signal: AbortSignal): Promise<PlaceProject | null> => {
      const choices = readableNow.current;
      if (!isAsked || !listLoaded || choices === null || cache === null) return null;
      // The saved default only where the list confirms it (IM-PROJECTS, 24 Nov): never DMW's own beside another, nor a project gone.
      const saved = readLastProject();
      const lastProject = saved !== null && sectionsNow.current?.includes(saved) === true ? saved : null;
      const thing: ThingNamed | null = thingKind === null ? null : { kind: thingKind, id: thingId };
      const answer =
        thing === null ? null : await askThingProjects(cache, thing, tabProject ?? lastProject, choices, signal);
      return projectForPlace(
        answer,
        tabProject,
        lastProject,
        answer === null ? (sectionsNow.current ?? choices) : choices,
      );
    },
    [isAsked, listLoaded, cache, tabProject, thingKind, thingId],
  );
  const { state, reload } = useLoad(decide);
  const verdict = state.status === "loaded" ? state.value : null;
  const place = asked?.place ?? "";
  const openPlaceIn = (projectId: string) => {
    workspace.open(placeAddress(projectId, place), { placement: "active", replace: true });
  };
  const openIn = useEffectEvent(openPlaceIn);
  useEffect(() => {
    if (verdict?.kind === "open" && verdict.projectId !== tabProject) openIn(verdict.projectId);
  }, [verdict, tabProject]);

  // Open here, the place stays, also when the list read again fails: the project's scope still refuses for itself.
  if (!isAsked || (verdict?.kind === "open" && verdict.projectId === tabProject)) return null;
  const what = t(`projects.placeGate.things.${thingKind ?? "place"}`);
  if (projects.status === "failed")
    return <LoadStatus state={projects} loadingLabel={t("common.loading")} onRetry={reloadProjects} />;
  if (state.status === "failed")
    return (
      <ErrorNotice
        error={state.error}
        title={t("projects.placeGate.title", { thing: what })}
        onRetry={reload}
        className="p-4"
      />
    );
  if (verdict === null || verdict.kind === "open")
    return <LoadStatus state={{ status: "loading" }} loadingLabel={t("common.loading")} />;
  // In a project the person can't open, as a tab of that project says (P-B).
  if (verdict.kind === "refused") return <ProjectOutOfReach />;
  return <ProjectChooser choices={verdict.choices} onChoose={openPlaceIn} />;
}
