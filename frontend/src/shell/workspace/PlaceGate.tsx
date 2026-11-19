import { useCallback, useContext, useEffect, useEffectEvent, useMemo, useRef, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { createPath, useLocation } from "react-router";
import ErrorNotice from "../../errors/ErrorNotice";
import { readLastProject } from "../../projects/lastProject";
import { useProjectList, useProjects } from "../../projects/projectContext";
import { useLoad } from "../../shared/loading/useLoad";
import { appPaths, placeAddress } from "../../shared/routing/appPaths";
import { isOutsideProjects, thingNamedBy, type ThingKind, type ThingNamed } from "../../shared/routing/routeScopes";
import AppButton from "../../ui/buttons/AppButton";
import LoadStatus from "../../ui/feedback/LoadStatus";
import StatusMessage from "../../ui/feedback/StatusMessage";
import { currentPlaceOf } from "./legacyLinks";
import { askThingProjects, projectForPlace, ThingProjectsContext, type PlaceProject } from "./thingProjects";
import { useWorkspace } from "./useWorkspace";
import WorkspaceLink from "./WorkspaceLink";
import { pathParts } from "./workspaceAddress";

/**
 * A work tab's page shows only in its own project (Q-37). Under a project's address, a page
 * that names a thing (`ROUTE_SCOPES`) waits until the thing's project is known: this tab's,
 * it shows; another the person can read, the address becomes that project's; none, or the
 * check failed, the tab says so (a failure with a retry). Outside every project, a place
 * opens in its thing's project, a section in the default one (the last worked in, else the
 * only one), and otherwise the person chooses: so does an item, which names no project.
 */
export default function PlaceGate({ children }: { children: ReactNode }) {
  const { selectedProjectId: tabProject } = useProjects();
  const location = useLocation();
  // Outside every project, the address may be one from before Q-37, whose renamed sections open as they are now.
  const place = tabProject === null ? currentPlaceOf(location) : createPath(location);
  const { pathname, search } = pathParts(place);
  const thing = thingNamedBy(pathname, search);
  const asked = tabProject === null ? !isOutsideProjects(pathname) : thing !== null;
  return asked ? <ProjectOfPlace place={place} thingKind={thing?.kind ?? null} thingId={thing?.id ?? ""} tabProject={tabProject}>{children}</ProjectOfPlace> : children;
}

interface ProjectOfPlaceProps {
  readonly place: string;
  readonly thingKind: ThingKind | null;
  readonly thingId: string;
  readonly tabProject: string | null;
  readonly children: ReactNode;
}

function ProjectOfPlace({ place, thingKind, thingId, tabProject, children }: ProjectOfPlaceProps) {
  const { t } = useTranslation();
  const workspace = useWorkspace();
  const cache = useContext(ThingProjectsContext);
  const { projects, mayChoose, reloadProjects } = useProjectList();
  const readable = useMemo(() => (projects.status === "loaded" ? projects.value.filter(mayChoose).map(({ projectId }) => projectId) : null), [projects, mayChoose]);
  // The decision reads the list as it is, but runs again only when the thing does: a list read again keeps the page.
  const readableNow = useRef(readable);
  useEffect(() => { readableNow.current = readable; });
  const listLoaded = readable !== null;
  const decide = useCallback(async (signal: AbortSignal): Promise<PlaceProject | null> => {
    const choices = readableNow.current;
    if (!listLoaded || choices === null || cache === null) return null;
    const lastProject = readLastProject();
    const thing: ThingNamed | null = thingKind === null ? null : { kind: thingKind, id: thingId };
    const answer = thing === null ? null : await askThingProjects(cache, thing, tabProject ?? lastProject, choices, signal);
    return projectForPlace(answer, tabProject, lastProject, choices);
  }, [listLoaded, cache, tabProject, thingKind, thingId]);
  const { state, reload } = useLoad(decide);
  const verdict = state.status === "loaded" ? state.value : null;
  const openPlaceIn = (projectId: string) => { workspace.open(placeAddress(projectId, place), { placement: "active", replace: true }); };
  const openIn = useEffectEvent(openPlaceIn);
  useEffect(() => {
    if (verdict?.kind === "open" && verdict.projectId !== tabProject) openIn(verdict.projectId);
  }, [verdict, tabProject]);

  const what = t(`projects.placeGate.things.${thingKind ?? "place"}`);
  if (projects.status === "failed") return <LoadStatus state={projects} loadingLabel={t("common.loading")} onRetry={reloadProjects} />;
  if (state.status === "failed") return <ErrorNotice error={state.error} title={t("projects.placeGate.title", { thing: what })} onRetry={reload} className="p-4" />;
  if (verdict?.kind === "open" && verdict.projectId === tabProject) return children;
  if (verdict === null || verdict.kind === "open") return <LoadStatus state={{ status: "loading" }} loadingLabel={t("common.loading")} />;
  if (verdict.kind === "unreachable") {
    return (
      <div className="max-w-lg p-4">
        <StatusMessage tone="warning" title={t("projects.placeGate.title", { thing: what })}>
          <p>{t(`projects.placeGate.${verdict.reason}`)}</p>
          <WorkspaceLink route={appPaths.projects()} className="app-link underline">{t("projects.outOfReach.action")}</WorkspaceLink>
        </StatusMessage>
      </div>
    );
  }
  return <ProjectChooser choices={verdict.choices} onChoose={openPlaceIn} />;
}

/** Where opening the place would be a guess between projects, the person chooses; the choice completes the address. */
function ProjectChooser({ choices, onChoose }: { choices: readonly string[]; onChoose: (projectId: string) => void }) {
  const { t } = useTranslation();
  const { projects } = useProjectList();
  const names = new Map(projects.status === "loaded" ? projects.value.map((project) => [project.projectId, project.name]) : []);
  return (
    <div className="space-y-4 p-4">
      <StatusMessage tone="info" title={t("projects.placeChooser.title")}>
        {choices.length === 0 ? t("projects.placeChooser.none") : t("projects.placeChooser.text")}
      </StatusMessage>
      <ul className="space-y-1">
        {choices.map((projectId) => (
          <li key={projectId}>
            <AppButton variant="secondary" size="sm" onClick={() => { onChoose(projectId); }}>{names.get(projectId) ?? projectId}</AppButton>
          </li>
        ))}
      </ul>
    </div>
  );
}
