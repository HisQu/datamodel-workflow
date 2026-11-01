// D3: Chromium flushes every connection, loopback included, when any interface on the host gains or
// loses an address or a link: another job's Docker network or container coming or going (probes on
// the fleet, 31 Oct 2026: 72 to 140 aborted loads per event). A browser in a network namespace of
// its own (scripts/browser_namespace.py) sees none of it. Where a host can't make one, a page whose
// render loads were aborted is left half loaded and fails by name. The one test for the sandbox's
// walk driver (sandbox/drive.ts) and the visible-ids check (check-visible-ids.mjs).

export const NETWORK_CHANGED = "net::ERR_NETWORK_CHANGED";
// What a page needs to show itself: its modules, styles, fonts and images. A background fetch the
// app shrugs off (its build check) doesn't count.
const RENDER_LOADS = new Set(["document", "script", "stylesheet", "font", "image"]);

/** Whether a host network change aborted this failed request, one its page needs to render. */
export function abortedByNetworkChange(request) {
  return request.failure()?.errorText === NETWORK_CHANGED && RENDER_LOADS.has(request.resourceType());
}
