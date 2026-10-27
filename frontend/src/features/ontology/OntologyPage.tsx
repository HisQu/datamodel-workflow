import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Outlet, useLocation, useParams } from "react-router";
import { chosenProjectPermits, useProjects } from "../../projects/projectContext";
import { useLoad } from "../../shared/loading/useLoad";
import StatusMessage from "../../ui/feedback/StatusMessage";
import PageNav from "../../ui/navigation/PageNav";
import ReleaseButton from "../knowledgeData/releases/ReleaseButton";
import { RELEASE_ACTION } from "../knowledgeData/releases/releasePermission";
import { listModelVersions } from "./modelVersions";
import type { DataModelContext } from "./page/dataModelContext";
import { DATA_MODEL_TABS, dataModelTabOfPath, dataModelTabPath, namesOneResource, tabShowsModelVersion } from "./page/dataModelTabs";
import ModelVersionPicker from "./page/ModelVersionPicker";

/**
 * The Data model page (F19; the code keeps the name "ontology"): the model and the data made
 * against it, as tabs under the title, GitHub's and WebProtégé's way (F11, the proposal's
 * candidate A, our interpretation for Johannes's review). The version picker in the header
 * applies to Model and Checks; "Release…" at the top right releases accepted results
 * against a model version (knowledge-data.md K-12, F2).
 */
export default function OntologyPage() {
  const { t } = useTranslation();
  const projects = useProjects();
  const projectId = projects.selectedProjectId;
  const { pathname } = useLocation();
  return (
    <div className="flex-1 space-y-4 p-4">
      {projectId === null ? (
        <>
          <h2 className="app-title text-xl font-semibold">{t("ontologyViewer.title")}</h2>
          {namesOneResource(pathname) ? (
            <Outlet />
          ) : (
            <StatusMessage tone="info" title={t("ontologyViewer.noProjectTitle")}>
              {t("ontologyViewer.noProjectBody")}
            </StatusMessage>
          )}
        </>
      ) : (
        <ProjectDataModel key={projectId} projectId={projectId} canRelease={chosenProjectPermits(projects, RELEASE_ACTION)} />
      )}
    </div>
  );
}

function ProjectDataModel({ projectId, canRelease }: { projectId: string; canRelease: boolean }) {
  const { t } = useTranslation();
  const { pathname } = useLocation();
  const { ontologyVersion } = useParams();
  const load = useCallback((signal: AbortSignal) => listModelVersions(projectId, signal), [projectId]);
  const { state: versions, reload: reloadVersions } = useLoad(load);
  const tab = dataModelTabOfPath(pathname);
  const chosenVersion = ontologyVersion ?? null;
  const context: DataModelContext = { projectId, versions, reloadVersions, chosenVersion };
  return (
    <>
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="app-title flex-1 text-xl font-semibold">{t("ontologyViewer.title")}</h2>
        {tabShowsModelVersion(tab) && versions.status === "loaded" ? (
          <ModelVersionPicker tab={tab} versions={versions.value} chosenVersion={chosenVersion} />
        ) : null}
        <ReleaseButton projectId={projectId} canRelease={canRelease} />
      </div>
      <PageNav
        label={t("ontologyViewer.tabs.label")}
        pages={DATA_MODEL_TABS.map((candidate) => ({
          path: dataModelTabPath(candidate, tabShowsModelVersion(candidate) ? chosenVersion : null),
          label: t(`ontologyViewer.tabs.${candidate}`),
          // The latest model is the page's own address, which every other tab lies below.
          end: candidate === "model" && chosenVersion === null,
        }))}
      />
      <Outlet context={context} />
    </>
  );
}
