import { useEffect, useState } from "react";
import type { StepPlan } from "../../../../api/content/stepPlans";
import { readStepPlans } from "../../../../api/threads/threadsApi";

/** How long typing pauses before the step is planned again with the draft. */
const SETTLE_MILLISECONDS = 300;

/**
 * The current step's plan with the values changed for its next run (ADR-0032 D7): module B
 * says whether they fill what it needs, so Run follows its answer, not a rule of the web app.
 * `null` while nothing is changed or the answer has not come; read again once typing settles
 * and when the log moves. `values` is read again when it changes by identity.
 */
export function useDraftStepPlan(threadId: string, stepKey: string | null, values: Readonly<Record<string, unknown>>, lastEntryNumber: number): StepPlan | null {
  const request = stepKey === null || Object.keys(values).length === 0 ? null : JSON.stringify([threadId, stepKey, values, lastEntryNumber]);
  const [answer, setAnswer] = useState<{ readonly request: string; readonly plan: StepPlan | null } | null>(null);
  useEffect(() => {
    if (request === null || stepKey === null) return undefined;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      readStepPlans(threadId, { stepKey, values }, controller.signal).then(
        (plans) => { setAnswer({ request, plan: plans.find((plan) => plan.stepKey === stepKey) ?? null }); },
        () => undefined,
      );
    }, SETTLE_MILLISECONDS);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [request, threadId, stepKey, values]);
  return request !== null && answer?.request === request ? answer.plan : null;
}
