import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { isAbortError } from "../../../../api/http/httpClient";
import { readStepPlans, type ThreadStepPlan } from "../../../../api/threads/threadsApi";
import { toUiError, type UiError } from "../../../../errors/uiError";

const NO_PLANS: ReadonlyMap<string, ThreadStepPlan> = new Map();

/** The step plans as last read, and why the latest read failed. */
export interface StepPlansRead {
  readonly plans: ReadonlyMap<string, ThreadStepPlan>;
  /** Why the latest read failed; `null` once one answers (A3-11). */
  readonly failed: UiError | null;
  /** Reads the plans again. */
  readonly retry: () => void;
}

/**
 * Each step of the Thread's Workflow as module B plans it with what has run (ADR-0032 D7;
 * Johannes, 27 Oct, point 8), read again when module C's `planRevision` moves, not for every
 * entry (M4 P3), in the reader's language (the server words them), and on `retry`. The last plans
 * stay in view until the next arrive, so a new entry does not blank the current step; a failed
 * read keeps them and says why (A3-11). Empty while none is read or for a free Thread.
 */
export function useStepPlans(threadId: string, planRevision: string | null, followsWorkflow: boolean): StepPlansRead {
  const [read, setRead] = useState<{
    readonly threadId: string;
    readonly plans: ReadonlyMap<string, ThreadStepPlan>;
  } | null>(null);
  const [failed, setFailed] = useState<{ readonly threadId: string; readonly error: UiError } | null>(null);
  const [attempt, setAttempt] = useState(0);
  const retry = useCallback(() => {
    setAttempt((count) => count + 1);
  }, []);
  const language = useTranslation().i18n.resolvedLanguage;
  useEffect(() => {
    if (!followsWorkflow) return undefined;
    const controller = new AbortController();
    readStepPlans(threadId, null, controller.signal).then(
      (plans) => {
        setRead({ threadId, plans: new Map(plans.map((plan) => [plan.stepKey, plan])) });
        setFailed(null);
      },
      (error: unknown) => {
        if (!isAbortError(error)) setFailed({ threadId, error: toUiError(error) });
      },
    );
    return () => {
      controller.abort();
    };
  }, [threadId, planRevision, followsWorkflow, attempt, language]);
  return {
    plans: followsWorkflow && read?.threadId === threadId ? read.plans : NO_PLANS,
    failed: followsWorkflow && failed?.threadId === threadId ? failed.error : null,
    retry,
  };
}
