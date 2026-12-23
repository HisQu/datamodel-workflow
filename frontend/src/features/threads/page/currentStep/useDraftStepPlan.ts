import { useEffect, useState } from "react";
import { withinDeadline } from "../../../../api/http/deadline";
import { readStepPlans, type ThreadStepPlan } from "../../../../api/threads/threadsApi";
import type { UiError } from "../../../../errors/uiError";
import { loadAfterTypingPause } from "../../../../shared/loading/afterTypingPause";

/** How long the plan for a draft may take: then the read stops and fails, and offers a retry (review R2-01). */
export const DRAFT_PLAN_DEADLINE_MS = 15_000;

/** Module B's answer for the values changed for a step's next run. */
export interface DraftStepPlan {
  /** The step's plan with those values; `null` while nothing is changed, the answer has not come, or the read failed. */
  readonly plan: ThreadStepPlan | null;
  /** Why the read for the current values failed; nothing runs with them until a read answers. */
  readonly failed: UiError | null;
  /** Reads the plan for the same values again. */
  readonly retry: () => void;
}

type Answer = { readonly request: string; readonly plan: ThreadStepPlan | null; readonly failed: UiError | null };

/**
 * The current step's plan with the values changed for its next run (ADR-0032 D7): module B
 * says whether they fill what it needs, so Run follows its answer, not a rule of the web app.
 * Read again once typing settles, when the log moves, and when the person asks after a read
 * failed or took too long (R2-01). `values` is read again when it changes by identity.
 */
export function useDraftStepPlan(
  threadId: string,
  stepKey: string | null,
  values: Readonly<Record<string, unknown>>,
  lastEntryNumber: number,
): DraftStepPlan {
  const [attempt, setAttempt] = useState(0);
  const request =
    stepKey === null || Object.keys(values).length === 0
      ? null
      : JSON.stringify([threadId, stepKey, values, lastEntryNumber, attempt]);
  const [answer, setAnswer] = useState<Answer | null>(null);
  useEffect(() => {
    if (request === null || stepKey === null) return undefined;
    return loadAfterTypingPause(
      (signal) =>
        withinDeadline(DRAFT_PLAN_DEADLINE_MS, signal, (bounded) =>
          readStepPlans(threadId, { stepKey, values }, bounded),
        ),
      (next) => {
        setAnswer(
          next.status === "loaded"
            ? { request, plan: next.value.find((plan) => plan.stepKey === stepKey) ?? null, failed: null }
            : { request, plan: null, failed: next.error },
        );
      },
    );
  }, [request, threadId, stepKey, values]);
  const current = request !== null && answer?.request === request ? answer : null;
  return {
    plan: current?.plan ?? null,
    failed: current?.failed ?? null,
    retry: () => {
      setAttempt((count) => count + 1);
    },
  };
}
