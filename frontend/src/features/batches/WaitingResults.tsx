import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  BATCH_ITEM_STATES,
  decideBatchAcceptances,
  readBatchAcceptances,
  type Batch,
  type BatchAcceptances,
  type BulkOutcome,
  type BulkRefusal,
  type WaitingAcceptance,
} from "../../api/threads/batchesApi";
import { newClientKey } from "../../api/threads/threadsApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { useLoad } from "../../shared/loading/useLoad";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import LoadingIndicator from "../../ui/feedback/LoadingIndicator";
import LoadStatus from "../../ui/feedback/LoadStatus";
import ConfirmChecklist from "../../ui/forms/ConfirmChecklist";
import Section from "../../ui/forms/Section";

type Choice = "accept" | "reject";

/** One decision together as it was sent: a retry after a lost answer sends exactly this again, under its key. */
interface Decision {
  readonly chosen: readonly WaitingAcceptance[];
  readonly choice: Choice;
  readonly comment: string | null;
  readonly key: string;
}

const CONFIRM_WORDS = { accept: "batches.acceptances.confirmAccept", reject: "batches.acceptances.confirmReject" } as const;

/**
 * The batch's results waiting at their acceptance steps (#100, #180), read again as its items move. Checks run only
 * when the curator asks; then the results that passed are offered, each listed to narrow and confirm, and one decision
 * goes to each one's own acceptance step in one request. What stays open is counted by why.
 */
export function WaitingResults({ batch, onChanged }: { batch: Batch; onChanged: () => void }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => readBatchAcceptances(batch.batchId, false, signal), [batch.batchId]);
  const { state, refresh } = useLoad(load);
  const progressKey = BATCH_ITEM_STATES.map((itemState) => batch.counts[itemState]).join(",");
  useEffect(() => {
    refresh();
  }, [progressKey, refresh]);
  if (state.status === "failed" || (state.status === "loading" && batch.counts.waiting_for_human > 0)) {
    return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={refresh} compact={true} />;
  }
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
  const [checked, setChecked] = useState<{ of: string; read: BatchAcceptances } | null>(null);
  const [opened, setOpened] = useState<Choice | null>(null);
  const [pending, setPending] = useState<Decision | null>(null);
  const [outcome, setOutcome] = useState<{ choice: Choice; outcome: BulkOutcome } | null>(null);
  const checking = useSubmission();
  const deciding = useSubmission();
  // The checked read holds while the same results wait, also across a read that finds them again.
  const current = checked?.of === waitingKey(waiting) ? checked.read : null;
  const shown = current ?? waiting;
  const decidable = shown.results.filter((result) => result.bulkRefusal === null);
  // A result the last decision left open is counted there, not again here.
  const reported = new Set(outcome?.outcome.leftOpen.map((left) => left.threadId));
  const leftOut = countBy(shown.results.flatMap((result) => (result.bulkRefusal === null || reported.has(result.threadId) ? [] : [result.bulkRefusal])));
  const checkable = waiting.results.filter((result) => result.bulkRefusal === null).length;
  const mayCheck = current === null || current.results.some((result) => result.bulkRefusal === "checks_cannot_run");
  if (shown.results.length === 0 && shown.waitingElsewhere === 0 && outcome === null && pending === null) return null;
  const send = (decision: Decision) => {
    setPending(decision);
    deciding.submit(async () => {
      const decided = await decideBatchAcceptances(batchId, decision.chosen, decision.choice, decision.comment, decision.key);
      setPending(null);
      setOutcome({ choice: decision.choice, outcome: decided });
      onChanged();
    });
  };
  const decide = (choice: Choice) => (ids: readonly string[], comment: string) => {
    const chosen = decidable.filter((result) => ids.includes(result.threadId));
    send({ chosen, choice, comment: comment === "" ? null : comment, key: `${newClientKey()}-${choice}` });
    return Promise.resolve();
  };
  const options = decidable.map((result) => {
    const unit = result.segmentPath === null ? result.documentKey : `${result.documentKey} #${result.segmentPath}`;
    return { id: result.threadId, label: result.statements === null ? unit : t("batches.acceptances.row", { unit, count: result.statements }) };
  });
  const optionsKey = options.map((option) => option.id).join("|");
  const minimum = { count: 2, note: t("batches.acceptances.decideAlone") };
  // Where one chosen review asks for a comment with every decision, the one decision carries one.
  const acceptComment = decidable.some((result) => result.commentRequired) ? t("threads.humanStep.commentRequired") : null;
  return (
    <Section
      title={t("batches.acceptances.title", { count: shown.results.length })}
      className="text-sm"
      actions={
        mayCheck && checkable > 1 && pending === null ? (
          <AppButton
            variant="secondary"
            size="sm"
            disabled={checking.state.status === "submitting"}
            onClick={() => {
              checking.submit(async () => {
                setChecked({ of: waitingKey(waiting), read: await readBatchAcceptances(batchId, true) });
              });
            }}
          >
            {t("batches.acceptances.check", { count: checkable })}
          </AppButton>
        ) : undefined
      }
    >
      {checking.state.status === "failed" ? <ErrorNotice error={checking.state.error} compact={true} /> : null}
      {pending !== null ? (
        <div role="status" className="flex flex-wrap items-start gap-2">
          {deciding.state.status === "failed" ? (
            <>
              <ErrorNotice
                error={deciding.state.error}
                compact={true}
                onRetry={() => {
                  send(pending);
                }}
              />
              <AppButton
                size="sm"
                variant="ghost"
                onClick={() => {
                  setPending(null);
                }}
              >
                {t("common.cancel")}
              </AppButton>
            </>
          ) : (
            <LoadingIndicator label={t(CONFIRM_WORDS[pending.choice], { count: pending.chosen.length })} />
          )}
        </div>
      ) : current !== null && decidable.length > 1 ? (
        <div className="flex flex-wrap items-start gap-2">
          {opened !== "reject" ? (
            <ConfirmChecklist
              key={`accept:${optionsKey}`}
              options={options}
              offer={(count) => t("batches.acceptances.offerAccept", { count })}
              confirm={(count) => t(CONFIRM_WORDS.accept, { count })}
              reasonLabel={acceptComment}
              minimum={minimum}
              onOpenChange={(open) => {
                setOpened(open ? "accept" : null);
              }}
              run={decide("accept")}
            />
          ) : null}
          {opened !== "accept" ? (
            <ConfirmChecklist
              key={`reject:${optionsKey}`}
              options={options}
              offer={(count) => t("batches.acceptances.offerReject", { count })}
              confirm={(count) => t(CONFIRM_WORDS.reject, { count })}
              reasonLabel={t("data.curation.comment")}
              variant="danger"
              minimum={minimum}
              onOpenChange={(open) => {
                setOpened(open ? "reject" : null);
              }}
              run={decide("reject")}
            />
          ) : null}
        </div>
      ) : null}
      <LeftOpen counts={leftOut} waitingElsewhere={shown.waitingElsewhere} />
      {outcome === null ? null : (
        <div role="status" className="space-y-1">
          <p>{t(outcome.choice === "accept" ? "batches.acceptances.accepted" : "batches.acceptances.rejected", { count: outcome.outcome.decided })}</p>
          <LeftOpen counts={countBy(outcome.outcome.leftOpen.map(leftOpenReason))} waitingElsewhere={0} />
        </div>
      )}
    </Section>
  );
}

/** The waiting results as a read lists them: the same key means the same results, each still left out or not. */
function waitingKey(waiting: BatchAcceptances): string {
  return waiting.results.map((result) => `${result.threadId}:${result.requestEntry}:${result.bulkRefusal ?? ""}`).join("|");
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
