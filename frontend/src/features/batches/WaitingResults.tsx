import { useCallback, useEffect, useRef, useState } from "react";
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
import { appPaths } from "../../shared/routing/appPaths";
import { WorkspaceLink } from "../../shell/workspace";

type Choice = "accept" | "reject";

/** Why a result stays open: module D's rule, its checks, or its step's own refusal. */
type LeftOpenReason = BulkRefusal | "step_refused";

/** A result left open, with its entry where the read names it, to open its own review. */
interface LeftResult {
  readonly threadId: string;
  readonly unit: string | null;
}

/** One decision together as it was sent: a retry after a lost answer sends exactly this again, under its key. */
interface Decision {
  readonly chosen: readonly WaitingAcceptance[];
  readonly choice: Choice;
  readonly comment: string | null;
  readonly key: string;
}

/**
 * One check of the waiting results and what hangs on it: the checklist open for it, and the read it was asked from, so
 * its count of Runs waiting elsewhere holds until a newer read comes (Sol S8, S9). A new check replaces it whole.
 */
interface Checked {
  readonly of: string;
  readonly read: BatchAcceptances;
  readonly from: BatchAcceptances;
  readonly sequence: number;
  readonly opened: Choice | null;
}

const CHOICES: readonly Choice[] = ["accept", "reject"];
const OFFER_WORDS = { accept: "batches.acceptances.offerAccept", reject: "batches.acceptances.offerReject" } as const;
const CONFIRM_WORDS = {
  accept: "batches.acceptances.confirmAccept",
  reject: "batches.acceptances.confirmReject",
} as const;

/**
 * The batch's results waiting at their acceptance steps (#100, #180), read again as its items move. Checks run only
 * when the curator asks; then the results that passed are offered, each listed to narrow and confirm, and one decision
 * goes to each one's own acceptance step in one request. What stays open is counted by why.
 */
export function WaitingResults({ batch, onChanged }: { batch: Batch; onChanged: () => void }) {
  const { t } = useTranslation();
  const load = useCallback(
    (signal: AbortSignal) => readBatchAcceptances(batch.batchId, false, signal),
    [batch.batchId],
  );
  const { state, refresh } = useLoad(load);
  const progressKey = BATCH_ITEM_STATES.map((itemState) => batch.counts[itemState]).join(",");
  useEffect(() => {
    refresh();
  }, [progressKey, refresh]);
  // The last read stays shown when a later one fails, so a decision sent meanwhile can still be sent again (Sol S1).
  const [lastRead, setLastRead] = useState<BatchAcceptances | null>(null);
  if (state.status === "loaded" && state.value !== lastRead) setLastRead(state.value);
  const status =
    state.status === "failed" ||
    (state.status === "loading" && lastRead === null && batch.counts.waiting_for_human > 0) ? (
      <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={refresh} compact={true} />
    ) : null;
  if (lastRead === null) return status;
  return (
    <>
      {status}
      <DecideTogether
        batchId={batch.batchId}
        waiting={lastRead}
        onChanged={() => {
          refresh();
          onChanged();
        }}
      />
    </>
  );
}

function DecideTogether({
  batchId,
  waiting,
  onChanged,
}: {
  batchId: string;
  waiting: BatchAcceptances;
  onChanged: () => void;
}) {
  const { t } = useTranslation();
  const [checked, setChecked] = useState<Checked | null>(null);
  // The offer each choice's checklist folds back to: a cancelled retry gives the focus back there (Sol S10).
  const offers = useRef<Record<Choice, HTMLDivElement | null>>({ accept: null, reject: null });
  const refocus = useRef<Choice | null>(null);
  const [pending, setPending] = useState<Decision | null>(null);
  // With the results it was sent for: one decided meanwhile is no longer read as waiting, and is still named (Sol P2).
  const [outcome, setOutcome] = useState<{
    choice: Choice;
    outcome: BulkOutcome;
    chosen: readonly WaitingAcceptance[];
  } | null>(null);
  const checking = useSubmission();
  const deciding = useSubmission();
  // The check holds while the same results wait, also across a read that finds them again; once they change it is gone,
  // also when a later read finds the old ones again.
  const current = checked?.of === waitingKey(waiting) ? checked : null;
  if (checked !== null && current === null) setChecked(null);
  const openChoice = current?.opened ?? null;
  const elsewhere = current?.from === waiting ? current.read.waitingElsewhere : waiting.waitingElsewhere;
  useEffect(() => {
    if (pending !== null || refocus.current === null) return;
    const offer = offers.current[refocus.current]?.querySelector("button");
    refocus.current = null;
    offer?.focus();
  }, [pending]);
  const shown = current?.read ?? waiting;
  const decidable = shown.results.filter((result) => result.bulkRefusal === null);
  // A result the last decision left open is counted there, not again here.
  const reported = new Set(outcome?.outcome.leftOpen.map((left) => left.threadId));
  const leftOut = groupBy(
    shown.results.flatMap((result) =>
      result.bulkRefusal === null || reported.has(result.threadId)
        ? []
        : [[result.bulkRefusal, leftResult(result)] as const],
    ),
  );
  const checkable = waiting.results.filter((result) => result.bulkRefusal === null).length;
  const mayCheck =
    current === null || current.read.results.some((result) => result.bulkRefusal === "checks_cannot_run");
  if (shown.results.length === 0 && elsewhere === 0 && outcome === null && pending === null) return null;
  const send = (decision: Decision) => {
    setPending(decision);
    deciding.submit(async () => {
      const decided = await decideBatchAcceptances(
        batchId,
        decision.chosen,
        decision.choice,
        decision.comment,
        decision.key,
      );
      setPending(null);
      setOutcome({ choice: decision.choice, outcome: decided, chosen: decision.chosen });
      onChanged();
    });
  };
  const decide = (choice: Choice) => (ids: readonly string[], comment: string) => {
    const chosen = decidable.filter((result) => ids.includes(result.threadId));
    send({ chosen, choice, comment: comment === "" ? null : comment, key: `${newClientKey()}-${choice}` });
    return Promise.resolve();
  };
  const options = decidable.map((result) => {
    const unit = unitOf(result);
    return {
      id: result.threadId,
      label: result.statements === null ? unit : t("batches.acceptances.row", { unit, count: result.statements }),
    };
  });
  const minimum = { count: 2, note: t("batches.acceptances.decideAlone") };
  // Where one chosen review asks for a comment with every decision, the one decision carries one.
  const acceptComment = decidable.some((result) => result.commentRequired)
    ? t("threads.humanStep.commentRequired")
    : null;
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
                const read = await readBatchAcceptances(batchId, true);
                setChecked((previous) => ({
                  of: waitingKey(waiting),
                  read,
                  from: waiting,
                  sequence: (previous?.sequence ?? 0) + 1,
                  opened: null,
                }));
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
                  refocus.current = pending.choice;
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
          {CHOICES.filter((choice) => openChoice === null || openChoice === choice).map((choice) => (
            <div
              key={choice}
              ref={(element) => {
                offers.current[choice] = element;
              }}
              className="contents"
            >
              <ConfirmChecklist
                key={`${choice}:${String(current.sequence)}`}
                options={options}
                offer={(count) => t(OFFER_WORDS[choice], { count })}
                confirm={(count) => t(CONFIRM_WORDS[choice], { count })}
                reasonLabel={choice === "accept" ? acceptComment : t("data.curation.comment")}
                variant={choice === "reject" ? "danger" : "secondary"}
                minimum={minimum}
                onOpenChange={(open) => {
                  setChecked((previous) => (previous === null ? null : { ...previous, opened: open ? choice : null }));
                }}
                run={decide(choice)}
              />
            </div>
          ))}
        </div>
      ) : null}
      <LeftOpen groups={leftOut} waitingElsewhere={elsewhere} />
      {outcome === null ? null : (
        <div role="status" className="space-y-1">
          <p>
            {t(outcome.choice === "accept" ? "batches.acceptances.accepted" : "batches.acceptances.rejected", {
              count: outcome.outcome.decided,
            })}
          </p>
          <LeftOpen
            groups={groupBy(
              outcome.outcome.leftOpen.map(
                (left) => [leftOpenReason(left), sentResult(outcome.chosen, left.threadId)] as const,
              ),
            )}
            waitingElsewhere={0}
          />
        </div>
      )}
    </Section>
  );
}

/** The waiting results as a read lists them: the same key means the same results, each still left out or not. */
function waitingKey(waiting: BatchAcceptances): string {
  return waiting.results
    .map((result) => `${result.threadId}:${result.requestEntry}:${result.bulkRefusal ?? ""}`)
    .join("|");
}

/** The entry a result is about, and its segment. */
function unitOf(result: WaitingAcceptance): string {
  return result.segmentPath === null ? result.documentKey : `${result.documentKey} #${result.segmentPath}`;
}

function leftResult(result: WaitingAcceptance): LeftResult {
  return { threadId: result.threadId, unit: unitOf(result) };
}

/** A result a decision was sent for, by its Run: one Run waits with one result. */
function sentResult(chosen: readonly WaitingAcceptance[], threadId: string): LeftResult {
  const sent = chosen.find((result) => result.threadId === threadId);
  return sent === undefined ? { threadId, unit: null } : leftResult(sent);
}

/** Why a result the decision reached stays open. */
function leftOpenReason(left: BulkOutcome["leftOpen"][number]): LeftOpenReason {
  if (left.refusal !== null) return left.refusal;
  return left.code === "acceptance_blocked_by_checks" ? "fails_its_checks" : "step_refused";
}

function groupBy<Key extends string>(
  entries: readonly (readonly [Key, LeftResult])[],
): ReadonlyMap<Key, readonly LeftResult[]> {
  const groups = new Map<Key, LeftResult[]>();
  for (const [key, result] of entries) groups.set(key, [...(groups.get(key) ?? []), result]);
  return groups;
}

/**
 * What stays open, by why (#180: the uncertain ones listed apart), each result with the way to its own review, where it
 * is decided alone (#100).
 */
function LeftOpen({
  groups,
  waitingElsewhere,
}: {
  groups: ReadonlyMap<LeftOpenReason, readonly LeftResult[]>;
  waitingElsewhere: number;
}) {
  const { t } = useTranslation();
  if (groups.size === 0 && waitingElsewhere === 0) return null;
  return (
    <ul className="app-text-muted space-y-0.5 text-xs">
      {[...groups].map(([reason, results]) => (
        <li key={reason}>
          {t("batches.acceptances.leftOut", { count: results.length, reason: t(`refusals.${reason}`) })}
          {results
            .filter((result) => result.unit !== null)
            .map((result) => (
              <span key={result.threadId}>
                {" "}
                <WorkspaceLink route={appPaths.thread(result.threadId)} className="app-link underline">
                  {result.unit}
                </WorkspaceLink>
              </span>
            ))}
        </li>
      ))}
      {waitingElsewhere > 0 ? <li>{t("batches.acceptances.waitingElsewhere", { count: waitingElsewhere })}</li> : null}
    </ul>
  );
}
