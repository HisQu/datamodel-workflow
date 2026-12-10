import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { listReadingRounds } from "../../../api/knowledgeData/readingRoundsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../shell/workspace";

/** The project's reading rounds the person leads or judges in, newest first, as the batch runs are listed. Nothing while there are none. */
export default function ReadingRoundsList({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listReadingRounds(projectId, signal), [projectId]);
  const { state, reload } = useLoad(load);
  if (state.status === "failed") return <ErrorNotice error={state.error} onRetry={reload} compact={true} />;
  if (state.status === "loading" || state.value.length === 0) return null;
  return (
    <section className="space-y-1">
      <h3 className="app-title text-sm font-semibold">{t("data.readingRounds.title")}</h3>
      <ul className="space-y-1 text-sm">
        {state.value.map((round) => (
          <li key={round.roundId}>
            <WorkspaceLink route={appPaths.readingRound(round.roundId)} className="app-link underline">{round.title}</WorkspaceLink>
            <span className="app-text-muted">, {t(round.open ? "data.readingRounds.open" : "data.readingRounds.closed")}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
