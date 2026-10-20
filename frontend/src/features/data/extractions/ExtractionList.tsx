import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { listExtractions } from "../../../api/data/knowledgeDataApi";
import type { CurationState } from "../../../api/data/knowledgeDataDecoders";
import { appPaths } from "../../../app/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import CurationStateBadge from "./CurationStateBadge";

/** A project's extraction results, newest first, optionally of one curation state. */
export default function ExtractionList({ projectId, state }: { projectId: string; state: CurationState | null }) {
  const { t, i18n } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listExtractions(projectId, state, signal), [projectId, state]);
  const results = useLoad(load);
  if (results.state.status === "loading") {
    return <LoadingIndicator label={t("common.loading")} />;
  }
  if (results.state.status === "failed") {
    return <ErrorNotice error={results.state.error} onRetry={results.reload} />;
  }
  if (results.state.value.length === 0) {
    // Only proposals come from a run; the other states wait on a curator's decision.
    return (
      <p className="app-text-muted text-sm">
        {t("data.index.noExtractions")}{" "}
        {state === "proposed" || state === null ? (
          <Link to={appPaths.sources()} className="app-link underline">{t("data.index.findDocument")}</Link>
        ) : null}
      </p>
    );
  }
  return (
    <ul className="space-y-2">
      {results.state.value.map((result) => {
        const [threadId = "", entry = ""] = result.source.split("#");
        return (
          <li key={result.source}>
            <Link to={appPaths.extraction(threadId, Number(entry))} className="app-card block space-y-1 p-3 hover:shadow">
              <span className="flex items-center gap-2">
                <span className="app-title flex-1 text-sm font-semibold">
                  {t("data.index.statementsBy", { count: result.statements, generation: t(`data.generation.${result.generation}`) })}
                </span>
                <CurationStateBadge state={result.state} />
              </span>
              <span className="app-text-muted block break-all font-mono text-xs">{result.document}</span>
              <span className="app-text-muted block text-xs">{formatTimeAgo(result.recordedAt, i18n.resolvedLanguage)}</span>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
