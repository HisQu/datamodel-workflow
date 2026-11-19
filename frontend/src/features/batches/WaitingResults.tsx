import { useCallback, useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  BATCH_ITEM_STATES,
  decideBatchAcceptances,
  readBatchAcceptances,
  type Batch,
  type BatchAcceptances,
  type BulkOutcome,
  type BulkRefusal,
} from "../../api/threads/batchesApi";
import { newClientKey } from "../../api/threads/threadsApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { useLoad } from "../../shared/loading/useLoad";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import ConfirmChecklist from "../../ui/forms/ConfirmChecklist";

type Choice = "accept" | "reject";

/**
 * The batch's results waiting at their acceptance steps (#100, #180), read again as its items move. Checks run only
 * when the curator asks; then the results that passed are offered, each listed to narrow and confirm, and one decision
 * goes to each one's own acceptance step in one request. What stays open is counted by why.
 */
export function WaitingResults({ batch, onChanged }: { batch: Batch; onChanged: () => void }) {
  const load = useCallback((signal: AbortSignal) => readBatchAcceptances(batch.batchId, false, signal), [batch.batchId]);
  const { state, refresh } = useLoad(load);
  const progressKey = BATCH_ITEM_STATES.map((itemState) => batch.counts[itemState]).join(",");
  useEffect(() => {
    refresh();
  }, [progressKey, refresh]);
  if (state.status === "failed") return <ErrorNotice error={state.error} onRetry={refresh} />;
  if (state.status !== "loaded") return null;
  return (
    <DecideTogether
      batchId={batch.batchId}
      waiting={state.value}
      onChanged={() => {
        refresh();
        onChanged();
      }}
    />
  );
}

function DecideTogether({ batchId, waiting, onChanged }: { batchId: string; waiting: BatchAcceptances; onChanged: () => void }) {
  const { t } = useTranslation();
  const headingId = useId();
  const [checked, setChecked] = useState<{ of: BatchAcceptances; read: BatchAcceptances } | null>(null);
  const [outcome, setOutcome] = useState<{ choice: Choice; outcome: BulkOutcome } | null>(null);
  // One key per decision, kept until it is answered, so a retry after a lost answer is the same decision.
  const [requestKey, setRequestKey] = useState(newClientKey);
  const checking = useSubmission();
  const current = checked?.of === waiting ? checked.read : null;
  const shown = current ?? waiting;
  const decidable = shown.results.filter((result) => result.bulkRefusal === null);
  const leftOut = countBy(shown.results.flatMap((result) => (result.bulkRefusal === null ? [] : [result.bulkRefusal])));
  if (shown.results.length === 0 && shown.waitingElsewhere === 0 && outcome === null) return null;
  const options = decidable.map((result) => {
    const unit = result.segmentPath === null ? result.documentKey : `${result.documentKey} #${result.segmentPath}`;
    return { id: result.threadId, label: result.statements === null ? unit : t("batches.acceptances.row", { unit, count: result.statements }) };
  });
  const decide = (choice: Choice) => async (ids: readonly string[], comment: string) => {
    const chosen = decidable.filter((result) => ids.includes(result.threadId));
    const decided = await decideBatchAcceptances(batchId, chosen, choice, comment === "" ? null : comment, `${requestKey}-${choice}`);
    setRequestKey(newClientKey());
    setOutcome({ choice, outcome: decided });
    onChanged();
  };
  // Where one chosen review asks for a comment with every decision, the one decision carries one.
  const acceptComment = decidable.some((result) => result.commentRequired) ? t("threads.humanStep.commentRequired") : null;
  const optionsKey = options.map((option) => option.id).join("|");
  return (
    <section className="app-card space-y-2 p-3 text-sm" aria-labelledby={headingId}>
      <h3 id={headingId} className="app-title font-semibold">
        {t("batches.acceptances.title", { count: shown.results.length })}
      </h3>
      {current === null && decidable.length > 1 ? (
        <AppButton
          variant="secondary"
          size="sm"
          disabled={checking.state.status === "submitting"}
          onClick={() => {
            checking.submit(async () => {
              setChecked({ of: waiting, read: await readBatchAcceptances(batchId, true) });
            });
          }}
        >
          {t("batches.acceptances.check", { count: decidable.length })}
        </AppButton>
      ) : null}
      {checking.state.status === "failed" ? <ErrorNotice error={checking.state.error} compact={true} /> : null}
      {current !== null && decidable.length > 1 ? (
        <div className="flex flex-wrap items-start gap-2">
          <ConfirmChecklist
            key={`accept:${optionsKey}`}
            options={options}
            offer={(count) => t("batches.acceptances.offerAccept", { count })}
            confirm={(count) => t("batches.acceptances.confirmAccept", { count })}
            reasonLabel={acceptComment}
            run={decide("accept")}
          />
          <ConfirmChecklist
            key={`reject:${optionsKey}`}
            options={options}
            offer={(count) => t("batches.acceptances.offerReject", { count })}
            confirm={(count) => t("batches.acceptances.confirmReject", { count })}
            reasonLabel={t("data.curation.comment")}
            variant="danger"
            run={decide("reject")}
          />
        </div>
      ) : null}
      <LeftOpen counts={leftOut} waitingElsewhere={shown.waitingElsewhere} />
      {outcome === null ? null : (
        <div role="status" className="space-y-1">
          <p>{t(outcome.choice === "accept" ? "batches.acceptances.accepted" : "batches.acceptances.rejected", { count: outcome.outcome.decided })}</p>
          <LeftOpen counts={countBy(outcome.outcome.leftOpen.map(leftOpenReason))} waitingElsewhere={0} />
        </div>
      )}
    </section>
  );
}

/** Why a result the decision reached stays open: module D's rule, its checks, or its step's own refusal. */
function leftOpenReason(left: BulkOutcome["leftOpen"][number]): BulkRefusal | "step_refused" {
  if (left.refusal !== null) return left.refusal;
  return left.code === "acceptance_blocked_by_checks" ? "fails_its_checks" : "step_refused";
}

function countBy<Key extends string>(keys: readonly Key[]): ReadonlyMap<Key, number> {
  const counts = new Map<Key, number>();
  for (const key of keys) counts.set(key, (counts.get(key) ?? 0) + 1);
  return counts;
}

function LeftOpen({ counts, waitingElsewhere }: { counts: ReadonlyMap<BulkRefusal | "step_refused", number>; waitingElsewhere: number }) {
  const { t } = useTranslation();
  if (counts.size === 0 && waitingElsewhere === 0) return null;
  return (
    <ul className="app-text-muted space-y-0.5 text-xs">
      {[...counts].map(([reason, count]) => (
        <li key={reason}>{t("batches.acceptances.leftOut", { count, reason: t(`refusals.${reason}`) })}</li>
      ))}
      {waitingElsewhere > 0 ? <li>{t("batches.acceptances.waitingElsewhere", { count: waitingElsewhere })}</li> : null}
    </ul>
  );
}
