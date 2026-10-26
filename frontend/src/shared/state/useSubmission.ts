import { useCallback, useReducer, useRef } from "react";
import { reportUiError, toUiError, type UiError } from "../../errors/uiError";
import { defineStateMachine } from "./stateMachine";

/** A form or action that sends something once per user request. */
export type SubmissionState =
  | { readonly status: "idle" }
  | { readonly status: "submitting" }
  | { readonly status: "succeeded" }
  | { readonly status: "failed"; readonly error: UiError };

type SubmissionEvent =
  | { readonly type: "started" }
  | { readonly type: "succeeded" }
  | { readonly type: "failed"; readonly error: UiError }
  | { readonly type: "reset" };

const started = (): SubmissionState => ({ status: "submitting" });

export const transitionSubmission = defineStateMachine<SubmissionState, SubmissionEvent>("submission", {
  idle: { started },
  submitting: {
    succeeded: () => ({ status: "succeeded" }),
    failed: (_state, event) => ({ status: "failed", error: event.error }),
  },
  succeeded: { started },
  failed: { started, reset: () => ({ status: "idle" }) },
});

export interface SubmissionHandle {
  readonly state: SubmissionState;
  /** Runs `action` unless a submission is already running. */
  readonly submit: (action: () => Promise<void>) => void;
  /** Forget a failure once what was sent has changed, so its error no longer shows. */
  readonly reset: () => void;
}

export function useSubmission(): SubmissionHandle {
  const [state, dispatch] = useReducer(transitionSubmission, { status: "idle" });
  // Guards against a second start before React has rendered "submitting", for example a
  // double click or an effect that runs twice in development.
  const runningRef = useRef(false);

  const submit = useCallback((action: () => Promise<void>) => {
    if (runningRef.current) {
      return;
    }
    runningRef.current = true;
    dispatch({ type: "started" });
    action().then(
      () => {
        runningRef.current = false;
        dispatch({ type: "succeeded" });
      },
      (caught: unknown) => {
        runningRef.current = false;
        const error = toUiError(caught);
        reportUiError(error);
        dispatch({ type: "failed", error });
      },
    );
  }, []);

  const reset = useCallback(() => {
    dispatch({ type: "reset" });
  }, []);

  return { state, submit, reset };
}
