import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { readModelVersionChecks } from "../../../api/content/ontologyApi";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import CheckResultList from "../../reviews/checks/CheckResultList";
import { resolveModelVersion, versionName } from "../modelVersions";
import { useDataModel } from "../page/dataModelContext";

/**
 * The Checks tab (FR-MODEL-4, "per model version"): the shapes, competency questions and
 * consistency checks of the version chosen in the header, each pass, fail or could not run,
 * with its findings. They run on the whole model as a review runs them on a change set's
 * base, and show in the review's own list.
 */
export default function ChecksTab() {
  const { t } = useTranslation();
  const { projectId, versions, reloadVersions, chosenVersion } = useDataModel();
  if (versions.status !== "loaded") {
    return <LoadStatus state={versions} loadingLabel={t("ontologyViewer.loadingVersions")} loadingClassName="py-10" onRetry={reloadVersions} />;
  }
  const resolved = resolveModelVersion(versions.value, chosenVersion);
  if (resolved === null) {
    return (
      <StatusMessage tone="info" title={t("ontologyViewer.noVersionTitle")}>
        {t("ontologyViewer.noVersionBody")}
      </StatusMessage>
    );
  }
  const name = resolved.listed === undefined ? resolved.commit : versionName(resolved.listed.message);
  return <VersionChecks key={resolved.commit} projectId={projectId} commit={resolved.commit} name={name} />;
}

function VersionChecks({ projectId, commit, name }: { projectId: string; commit: string; name: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => readModelVersionChecks(projectId, commit, signal), [projectId, commit]);
  const { state, reload } = useLoad(load);
  return (
    <section className="max-w-4xl space-y-2" aria-labelledby="model-version-checks">
      <h3 id="model-version-checks" className="app-title text-base font-semibold">{t("ontologyViewer.checks.title", { version: name })}</h3>
      <p className="app-text-muted text-sm">{t("ontologyViewer.checks.intro")}</p>
      {state.status !== "loaded" ? (
        <LoadStatus state={state} loadingLabel={t("ontologyViewer.checks.running")} onRetry={reload} />
      ) : (
        <div className="app-card space-y-2 p-3">
          <p className="flex flex-wrap items-baseline gap-2 text-sm">
            <span className="font-semibold">{t("ontologyViewer.checks.overall", { status: t(`reviews.checks.status.${state.value.status}`) })}</span>
            <span className="app-text-muted text-xs">{t("ontologyViewer.checks.engine", { engine: state.value.engine })}</span>
          </p>
          <CheckResultList results={state.value.results} />
        </div>
      )}
    </section>
  );
}
