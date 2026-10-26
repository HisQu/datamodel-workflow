import { useEffect } from "react";
import { useSearchParams } from "react-router";
import { WORKFLOW_EDIT_STEP_PARAMETER } from "../../../shared/routing/appPaths";

/**
 * A graph card's "Edit…" hands the step's key over in `?step=`: consumed once, it selects
 * the step and opens its form, so the new step version and the Workflow pinned to it go
 * into one change set. Other editor URL state stays.
 */
export function useStepHandoff(open: (stepKey: string) => void): void {
  const [parameters, setParameters] = useSearchParams();
  const stepKey = parameters.get(WORKFLOW_EDIT_STEP_PARAMETER);
  useEffect(() => {
    if (stepKey === null) {
      return;
    }
    open(stepKey);
    setParameters(
      (current) => {
        const next = new URLSearchParams(current);
        next.delete(WORKFLOW_EDIT_STEP_PARAMETER);
        return next;
      },
      { replace: true },
    );
  }, [stepKey, open, setParameters]);
}
