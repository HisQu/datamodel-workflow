import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import type { ReleaseRequest } from "./releaseRequest";
import { processTerm } from "../../../api/content/processTerms";
import { useLoad } from "../../../shared/loading/useLoad";
import { useReportShown } from "../../../shared/loading/shownToConfirm";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { ContentVersionName } from "../../versions";
import { classText } from "../../workflows/inputCards/typeWords";
import { loadResultSummaries } from "../datasets/acceptedResults";
import ResultSummaryView from "./ResultSummaryView";

/**
 * A release request as the steps after it read it, and as its finished Run keeps it: the
 * content version, each chosen result as the chooser showed it, what a release holds, the
 * metadata and where, so far. The last look before a person releases under their name.
 */
export default function ReleaseRequestSummary({ projectId, request }: { projectId: string; request: ReleaseRequest }) {
  const { t } = useTranslation();
  const { metadata, publish_to_researchspace: publish, members } = request;
  // Keyed by the sources, not the array: a parent may read the request afresh on each render.
  const sources = members.join(" ");
  const load = useCallback(
    (signal: AbortSignal) => loadResultSummaries(sources === "" ? [] : sources.split(" "), signal),
    [sources],
  );
  const results = useLoad(load);
  // A step that asks to confirm this release waits until every result is shown.
  useReportShown(results.state);
  return (
    <dl className="app-surface-muted grid grid-cols-[max-content_1fr] gap-x-3 gap-y-1 rounded p-2 text-sm">
      <dt className="app-text-muted">{classText(processTerm("ContentVersion"), t)}</dt>
      <dd>
        <ContentVersionName projectId={projectId} reference={request.model_version} />
      </dd>
      <dt className="app-text-muted">{t("data.release.results")}</dt>
      <dd className="space-y-2">
        <p>{t("data.release.step.members", { count: members.length })}</p>
        {results.state.status === "loaded" ? (
          <ul className="space-y-2">
            {results.state.value.map((summary) => (
              <li key={summary.source}>
                <ResultSummaryView projectId={projectId} summary={summary} />
              </li>
            ))}
          </ul>
        ) : (
          <LoadStatus
            state={results.state}
            loadingLabel={t("common.loading")}
            onRetry={results.reload}
            compact={true}
          />
        )}
      </dd>
      <dt className="app-text-muted">{t("data.release.holdsLabel")}</dt>
      <dd>{t("data.release.holdsShort")}</dd>
      {metadata === null ? null : (
        <>
          <dt className="app-text-muted">{t("data.dataset.fields.title")}</dt>
          <dd>{metadata.title}</dd>
          <dt className="app-text-muted">{t("data.dataset.fields.licence")}</dt>
          <dd>{metadata.licence}</dd>
        </>
      )}
      {publish === null ? null : (
        <>
          <dt className="app-text-muted">{t("data.researchSpace.label")}</dt>
          <dd>{publish ? t("data.release.step.toResearchSpace") : t("data.release.step.staysInDmw")}</dd>
        </>
      )}
    </dl>
  );
}
