import { useMemo } from "react";
import { newClientKey } from "../../../api/threads/threadsApi";
import { useWorkspace } from "../../../shell/workspace";
import { preparationPath } from "./intentAddress";
import type { PrepareOptions, ThreadIntent, ThreadPreparation } from "./threadIntent";

/**
 * `threads.prepare(intent)` (WA-11): the one way a feature starts work. It opens the Thread
 * view in preparation through the workspace (WA-10) and does nothing else: no model call, no
 * Thread on the server. Work with a context (`returnTo`) follows the account's content-opening
 * choice (Johannes, 5 Nov 17:51); an explicitly named beside command keeps its placement. Work
 * started from the Threads section itself opens in place.
 */
export function useThreadPreparation(): ThreadPreparation {
  const workspace = useWorkspace();
  return useMemo(
    () => ({
      prepare: (intent: ThreadIntent, options?: PrepareOptions) => {
        workspace.open(preparationPath({ intent, requestKey: newClientKey() }), {
          placement:
            options?.placement ?? (intent.returnTo === null || options?.inPlace === true ? "active" : "content"),
          replace: options?.inPlace === true,
          ...(options?.focusSameWork === true ? { focusSameWork: true } : {}),
        });
      },
    }),
    [workspace],
  );
}
