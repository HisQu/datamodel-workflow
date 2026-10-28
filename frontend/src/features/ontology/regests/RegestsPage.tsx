import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { listWorkflows } from "../../../api/content/workflowsApi";
import { listHtmlPages, type HtmlPage } from "../../../api/threads/htmlPagesApi";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import AppButton from "../../../ui/buttons/AppButton";
import Chip from "../../../ui/feedback/Chip";
import EmptyState from "../../../ui/feedback/EmptyState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import { useHerePath, useThreadPreparation } from "../../threads/prepare";
import { shortReference } from "../../../shared/references/shortReferences";
import { resolveModelVersion } from "../modelVersions";
import { useDataModel } from "../page/dataModelContext";
import RegestFrame from "./RegestFrame";
import { REGEST_PAGE_OUTPUT, regestWorkflowOf } from "./regestWorkflow";

interface RegestsAtVersion {
  readonly page: HtmlPage | null;
  /** "Render the regests" at this version; `null` if the project's library lacks it. */
  readonly workflow: string | null;
}

/**
 * The regests, a prototype kept at its address until the regest viewer moves to Documents
 * (F64, F75); no longer a tab (F77). (F11 option A; Johannes, 27 Oct: "The regest tab may use
 * daniels script however we like"): the newest page Daniel's pinned regest viewer rendered
 * at the chosen model version, framed sandboxed. "Render…" opens the Thread view in
 * preparation for the Workflow that renders it. Its ideas move into DMW's own ABox view (U7).
 */
export default function RegestsPage() {
  const { t } = useTranslation();
  const { projectId, versions, reloadVersions, chosenVersion, versionName } = useDataModel();
  if (versions.status !== "loaded") {
    return <LoadStatus state={versions} loadingLabel={t("ontologyViewer.loadingVersions")} loadingClassName="py-10" onRetry={reloadVersions} />;
  }
  const resolved = resolveModelVersion(versions.value, chosenVersion);
  const latest = versions.value[0];
  if (resolved === null || latest === undefined) {
    return (
      <StatusMessage tone="info" title={t("ontologyViewer.noVersionTitle")}>
        {t("ontologyViewer.noVersionBody")}
      </StatusMessage>
    );
  }
  const name = resolved.listed === undefined ? shortReference("gitObject", resolved.commit) : versionName(resolved.listed);
  // Every model version is a commit of the one project content collection.
  const reference = resolved.listed?.reference ?? `${latest.reference.slice(0, latest.reference.indexOf("@"))}@${resolved.commit}`;
  return <VersionRegests key={reference} projectId={projectId} commit={resolved.commit} reference={reference} name={name} />;
}

function VersionRegests({ projectId, commit, reference, name }: { projectId: string; commit: string; reference: string; name: string }) {
  const { t, i18n } = useTranslation();
  const preparation = useThreadPreparation();
  const here = useHerePath();
  const load = useCallback(async (signal: AbortSignal): Promise<RegestsAtVersion> => {
    const workflow = regestWorkflowOf((await listWorkflows(projectId, commit, signal)).workflows);
    if (workflow === null) return { page: null, workflow: null };
    // Only pages "Render the regests" made at this version: another Workflow's HTML is no regest page.
    const pages = await listHtmlPages(projectId, { contentVersion: reference, workflow: workflow.reference, output: REGEST_PAGE_OUTPUT }, 1, signal);
    return { page: pages[0] ?? null, workflow: workflow.reference };
  }, [projectId, commit, reference]);
  const { state, reload } = useLoad(load);
  return (
    <section className="space-y-3" aria-labelledby="regests-title">
      <div className="flex flex-wrap items-center gap-2">
        <h3 id="regests-title" className="app-title text-base font-semibold">{t("ontologyViewer.regests.title", { version: name })}</h3>
        <Chip tone="warning">{t("ontologyViewer.regests.prototype")}</Chip>
        <span className="flex-1" />
        {state.status === "loaded" && state.value.workflow !== null ? (
          <AppButton
            variant="secondary"
            size="sm"
            onClick={() => { preparation.prepare({ kind: "run", projectId, workflow: state.value.workflow, entries: [], contentVersion: reference, returnTo: here }); }}
          >
            {t("ontologyViewer.regests.render")}
          </AppButton>
        ) : null}
      </div>
      <p className="app-text-muted max-w-4xl text-sm">{t("ontologyViewer.regests.intro")}</p>
      <StatusMessage tone="warning" className="max-w-4xl py-2">{t("ontologyViewer.regests.sparse")}</StatusMessage>
      {state.status !== "loaded" ? (
        <LoadStatus state={state} loadingLabel={t("ontologyViewer.regests.loading")} onRetry={reload} />
      ) : state.value.page === null ? (
        state.value.workflow === null ? (
          <StatusMessage tone="info" title={t("ontologyViewer.regests.noWorkflowTitle")}>{t("ontologyViewer.regests.noWorkflowBody")}</StatusMessage>
        ) : (
          <StatusMessage tone="info" title={t("ontologyViewer.regests.emptyTitle")}>
            <EmptyState>{t("ontologyViewer.regests.emptyBody")}</EmptyState>
          </StatusMessage>
        )
      ) : (
        <>
          <p className="flex flex-wrap items-baseline gap-2 text-xs">
            <span className="app-text-muted">
              {t("ontologyViewer.regests.rendered", { when: formatDateTime(state.value.page.recordedAt, i18n.language), title: state.value.page.title })}
            </span>
            <Link className="app-link" to={appPaths.thread(state.value.page.threadId, state.value.page.entryNumber)}>{t("ontologyViewer.regests.openThread")}</Link>
          </p>
          <RegestFrame page={state.value.page} commit={commit} />
        </>
      )}
    </section>
  );
}
