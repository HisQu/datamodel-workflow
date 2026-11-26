import type { Model } from "flexlayout-react";

/** The tab container's own padding (FlexLayout's light theme), which a crowded strip drops (workspace-tabs.css). */
const CONTAINER_PADDING_PX = 8;

/**
 * Keeps every tab strip browser-like (Johannes, 25 Nov 15:16): until its tabs reach their minimum width, CSS shrinks
 * them alike; past that the strip is "crowded" and each tab takes one exact width, the strip's room divided by the
 * number of whole tabs that fit, so the tabs overflow the row, FlexLayout puts "+ ⌄ ×" after the last visible one and
 * lists the rest under "N", and a scroll snaps from tab to tab, so none shows cut part-way. Whether a strip is crowded
 * is read from its outer width, which docking the buttons does not change. Returns the function that stops it.
 */
export function keepTabsWhole(root: HTMLElement, model: Model): () => void {
  let frame: number | null = null;
  const fit = () => {
    frame = null;
    root.querySelectorAll<HTMLElement>(".flexlayout__tabset_tabbar_outer").forEach((outer) => {
      fitStrip(outer);
      resized.observe(outer);
      const inner = outer.querySelector(".flexlayout__tabset_tabbar_inner");
      if (inner !== null) resized.observe(inner);
    });
  };
  const schedule = () => { frame ??= requestAnimationFrame(fit); };
  const resized = new ResizeObserver(schedule);
  resized.observe(root);
  model.addChangeListener(schedule);
  schedule();
  return () => {
    if (frame !== null) cancelAnimationFrame(frame);
    model.removeChangeListener(schedule);
    resized.disconnect();
  };
}

function fitStrip(outer: HTMLElement): void {
  const inner = outer.querySelector<HTMLElement>(".flexlayout__tabset_tabbar_inner");
  if (inner === null) return;
  // A phone's strip shows only the tab worked in; the hidden ones take no room.
  const tabs = [...inner.querySelectorAll<HTMLElement>(".flexlayout__tab_button")].filter((tab) => tab.getClientRects().length > 0);
  const minimum = tabs.length === 0 ? 0 : Number.parseFloat(getComputedStyle(tabs[0] as HTMLElement).minWidth);
  const buttons = outer.querySelector(".flexlayout__tab_toolbar_sticky_buttons_container")?.getBoundingClientRect().width ?? 0;
  const crowded = minimum > 0 && tabs.length * minimum > outer.clientWidth - buttons - CONTAINER_PADDING_PX;
  if (!crowded) {
    inner.removeAttribute("data-crowded");
    inner.style.removeProperty("--app-tab-width");
    return;
  }
  const room = inner.clientWidth;
  const whole = Math.max(1, Math.floor(room / minimum));
  inner.setAttribute("data-crowded", "");
  inner.style.setProperty("--app-tab-width", `${room / whole}px`);
}
