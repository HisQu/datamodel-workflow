import { useState } from "react";
import { newClientKey, requestTurn, workflowAction } from "../../../api/threads/threadsApi";
import { useSubmission, type SubmissionState } from "../../../shared/state/useSubmission";

export interface StepRunner {
  readonly state: SubmissionState;
  /** Run or rerun a step now (FR-WF-4). */
  readonly run: (stepKey: string) => void;
  /** Skip a step, or leave or resume the Workflow. */
  readonly act: (event: "skipped" | "left" | "resumed", stepKey: string | null) => void;
}

/** Running a Workflow's steps from the Thread page, with one idempotency key per step and attempt. */
export function useStepRunner(threadId: string, lastEntryNumber: number): StepRunner {
  const { state, submit } = useSubmission();
  const [requestKeys] = useState(() => new Map<string, string>());
  // A new key once that run was requested; a retry after a failure keeps it.
  const keyFor = (stepKey: string) => requestKeys.get(stepKey) ?? requestKeys.set(stepKey, newClientKey()).get(stepKey) ?? newClientKey();

  return {
    state,
    run: (stepKey) => {
      submit(async () => {
        await requestTurn(threadId, { kind: "step", stepKey, clientRequestId: keyFor(stepKey) });
        requestKeys.delete(stepKey);
      });
    },
    act: (event, stepKey) => {
      submit(async () => {
        await workflowAction(threadId, event, stepKey, lastEntryNumber);
      });
    },
  };
}
