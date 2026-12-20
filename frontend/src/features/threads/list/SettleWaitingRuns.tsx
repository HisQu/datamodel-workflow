import { useState } from "react";
import { useTranslation } from "react-i18next";
import ErrorNotice from "../../../errors/ErrorNotice";
import AppButton from "../../../ui/buttons/AppButton";
import ConfirmAction from "../../../ui/overlays/ConfirmAction";
import type { SettleFailure } from "../data/useThreadPlacements";
import { confirmedNow, type PlacedThread } from "./threadSections";

interface SettleWaitingRunsProps {
  /** The Active Runs waiting for input that may be settled (`waitingForInput`). */
  readonly runs: readonly PlacedThread[];
  /** Settling ends them, as the person's preference says: its wording; module C's Settle decides (`settleRuns`). */
  readonly ends: boolean;
  readonly settleAll: (threadIds: readonly string[]) => Promise<readonly SettleFailure[]>;
}

/** The fewest waiting Runs worth one action for all of them; one is settled from its own row. */
const SEVERAL = 2;

/**
 * Settle all of the Runs waiting for input at once, after one confirmation (Johannes, 1 Dec 13:07, with seven waiting
 * Runs in his sidebar; 13:15: "not being able to settle them clutters the left sidebar"). It decides nothing: each
 * leaves the person's list and waits on, or ends if the person chose so (15 Dec). One that can't be settled, or settled but not ended, is named in a line of its own; the rest still are. One
 * that stopped waiting while the dialog was open, answered meanwhile, is left in the list and named too (Sol, 1 Dec).
 */
export default function SettleWaitingRuns({ runs, ends, settleAll }: SettleWaitingRunsProps) {
  const { t } = useTranslation();
  const [confirming, setConfirming] = useState<readonly PlacedThread[] | null>(null);
  const [failures, setFailures] = useState<readonly { readonly title: string; readonly failure: SettleFailure }[]>([]);
  const [noLongerWaiting, setNoLongerWaiting] = useState<readonly PlacedThread[]>([]);
  const now = confirmedNow(confirming ?? [], runs);
  return (
    <>
      {runs.length < SEVERAL ? null : (
        <AppButton
          variant="secondary"
          size="xs"
          className="mx-2 mb-1"
          onClick={() => {
            setConfirming(runs);
          }}
        >
          {t("threads.list.placement.settleAllWaiting", { count: runs.length })}
        </AppButton>
      )}
      {failures.map(({ title, failure }) => (
        <ErrorNotice
          key={failure.threadId}
          error={failure.error}
          compact={true}
          title={t(
            failure.outcome === "end_refused"
              ? "threads.list.placement.settleNotEnded"
              : "threads.list.placement.settleFailed",
            { title },
          )}
        />
      ))}
      {noLongerWaiting.map(({ summary }) => (
        <p key={summary.threadId} className="app-text-muted px-2 text-xs">
          {t("threads.list.placement.settleNoLongerWaiting", { title: summary.title })}
        </p>
      ))}
      {confirming === null ? null : (
        <ConfirmAction
          title={t("threads.list.placement.settleAllWaitingTitle", { count: now.stillWaiting.length })}
          confirmLabel={t("threads.list.placement.settleAllWaitingConfirm")}
          onClose={() => {
            setConfirming(null);
          }}
          onConfirm={async () => {
            const titles = new Map(now.stillWaiting.map(({ summary }) => [summary.threadId, summary.title] as const));
            setNoLongerWaiting(now.noLongerWaiting);
            const failed = await settleAll([...titles.keys()]);
            setFailures(failed.map((failure) => ({ title: titles.get(failure.threadId) ?? "", failure })));
          }}
        >
          <p>
            {t(ends ? "threads.list.placement.settleAllEndingText" : "threads.list.placement.settleAllWaitingText")}
          </p>
        </ConfirmAction>
      )}
    </>
  );
}
