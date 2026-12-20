import { createContext } from "react";
import type { ConnectorOptions } from "./llmOptions";
import type { StartRouteDraft } from "./startRouteDraft";

/**
 * A start's LLM choice (F106, TR-A2-04), held by the preparation (`RunPreparation`) and shown
 * where the start form places it: the Thread's default above Start (`StartRoutes`), and each
 * agent step's own in its row (`StartStepRoute`). Both choose in the one LLM picker, judged by
 * the server's route options for this start.
 */
export interface StartRoutesValue {
  readonly projectId: string;
  readonly workflow: string;
  readonly contentVersion: string;
  /** `undefined` until the PCs are read; `null` when none of them offers a route. */
  readonly draft: StartRouteDraft | null | undefined;
  readonly onDraftChange: (draft: StartRouteDraft | null) => void;
  readonly disabled: boolean;
  /** Why the start can't run with its chosen permission mode on the chosen PC (`chosenWithheldText`); `null` when it can. */
  readonly onPermissionWithheld?: (reason: string | null) => void;
  /** The first choice from the PCs' options and automatic hosting's (`automatic`); absent: automatic hosting's. A batch's own rule (`suggestedBatchDraft`). */
  /** The permission profile the start runs with, when it is settled: only the PCs that offer it are offered. */
  readonly profile?: string;
  readonly firstDraft?: (
    choices: readonly ConnectorOptions[],
    automatic: StartRouteDraft | null,
  ) => StartRouteDraft | null;
}

export const StartRoutesContext = createContext<StartRoutesValue | null>(null);
