import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { listReadingRounds } from "../../../api/knowledgeData/readingRoundsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../shell/workspace";
import ButtonLink from "../../../ui/buttons/ButtonLink";

/**
 * The project's reading rounds the person leads or judges in, newest first, as the batch runs are listed, and
 * "Open a reading round" for who may open one. Nothing for anyone else while there are none.
 */
export default function ReadingRoundsList({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listReadingRounds(projectId, signal), [projectId]);
  const { state, reload } = useLoad(load);
  if (state.status === "failed") return <ErrorNotice error={state.error} onRetry={reload} compact={true} />;
  if (state.status === "loading" || (state.value.rounds.length === 0 && !state.value.mayOpen)) return null;
  return (
    <section className="space-y-1">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="app-title text-sm font-semibold">{t("data.readingRounds.title")}</h3>
        {state.value.mayOpen ? (
          <ButtonLink to={appPaths.newReadingRound()} size="xs">
            {t("data.readingRounds.opening.action")}
          </ButtonLink>
        ) : null}
      </div>
      <ul className="space-y-1 text-sm">
        {state.value.rounds.map((round) => (
          <li key={round.roundId}>
            <WorkspaceLink route={appPaths.readingRound(round.roundId)} className="app-link underline">
              {round.title}
            </WorkspaceLink>
            <span className="app-text-muted">
              , {t(round.open ? "data.readingRounds.open" : "data.readingRounds.closed")}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
