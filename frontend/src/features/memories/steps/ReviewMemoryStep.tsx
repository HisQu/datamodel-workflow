import { useCallback, useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { readMemory } from "../../../api/threads/memoriesApi";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import { answerHumanStep, newClientKey } from "../../../api/threads/threadsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { FORM_COMPACT_CONTROL_CLASS, FORM_HELP_TEXT_CLASS } from "../../../ui/styles/formStyles";
import { responseDefinition, reviewedMemoryOf, reviewPartOf } from "../../threads/entries/humanStepResponse";
import { parseThreadEntryRef } from "../../../shared/references/threadReferences";
import PassageList from "../keep/PassageList";
import { refusedForPassages } from "../memoryActions";
import { announceDecision, onMemoriesChanged } from "../memoryEvents";
import MemoryWording from "./MemoryWording";
import { useKeptFocus } from "./useKeptFocus";
import TextArea from "../../../ui/forms/TextArea";

interface ReviewMemoryStepProps {
  readonly threadId: string;
  readonly projectId: string;
  readonly entry: ThreadEntry;
  readonly payload: HumanStepRequestedPayload;
}

/** The answers of a memory review step: its part `choice` (ADR-0031 D5). */
type MemoryDecision = "confirm" | "discard";

/**
 * A memory's review step (ADR-0031 D5, MEM-5): the proposed memory and the passages it
 * quotes, its wording editable by whoever may edit it, and Confirm or Discard for someone who may approve, through the
 * memories service. The server decides who may; the buttons follow what the memory says. Confirm needs every passage:
 * without one the step says so in its place, and all else stays. A refused Confirm reads the memory again, its
 * passages and its actions in one answer; until then the refusal says why.
 */
export default function ReviewMemoryStep({ threadId, projectId, entry, payload }: ReviewMemoryStepProps) {
  const { t } = useTranslation();
  const memoryId = reviewedMemoryOf(payload);
  // The common review part's comment rule (proposal 0.8, O1): with it, the decision carries a comment.
  const commentRequired = reviewPartOf(responseDefinition(payload.response))?.commentRequired === true;
  const [comment, setComment] = useState("");
  const load = useCallback(
    (signal: AbortSignal) => (memoryId === null ? Promise.resolve(null) : readMemory(projectId, memoryId, signal)),
    [projectId, memoryId],
  );
  const { state, reload, refresh, poll } = useLoad(load);
  const { state: answer, submit, reset } = useSubmission();
  // An edit of this memory elsewhere (its Thread's list, the other pane) shows here before a decision. A read that
  // fails leaves the memory, and what the person typed, in view.
  useEffect(() => onMemoriesChanged(poll), [poll]);
  const keptFocus = useKeptFocus<HTMLDivElement>();
  const reasonId = useId();
  if (memoryId === null) return <p className={FORM_HELP_TEXT_CLASS}>{t("memories.step.noMemory")}</p>;
  if (state.status !== "loaded")
    return (
      <div {...keptFocus}>
        <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />
      </div>
    );
  const memory = state.value;
  if (memory === null) return null;
  // Read again, the memory says itself why Confirm is gone (state adjusted while rendering).
  if (answer.status === "failed" && refusedForPassages(answer.error) && !memory.mayConfirm) reset();
  const busy = answer.status === "submitting" || answer.status === "succeeded";
  const blocked = busy || (commentRequired && comment.trim() === "");
  const decide = (choice: MemoryDecision) => {
    submit(() =>
      announceDecision(
        answerHumanStep(threadId, {
          answersEntry: entry.number,
          comment: comment.trim() === "" ? null : comment.trim(),
          choice,
          result: null,
          clientRequestId: newClientKey(),
        }),
      ),
    );
  };
  return (
    <div {...keptFocus} role="group" aria-label={memory.title} aria-describedby={reasonId} className="space-y-3">
      <MemoryWording projectId={projectId} memory={memory} onChanged={refresh} />
      <PassageList
        full={true}
        passages={memory.sources.map(({ entry: source, passage }) => ({
          quote: passage?.text ?? null,
          entry: parseThreadEntryRef(source)?.number ?? source,
        }))}
      />
      {memory.mayDiscard ? (
        <div className="space-y-2">
          {commentRequired ? (
            <TextArea
              className={FORM_COMPACT_CONTROL_CLASS}
              rows={2}
              value={comment}
              aria-label={t("threads.humanStep.commentRequired")}
              placeholder={t("threads.humanStep.commentRequired")}
              onChange={(event) => {
                setComment(event.target.value);
              }}
            />
          ) : null}
          {memory.mayConfirm ? null : (
            <p id={reasonId} className={FORM_HELP_TEXT_CLASS}>
              {t("errors.problem.invalid_value.reasons.passages_unavailable.message")}
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            {memory.mayConfirm ? (
              <AppButton
                variant="primary"
                size="sm"
                disabled={blocked}
                onClick={() => {
                  decide("confirm");
                }}
              >
                {t("memories.action.confirm")}
              </AppButton>
            ) : null}
            <AppButton
              variant="secondary"
              size="sm"
              disabled={blocked}
              onClick={() => {
                decide("discard");
              }}
            >
              {t("memories.action.discard")}
            </AppButton>
          </div>
        </div>
      ) : (
        <p className={FORM_HELP_TEXT_CLASS}>{t("memories.step.waitsForOwner")}</p>
      )}
      {answer.status === "failed" ? <ErrorNotice error={answer.error} compact={true} /> : null}
    </div>
  );
}
