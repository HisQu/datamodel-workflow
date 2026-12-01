import { useState } from "react";
import { useTranslation } from "react-i18next";
import ErrorNotice from "../../../errors/ErrorNotice";
import AppButton from "../../../ui/buttons/AppButton";
import ConfirmAction from "../../../ui/overlays/ConfirmAction";
import type { SettleFailure } from "../data/useThreadPlacements";
import type { PlacedThread } from "./threadSections";

interface SettleWaitingRunsProps {
  /** The Active Runs waiting for input that may be settled (`waitingForInput`). */
  readonly runs: readonly PlacedThread[];
  readonly settleAll: (threadIds: readonly string[]) => Promise<readonly SettleFailure[]>;
}

/** The fewest waiting Runs worth one action for all of them; one is settled from its own row. */
const SEVERAL = 2;

/**
 * Settle all of the Runs waiting for input at once, after one confirmation (Johannes, 1 Dec 13:07, with seven waiting
 * Runs in his sidebar; 13:15: "not being able to settle them clutters the left sidebar"). It decides nothing: each
 * leaves the person's list and waits on. One that can't be settled is named in a line of its own; the rest still are.
 */
export default function SettleWaitingRuns({ runs, settleAll }: SettleWaitingRunsProps) {
  const { t } = useTranslation();
  const [confirming, setConfirming] = useState<readonly PlacedThread[] | null>(null);
  const [failures, setFailures] = useState<readonly { readonly title: string; readonly failure: SettleFailure }[]>([]);
  return (
    <>
      {runs.length < SEVERAL ? null : (
        <AppButton variant="ghost" size="xs" onClick={() => { setConfirming(runs); }}>
          {t("threads.list.placement.settleAllWaiting", { count: runs.length })}
        </AppButton>
      )}
      {failures.map(({ title, failure }) => (
        <ErrorNotice key={failure.threadId} error={failure.error} compact={true} title={t("threads.list.placement.settleFailed", { title })} />
      ))}
      {confirming === null ? null : (
        <ConfirmAction
          title={t("threads.list.placement.settleAllWaitingTitle", { count: confirming.length })}
          confirmLabel={t("threads.list.placement.settleAllWaitingConfirm")}
          onClose={() => { setConfirming(null); }}
          onConfirm={async () => {
            const titles = new Map(confirming.map(({ summary }) => [summary.threadId, summary.title] as const));
            const failed = await settleAll([...titles.keys()]);
            setFailures(failed.map((failure) => ({ title: titles.get(failure.threadId) ?? "", failure })));
          }}
        >
          <p>{t("threads.list.placement.settleAllWaitingText")}</p>
        </ConfirmAction>
      )}
    </>
  );
}
