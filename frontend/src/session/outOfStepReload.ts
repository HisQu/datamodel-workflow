/** How long after loading the page again by itself a tab doesn't do so again. */
export const RELOAD_AGAIN_AFTER_MILLISECONDS = 60_000;

const RELOADED_AT_KEY = "dmw.session.outOfStepReloadAt";

/**
 * Whether this tab may load the page again by itself, now, because a request of its session named no session: at most
 * once a minute, across loads of the page (the time is kept in this tab's session storage). If the newly loaded page is
 * out of step again, the person signs in again instead of the page loading for ever. Without readable storage the bound
 * can't hold across loads, so the page doesn't reload by itself.
 */
export function mayReloadOutOfStep(storage: () => Storage, now: number): boolean {
  try {
    const kept = storage();
    const reloadedAt = Number(kept.getItem(RELOADED_AT_KEY) ?? Number.NEGATIVE_INFINITY);
    if (now - reloadedAt < RELOAD_AGAIN_AFTER_MILLISECONDS) return false;
    kept.setItem(RELOADED_AT_KEY, String(now));
    return true;
  } catch {
    return false;
  }
}
