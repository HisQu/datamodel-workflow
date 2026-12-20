import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import type { ThreadBindings, ThreadSettings } from "../../../api/threads/liveMessages";
import { changeSettings, readThread, renameThread } from "../../../api/threads/threadsApi";
import { toUiError, UiErrorException } from "../../../errors/uiError";

/** A Run's settings and bindings as one read of it has them, with the entry they are as of. */
export type SettingsBase = Pick<ThreadOverview, "threadId" | "lastEntryNumber" | "settings" | "bindings">;

/** What a Run is set up with: its settings and bindings, which one change replaces together. */
export interface RunSetup {
  readonly settings: ThreadSettings;
  readonly bindings: ThreadBindings;
}

/** One control's change, applied to the setup the Run has: only the fields it means; `null` where they already are as meant. */
export type SettingsChange = (current: RunSetup) => RunSetup | null;

/**
 * Change a Run's settings (host only) by `change` alone: several controls write them (the
 * default LLM, a step's, "Stop before agent steps", hosting, the entry), and the server replaces
 * them whole, conditional on the last entry the writer saw (T-1). So the change is applied to
 * the settings read with that entry; when the log moved on meanwhile, the Run is read again and
 * the same change applied to what it has now, so another control's change made in between stays
 * (review R2-03). A second conflict is the refusal the caller shows; nothing is resent silently.
 * `holds`: what the change was decided on, such as the default a step goes back to; where the
 * Run read anew no longer has it, the conflict is shown instead (Sol r1 S4).
 */
export async function changeThreadSettings(
  base: SettingsBase,
  change: SettingsChange,
  holds: (current: ThreadOverview) => boolean = () => true,
): Promise<void> {
  try {
    await sendChange(base, change);
  } catch (caught) {
    if (!isLogConflict(caught)) throw asUiException(caught);
    const current = await readThread(base.threadId);
    if (!holds(current)) throw asUiException(caught);
    await sendChange(current, change);
  }
}

/** A change of the settings alone, by `edit` of the settings the Run has (`null`: nothing to change); its bindings stay. */
export function settingsChange(edit: (settings: ThreadSettings) => ThreadSettings | null): SettingsChange {
  return (current) => {
    const settings = edit(current.settings);
    return settings === null ? null : { settings, bindings: current.bindings };
  };
}

/**
 * The top-level fields `chosen` sets apart from `from`, as a change: a whole setup chosen elsewhere (the hosting form, the
 * server's automatic host) meant only those. A field another write changed since `from` keeps that write's value: the
 * choice was made on what it replaced (Sol on 44488c0f0, item 6: a suggested profile never overwrites a profile saved
 * meanwhile).
 */
export function changeToSettings(from: ThreadSettings, chosen: ThreadSettings): SettingsChange {
  const same = (left: unknown, right: unknown) => JSON.stringify(left) === JSON.stringify(right);
  const before = new Map<string, unknown>(Object.entries(from));
  const fields = Object.entries(chosen).filter(([field, value]) => !same(value, before.get(field)));
  return settingsChange((settings) => {
    const now = new Map<string, unknown>(Object.entries(settings));
    const applied = fields.filter(
      ([field, value]) => same(now.get(field), before.get(field)) && !same(now.get(field), value),
    );
    return applied.length === 0 ? null : { ...settings, ...Object.fromEntries(applied) };
  });
}

/** Rename the Thread (host only, F68): the title is all it sends, so it goes once more on the server's newest if the log moved on. */
export async function changeThreadTitle(
  threadId: string,
  expectedLastEntryNumber: number,
  title: string,
): Promise<void> {
  try {
    await renameThread(threadId, expectedLastEntryNumber, title);
  } catch (caught) {
    const reported = isLogConflict(caught) ? conflictProblem(caught).details["last_entry_number"] : undefined;
    if (typeof reported !== "number") throw asUiException(caught);
    await renameThread(threadId, reported, title);
  }
}

async function sendChange(base: SettingsBase, change: SettingsChange): Promise<void> {
  const changed = change({ settings: base.settings, bindings: base.bindings });
  if (changed === null) return;
  await changeSettings(base.threadId, base.lastEntryNumber, changed.settings, changed.bindings);
}

function isLogConflict(caught: unknown): boolean {
  const error = toUiError(caught);
  return error.kind === "problem" && error.problem.code === "thread_log_conflict";
}

function conflictProblem(caught: unknown): { readonly details: Readonly<Record<string, unknown>> } {
  const error = toUiError(caught);
  return error.kind === "problem" ? error.problem : { details: {} };
}

function asUiException(caught: unknown): UiErrorException {
  return caught instanceof UiErrorException ? caught : new UiErrorException(toUiError(caught));
}
