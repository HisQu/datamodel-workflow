import type { ThreadBindings, ThreadSettings } from "../../../api/threads/liveMessages";
import { changeSettings } from "../../../api/threads/threadsApi";
import { toUiError, UiErrorException } from "../../../errors/uiError";

/**
 * Change a Thread's settings (host only). The change is conditional on the last entry the
 * host saw (T-1); when the log moved on meanwhile, it is sent once more on the number the
 * server reports, because a settings change does not depend on what was said in between.
 */
export async function changeThreadSettings(
  threadId: string,
  expectedLastEntryNumber: number,
  settings: ThreadSettings,
  bindings: ThreadBindings,
): Promise<void> {
  try {
    await changeSettings(threadId, expectedLastEntryNumber, settings, bindings);
  } catch (caught) {
    const error = toUiError(caught);
    const reported = error.kind === "problem" && error.problem.code === "thread_log_conflict" ? error.problem.details["last_entry_number"] : undefined;
    if (typeof reported !== "number") {
      throw caught instanceof UiErrorException ? caught : new UiErrorException(error);
    }
    await changeSettings(threadId, reported, settings, bindings);
  }
}
