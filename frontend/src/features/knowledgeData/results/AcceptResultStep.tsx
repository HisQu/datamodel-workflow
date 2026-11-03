import { useId, useCallback, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { getExtraction } from "../../../api/knowledgeData/knowledgeDataApi";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import { answerHumanStep, readEntries } from "../../../api/threads/threadsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import EmptyState from "../../../ui/feedback/EmptyState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { FORM_COMPACT_CONTROL_CLASS, FORM_HELP_TEXT_CLASS } from "../../../ui/styles/formStyles";
import { decidedResultOf, responseDefinition, reviewPartOf } from "../../threads/entries/humanStepResponse";
import { useMemberNames } from "../../threads/data/useMemberNames";
import LineageNotice from "../extractions/LineageNotice";
import MergeActions from "../extractions/MergeActions";
import ResultView from "./ResultView";

/** The answers of an acceptance step: its part `choice` (ADR-0026 slice 3a). */
type ResultDecision = "accept" | "reject";

interface AcceptResultStepProps {
  readonly threadId: string;
  readonly entry: ThreadEntry;
  readonly payload: HumanStepRequestedPayload;
}

/**
 * The answer form of "Accept the knowledge data" (ADR-0026 slice 3a, K-1): the result in its
 * one view, the decisions made on it, and, for a curator of its label list or of the
 * project's knowledge data, Accept (Merge, for a correction) or Reject with a reason. The
 * server decides who may; this is the only place a result is decided.
 */
export default function AcceptResultStep({ threadId, entry, payload }: AcceptResultStepProps) {
  const { t } = useTranslation();
  const decided = useMemo(() => decidedResultOf(payload), [payload]);
  // The common review part's comment rule (proposal 0.8, O1): with it, every decision carries a comment.
  const commentRequired = reviewPartOf(responseDefinition(payload.response))?.commentRequired === true;
  const load = useCallback(async (signal: AbortSignal) => {
    if (decided === null) return null;
    return getExtraction("key" in decided ? decided.key : await resultOfEntry(threadId, decided.entry, signal), signal);
  }, [decided, threadId]);
  const { state, reload } = useLoad(load);
  if (decided === null) return <p className={FORM_HELP_TEXT_CLASS}>{t("data.review.noResult")}</p>;
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  return state.value === null ? null : <AcceptResultForm threadId={threadId} entry={entry} extraction={state.value} commentRequired={commentRequired} />;
}

function AcceptResultForm({ threadId, entry, extraction, commentRequired }: { threadId: string; entry: ThreadEntry; extraction: Extraction; commentRequired: boolean }) {
  const { t, i18n } = useTranslation();
  const headingId = useId();
  const submission = useSubmission();
  const [comment, setComment] = useState("");
  const people = useMemberNames(extraction.projectId);
  const busy = submission.state.status === "submitting" || submission.state.status === "succeeded";
  const commentMissing = comment.trim() === "";
  const commentLabel = commentRequired ? t("threads.humanStep.commentRequired") : t("data.curation.comment");
  const last = extraction.decisions.at(-1);
  const recorded = last !== undefined && (last.kind === "accept" || last.kind === "reject") ? { kind: last.kind, comment: last.comment } : undefined;
  const decide = (choice: ResultDecision, reason: string = comment) => {
    submission.submit(async () => {
      // One key per request and decision, so a retry replays a decision the server already made.
      await answerHumanStep(threadId, { answersEntry: entry.number, comment: reason.trim() === "" ? null : reason.trim(), choice, result: null, clientRequestId: `result-${String(entry.number)}-${choice}` });
    });
  };

  return (
    <div className="space-y-3">
      <LineageNotice extraction={extraction} />
      <ResultView extraction={extraction} />
      <section className="app-card space-y-2 p-3" aria-labelledby={headingId}>
        <h3 id={headingId} className="app-title text-base font-semibold">{t("data.curation.title")}</h3>
        {extraction.decisions.length === 0 ? <EmptyState>{t("data.curation.none")}</EmptyState> : null}
        <ul className="space-y-1 text-sm">
          {extraction.decisions.map((decision) => (
            <li key={decision.decisionId}>
              <span className="font-semibold">{t(`data.curation.kinds.${decision.kind}`)}</span>{" "}
              {t("data.curation.by", { name: people.nameOf(decision.curator), time: formatTimeAgo(decision.at, i18n.resolvedLanguage) })}
              {decision.comment !== "" ? <span> — {decision.comment}</span> : null}
            </li>
          ))}
        </ul>
        {extraction.canDecide ? (
          <div className="space-y-2">
            <textarea
              className={FORM_COMPACT_CONTROL_CLASS}
              rows={2}
              value={comment}
              aria-label={commentLabel}
              placeholder={commentLabel}
              onChange={(event) => {
                setComment(event.target.value);
              }}
            />
            <div className="flex gap-2">
              {extraction.labelList === null ? (
                <MergeActions newerCount={extraction.lineage.pending.filter((pending) => pending.newer).length} disabled={busy || (commentRequired && commentMissing)} onMerge={() => { decide("accept"); }} />
              ) : (
                <AppButton size="sm" variant="primary" disabled={busy || (commentRequired && commentMissing)} onClick={() => { decide("accept"); }}>
                  {t("data.curation.accept")}
                </AppButton>
              )}
              <AppButton size="sm" variant="danger" disabled={busy || commentMissing} onClick={() => { decide("reject"); }}>
                {t("data.curation.reject")}
              </AppButton>
            </div>
          </div>
        ) : extraction.state === "proposed" ? (
          <p className="app-text-muted text-sm">{t(extraction.labelList === null ? "data.lineage.notCurator" : "data.curation.notCurator")}</p>
        ) : recorded !== undefined ? (
          // Decided, but the step still waits (a stop between the two writes): its answer is
          // recorded with the same key, and the server finds the decision instead of deciding again.
          <AppButton size="sm" variant="secondary" disabled={busy} onClick={() => { decide(recorded.kind, recorded.comment); }}>
            {t("data.review.record")}
          </AppButton>
        ) : null}
        {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} /> : null}
      </section>
    </div>
  );
}

/** The result recorded at a path entry: of the Thread that entry belongs to, a fork's parent's included. */
async function resultOfEntry(threadId: string, number: number, signal: AbortSignal): Promise<string> {
  const page = await readEntries(threadId, number - 1, 1, signal);
  return `${page.entries[0]?.thread_id ?? threadId}#${String(number)}`;
}
