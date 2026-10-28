import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Link, Outlet, useLocation, useParams } from "react-router";
import type { ContentVersion } from "../../api/content/workflowsApi";
import { chosenProjectPermits, useProjects } from "../../projects/projectContext";
import { useLoad } from "../../shared/loading/useLoad";
import ButtonLink from "../../ui/buttons/ButtonLink";
import StatusMessage from "../../ui/feedback/StatusMessage";
import ReleaseButton from "../knowledgeData/releases/ReleaseButton";
import { RELEASE_ACTION } from "../knowledgeData/releases/releasePermission";
import { labelOf, useVersionLabels } from "../versions/labels/useVersionLabels";
import { modelVersionName } from "../versions/labels/versionChoiceText";
import { listModelVersions } from "./modelVersions";
import type { DataModelContext } from "./page/dataModelContext";
import { dataModelPageOfPath, dataModelPagePath, namesOneResource, pageShowsModelVersion, type DataModelPage } from "./page/dataModelPages";
import ModelVersionPicker from "./page/ModelVersionPicker";

/** The pages the header opens, beside "Release…" (F77): the terms' checks, then the results
 * made against the model and their releases. */
const LINKED_PAGES = ["checks", "instances", "releases"] as const satisfies readonly DataModelPage[];

/**
 * The Data model page (F19; the code keeps the name "ontology"), with one navigation level as
 * v1's (F77): the header names the page and the model version once, by its release number,
 * and opens the version's checks, the extraction results and the releases; "Release…"
 * releases accepted results (knowledge-data.md K-12, F2). Below it, the terms, with their
 * kinds as the one row, or the page the header opened, with the way back in its title.
 */
export default function OntologyPage() {
  const { t } = useTranslation();
  const projects = useProjects();
  const projectId = projects.selectedProjectId;
  const { pathname } = useLocation();
  return (
    <div className="flex flex-col gap-4 py-4 lg:h-full">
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
  const { t, i18n } = useTranslation();
  const { pathname } = useLocation();
  const { ontologyVersion } = useParams();
  const load = useCallback((signal: AbortSignal) => listModelVersions(projectId, signal), [projectId]);
  const { state: versions, reload: reloadVersions } = useLoad(load);
  const labels = useVersionLabels(projectId, {
    itemVersions: [],
    collectionVersions: versions.status === "loaded" ? versions.value.map((version) => version.reference) : [],
  });
  const page = dataModelPageOfPath(pathname);
  const chosenVersion = ontologyVersion ?? null;
  const versionName = (version: ContentVersion) => modelVersionName(labelOf(labels, version.reference), version, i18n.resolvedLanguage);
  const context: DataModelContext = { projectId, versions, reloadVersions, chosenVersion, versionName };
  const termsPath = dataModelPagePath("terms", pageShowsModelVersion(page) ? chosenVersion : null);
  return (
    <>
      <header className="flex flex-wrap items-end gap-x-3 gap-y-2">
        <h2 className="app-title text-xl font-semibold">
          {page === "terms" ? (
            t("ontologyViewer.title")
          ) : (
            <>
              <Link to={termsPath} className="app-link">{t("ontologyViewer.title")}</Link>
              <span className="app-text-muted" aria-hidden="true"> › </span>
              {t(`ontologyViewer.pages.${page}`)}
            </>
          )}
        </h2>
        {pageShowsModelVersion(page) && versions.status === "loaded" ? (
          <ModelVersionPicker page={page} versions={versions.value} labels={labels} chosenVersion={chosenVersion} />
        ) : null}
        <nav className="ml-auto flex flex-wrap items-center gap-2" aria-label={t("ontologyViewer.pages.label")}>
          {LINKED_PAGES.filter((linked) => linked !== page).map((linked) => (
            <ButtonLink key={linked} to={dataModelPagePath(linked, chosenVersion)}>
              {t(`ontologyViewer.pages.${linked}`)}
            </ButtonLink>
          ))}
          <ReleaseButton projectId={projectId} canRelease={canRelease} />
        </nav>
      </header>
      <Outlet context={context} />
    </>
  );
}
