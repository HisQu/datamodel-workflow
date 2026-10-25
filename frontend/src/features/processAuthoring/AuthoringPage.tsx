import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { appPaths } from "../../shared/routing/appPaths";
import ErrorNotice from "../../errors/ErrorNotice";
import { useProjects } from "../../projects/projectContext";
import LoadingIndicator from "../../ui/feedback/LoadingIndicator";
import type { LibraryTab } from "../workflows/library/libraryTabs";
import { useAuthoringOptions, type AuthoringOptions } from "./draft/authoringOptions";

interface AuthoringPageProps {
  /** The library tab the breadcrumb leads back to. */
  tab: LibraryTab;
  title: string;
  intro: string;
  /** The form, once the project's items and the step catalogue are read. */
  children: (projectId: string, options: AuthoringOptions) => ReactNode;
}

/** The frame of every authoring form: breadcrumb, title, what the item is, then the form. */
export default function AuthoringPage({ tab, title, intro, children }: AuthoringPageProps) {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  return (
    <div className="mx-auto max-w-7xl space-y-4 py-4">
      <nav className="text-xs" aria-label={t("authoring.breadcrumb")}>
        <Link to={appPaths.workflows(tab)} className="app-link underline">{t("authoring.library.title")}</Link>
        {" › "}
        <Link to={appPaths.workflows(tab)} className="app-link underline">{t(`authoring.library.tabs.${tab}`)}</Link>
      </nav>
      <header className="space-y-1">
        <h2 className="app-title text-xl font-bold">{title}</h2>
        <p className="app-text-muted max-w-3xl text-sm">{intro}</p>
      </header>
      {projectId === null ? (
        <Link to={appPaths.projects()} className="app-link text-sm underline">{t("threads.list.chooseProject")}</Link>
      ) : (
        <WithOptions projectId={projectId}>{children}</WithOptions>
      )}
    </div>
  );
}

function WithOptions({ projectId, children }: { projectId: string; children: AuthoringPageProps["children"] }) {
  const { t } = useTranslation();
  const { state, reload } = useAuthoringOptions(projectId);
  if (state.status === "loading") {
    return <LoadingIndicator label={t("authoring.loadingOptions")} className="py-10" />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} onRetry={reload} />;
  }
  return (
    <>
      {state.value.catalogue.status === "failed" ? (
        <div className="space-y-1">
          <p className="app-help-text text-sm">{t("authoring.catalogueMissing")}</p>
          <ErrorNotice error={state.value.catalogue.error} compact={true} />
        </div>
      ) : null}
      {children(projectId, state.value)}
    </>
  );
}
