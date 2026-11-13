import { WorkspaceLink } from "../../shell/workspace";
import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { listBatches } from "../../api/threads/batchesApi";
import { appPaths } from "../../shared/routing/appPaths";
import ErrorNotice from "../../errors/ErrorNotice";
import { useLoad } from "../../shared/loading/useLoad";

/**
 * The project's batch runs, newest first, each with how far it has come. Nothing while there are none. A run of one
 * document is no batch (Johannes, 12 Nov: "stapel happens when more than one document is run and all autonomously at a
 * time"), such as the one unit a Run's own plan step runs through the batch runner: that Run shows it. Built
 * provisionally on the unit count, which the listing carries: a plan's units are not documents (one unit may group
 * small ones, a long one may split), so the exact rule needs the listing to count documents.
 */
export default function ProjectBatches({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listBatches(projectId, signal), [projectId]);
  const { state, reload } = useLoad(load);
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} onRetry={reload} compact={true} />;
  }
  const batches = state.status === "loaded" ? state.value.filter((batch) => batch.unitCount > 1) : [];
  if (batches.length === 0) {
    return null;
  }
  return (
    <section className="space-y-1">
      <h3 className="app-title text-sm font-semibold">{t("batches.list.title")}</h3>
      <ul className="space-y-1 text-sm">
        {batches.map((batch) => (
          <li key={batch.batchId}>
            <WorkspaceLink route={appPaths.batch(batch.batchId)} className="app-link underline">{batch.title}</WorkspaceLink>
            <span className="app-text-muted">
              {", "}
              {t(`batches.state.${batch.state}`)}
              {", "}
              {t("batches.list.progress", { done: batch.counts.done, failed: batch.counts.failed, count: batch.unitCount })}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
