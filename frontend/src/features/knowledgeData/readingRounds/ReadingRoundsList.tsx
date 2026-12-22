import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { listReadingRounds, type ReadingRound } from "../../../api/knowledgeData/readingRoundsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../shell/workspace";
import ButtonLink from "../../../ui/buttons/ButtonLink";
import ExpandableSection from "../../../ui/layout/ExpandableSection";

/**
 * The project's reading rounds the person leads, judges in or manages, newest first, as the batch runs are listed, and
 * "Open a reading round" for who may open one. The open rounds are listed; the closed ones are folded away below them,
 * to open when someone checks them (the owner, 22 Dec: "hidden in a dropdown archigved rounds or sth"). Nothing for
 * anyone else while there are none.
 */
export default function ReadingRoundsList({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listReadingRounds(projectId, signal), [projectId]);
  const { state, reload } = useLoad(load);
  const [closedShown, setClosedShown] = useState(false);
  if (state.status === "failed") return <ErrorNotice error={state.error} onRetry={reload} compact={true} />;
  if (state.status === "loading" || (state.value.rounds.length === 0 && !state.value.mayOpen)) return null;
  const closed = state.value.rounds.filter((round) => !round.open);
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
      <RoundLinks rounds={state.value.rounds.filter((round) => round.open)} />
      {closed.length === 0 ? null : (
        <ExpandableSection
          title={t("data.readingRounds.closedRounds", { count: closed.length })}
          expanded={closedShown}
          onToggle={() => {
            setClosedShown(!closedShown);
          }}
        >
          <RoundLinks rounds={closed} />
        </ExpandableSection>
      )}
    </section>
  );
}

function RoundLinks({ rounds }: { rounds: readonly ReadingRound[] }) {
  return (
    <ul className="space-y-1 text-sm">
      {rounds.map((round) => (
        <li key={round.roundId}>
          <WorkspaceLink route={appPaths.readingRound(round.roundId)} className="app-link underline">
            {round.title}
          </WorkspaceLink>
        </li>
      ))}
    </ul>
  );
}
