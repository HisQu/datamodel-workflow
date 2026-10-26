import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { createDatasetVersion } from "../../../api/knowledgeData/knowledgeDataApi";
import type { Dataset } from "../../../api/knowledgeData/knowledgeDataDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import MemberProblems from "./MemberProblems";
import RefusedReleaseChecks from "./RefusedReleaseChecks";
import { loadAcceptedChoices } from "./acceptedResults";

/**
 * The next version of a dataset (K-5): exactly the accepted results picked here, with the
 * dataset's metadata as it is now. The server first checks them as one release against the
 * project's newest model version (D4) and refuses with its report if they fail. Once
 * created, a version never changes.
 */
export default function NewVersionForm({ dataset, onCreated }: { dataset: Dataset; onCreated: () => void }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => loadAcceptedChoices(dataset.projectId, signal), [dataset.projectId]);
  const accepted = useLoad(load);
  const [overrides, setOverrides] = useState<ReadonlyMap<string, boolean>>(new Map());
  const submission = useSubmission();

  if (accepted.state.status === "loading") {
    return <LoadingIndicator label={t("common.loading")} />;
  }
  if (accepted.state.status === "failed") {
    return <ErrorNotice error={accepted.state.error} onRetry={accepted.reload} compact={true} />;
  }
  const results = accepted.state.value;
  if (results.length === 0) {
    return <p className="app-text-muted text-sm">{t("data.dataset.noAccepted")}</p>;
  }
  const members = results.filter((result) => overrides.get(result.source) ?? result.defaultIncluded).map((result) => result.source);
  const toggle = (source: string, lineage: string, included: boolean) => {
    setOverrides((previous) => {
      const next = new Map(previous);
      if (included) {
        for (const result of results) {
          if (result.lineage === lineage) next.set(result.source, false);
        }
      }
      return next.set(source, included);
    });
  };

  return (
    <div className="space-y-2">
      <p className="app-text-muted text-sm">{t("data.dataset.oneRevision")}</p>
      <p className="app-text-muted text-sm">{t("data.releaseChecks.beforeCreate")}</p>
      <ul className="space-y-1 text-sm">
        {results.map((result) => (
          <li key={result.source}>
            <label className="flex items-start gap-2">
              <input type="checkbox" checked={overrides.get(result.source) ?? result.defaultIncluded} onChange={(event) => { toggle(result.source, result.lineage, event.target.checked); }} />
              <span>
                {t("data.index.statements", { count: result.statements })}
                <span className="app-text-muted block break-all font-mono text-xs">{result.source}</span>
                {result.replaces.length > 0 ? <span className="app-text-muted block text-xs">{t("data.dataset.replaces", { sources: result.replaces.join(", ") })}</span> : null}
                {!result.defaultIncluded ? <span className="app-text-muted block text-xs">{t("data.dataset.earlierRevision")}</span> : null}
              </span>
            </label>
          </li>
        ))}
      </ul>
      {submission.state.status === "failed" ? (
        <>
          <ErrorNotice error={submission.state.error} compact={true} />
          <MemberProblems error={submission.state.error} />
          <RefusedReleaseChecks error={submission.state.error} />
        </>
      ) : null}
      <AppButton
        size="sm"
        variant="primary"
        disabled={members.length === 0 || submission.state.status === "submitting"}
        onClick={() => {
          submission.submit(async () => {
            await createDatasetVersion(dataset.datasetId, members, dataset.latestVersion);
            onCreated();
          });
        }}
      >
        {t("data.dataset.createVersion", { number: dataset.latestVersion + 1, count: members.length })}
      </AppButton>
    </div>
  );
}
