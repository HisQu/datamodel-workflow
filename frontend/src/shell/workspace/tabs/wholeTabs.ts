import type { Model } from "flexlayout-react";

/** The tab container's own padding (FlexLayout's light theme), which a crowded strip drops (workspace-tabs.css). */
const CONTAINER_PADDING_PX = 8;
/** What a crowded strip keeps beside its tabs for the hidden-tabs "N" and the button bar's padding. */
const OVERFLOW_RESERVE_PX = 64;

/**
 * Keeps every tab strip browser-like (Johannes, 25 Nov 15:16): until its tabs reach their minimum width, CSS shrinks
 * them alike; past that the strip is "crowded": its tabs keep that minimum and its scrolling part is as wide as the
 * whole tabs that fit, so the tabs overflow the row, FlexLayout puts "+ ⌄ ×" after the last visible one and lists the
 * rest under "N", and a scroll snaps from tab to tab, so none shows cut part-way. Both are read from the strip's outer
 * width and its buttons, which FlexLayout moving the buttons does not change. Returns the function that stops it.
 */
export function keepTabsWhole(root: HTMLElement, model: Model): () => void {
  let frame: number | null = null;
  root.setAttribute("data-fit-setup", "");
  const fit = () => {
    frame = null;
    root.setAttribute("data-fit-ran", "");
    root.querySelectorAll<HTMLElement>(".flexlayout__tabset_tabbar_outer").forEach((outer) => {
      fitStrip(outer);
      resized.observe(outer);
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
  // A phone's strip shows only the tab worked in; the hidden ones take no room.
  const tabs = [...outer.querySelectorAll<HTMLElement>(".flexlayout__tab_button")].filter((tab) => tab.getClientRects().length > 0);
  const minimum = tabs.length === 0 ? 0 : Number.parseFloat(getComputedStyle(tabs[0] as HTMLElement).minWidth);
  const buttons = outer.querySelector(".flexlayout__tab_toolbar_sticky_buttons_container")?.getBoundingClientRect().width ?? 0;
  // The button bar keeps its padding beside the row even while the buttons sit in the row.
  const toolbar = outer.querySelector(".flexlayout__tab_toolbar");
  const toolbarStyle = toolbar === null ? null : getComputedStyle(toolbar);
  const toolbarPadding = toolbarStyle === null ? 0 : Number.parseFloat(toolbarStyle.paddingLeft) + Number.parseFloat(toolbarStyle.paddingRight);
  const crowded = minimum > 0 && tabs.length * minimum > outer.clientWidth - buttons - toolbarPadding - CONTAINER_PADDING_PX;
  outer.setAttribute("data-fit", crowded ? "crowded" : `roomy-${tabs.length}-${minimum}-${outer.clientWidth}-${Math.round(buttons)}-${Math.round(toolbarPadding)}`);
  if (!crowded) {
    outer.removeAttribute("data-crowded");
    outer.style.removeProperty("--app-strip-width");
    return;
  }
  const whole = Math.max(1, Math.floor((outer.clientWidth - buttons - OVERFLOW_RESERVE_PX) / minimum));
  outer.setAttribute("data-crowded", "");
  outer.style.setProperty("--app-strip-width", `${whole * minimum}px`);
  // FlexLayout scrolls the selected tab into view from code, which a scroll snap doesn't correct: the strip starts at a
  // tab's edge, the one that keeps the selected tab whole.
  const inner = outer.querySelector<HTMLElement>(".flexlayout__tabset_tabbar_inner");
  const selected = outer.querySelector<HTMLElement>(".flexlayout__tab_button--selected");
  if (inner === null) return;
  let start = Math.floor(inner.scrollLeft / minimum) * minimum;
  if (selected !== null && selected.offsetLeft + minimum > start + whole * minimum) start += minimum;
  if (selected !== null && selected.offsetLeft < start) start = selected.offsetLeft;
  if (start !== inner.scrollLeft) inner.scrollLeft = start;
}
