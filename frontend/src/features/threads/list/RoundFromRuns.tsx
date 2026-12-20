import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { listReadingRounds } from "../../../api/knowledgeData/readingRoundsApi";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import AppButton from "../../../ui/buttons/AppButton";
import ButtonLink from "../../../ui/buttons/ButtonLink";

interface RoundFromRunsProps {
  readonly projectId: string;
  /** The Runs ticked so far; `null` while the list is not being ticked. */
  readonly ticked: ReadonlySet<string> | null;
  readonly onTicking: (ticked: ReadonlySet<string> | null) => void;
}

/**
 * The Runs door to a reading round (the owner, 15 Dec: "in the runs overview? … select stuff via boxes … attached to their
 * runs"), beside "Settle all waiting" and in its style, for who may open a round: it puts a tick on each Run in the list;
 * "Continue" opens the round's form with the ticked Runs' results, Cancel leaves the list as it was.
 */
export default function RoundFromRuns({ projectId, ticked, onTicking }: RoundFromRunsProps) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listReadingRounds(projectId, signal), [projectId]);
  const { state } = useLoad(load);
  if (state.status !== "loaded" || !state.value.mayOpen) return null;
  if (ticked === null) {
    return (
      <AppButton
        variant="secondary"
        size="xs"
        className="mx-2 mb-1"
        onClick={() => {
          onTicking(new Set());
        }}
      >
        {t("threads.list.readingRound.fromRuns")}
      </AppButton>
    );
  }
  return (
    <div className="mx-2 mb-1 space-y-1">
      <p className="app-text-muted text-xs">{t("threads.list.readingRound.fromRunsHint")}</p>
      <div className="flex flex-wrap gap-2">
        {ticked.size === 0 ? null : (
          <ButtonLink to={appPaths.newReadingRound([...ticked])} size="xs">
            {t("threads.list.readingRound.continue", { count: ticked.size })}
          </ButtonLink>
        )}
        <AppButton
          variant="secondary"
          size="xs"
          onClick={() => {
            onTicking(null);
          }}
        >
          {t("common.cancel")}
        </AppButton>
      </div>
    </div>
  );
}
