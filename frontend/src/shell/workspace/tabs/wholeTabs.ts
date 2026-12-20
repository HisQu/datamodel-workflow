import type { Model } from "flexlayout-react";

/** The tab container's own padding (FlexLayout's light theme), which a crowded strip drops (workspace-tabs.css). */
const CONTAINER_PADDING_PX = 8;
/** What a crowded strip keeps beside its tabs for the hidden-tabs "N" and the button bar's padding. */
const OVERFLOW_RESERVE_PX = 64;

/**
 * Keeps every tab strip browser-like (Johannes, 25 Nov 15:16): until its tabs reach their minimum width, CSS shrinks
 * them alike; past that the strip is "crowded": its tabs keep that minimum and its scrolling part is as wide as the
 * whole tabs that fit, so the tabs overflow the row, "+ ×" stay after the last visible one, FlexLayout lists the rest
 * under "N", and a scroll snaps from tab to tab, so none shows cut part-way. Both are read from the strip's outer width
 * and its buttons. Returns the function that stops it.
 */
export function keepTabsWhole(root: HTMLElement, model: Model): () => void {
  let frame: number | null = null;
  const fit = () => {
    frame = null;
    root.querySelectorAll<HTMLElement>(".flexlayout__tabset_tabbar_outer").forEach((outer) => {
      fitStrip(outer);
      resized.observe(outer);
    });
  };
  const schedule = () => {
    frame ??= requestAnimationFrame(fit);
  };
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
  const tabs = [...outer.querySelectorAll<HTMLElement>(".flexlayout__tab_button")].filter(
    (tab) => tab.getClientRects().length > 0,
  );
  const minimum = tabs.length === 0 ? 0 : Number.parseFloat(getComputedStyle(tabs[0] as HTMLElement).minWidth);
  const buttons = buttonsWidth(outer);
  // The button bar's own padding, beside the buttons.
  const toolbar = outer.querySelector(".flexlayout__tab_toolbar");
  const toolbarStyle = toolbar === null ? null : getComputedStyle(toolbar);
  const toolbarPadding =
    toolbarStyle === null
      ? 0
      : Number.parseFloat(toolbarStyle.paddingLeft) + Number.parseFloat(toolbarStyle.paddingRight);
  // FlexLayout puts a divider between tabs: a tab and its divider are one step of the row.
  const divider = outer.querySelector(".flexlayout__tabset_tab_divider")?.getBoundingClientRect().width ?? 0;
  const step = minimum + divider;
  const crowded =
    minimum > 0 && tabs.length * step - divider > outer.clientWidth - buttons - toolbarPadding - CONTAINER_PADDING_PX;
  if (!crowded) {
    outer.removeAttribute("data-crowded");
    outer.style.removeProperty("--app-strip-width");
    return;
  }
  const whole = Math.max(1, Math.floor((outer.clientWidth - buttons - OVERFLOW_RESERVE_PX + divider) / step));
  outer.setAttribute("data-crowded", "");
  outer.style.setProperty("--app-strip-width", `${whole * step - divider}px`);
  // FlexLayout scrolls the selected tab into view from code, which a scroll snap doesn't correct: the strip starts at a
  // tab's edge, the one that keeps the selected tab whole.
  const inner = outer.querySelector<HTMLElement>(".flexlayout__tabset_tabbar_inner");
  const selected = outer.querySelector<HTMLElement>(".flexlayout__tab_button--selected");
  if (inner === null) return;
  let start = Math.floor(inner.scrollLeft / step) * step;
  if (selected !== null && selected.offsetLeft + minimum > start + whole * step - divider) start += step;
  if (selected !== null && selected.offsetLeft < start) start = selected.offsetLeft;
  if (start !== inner.scrollLeft) inner.scrollLeft = start;
}

/** The strip's own "+ ×" (TabLayoutView's `app-tab-strip-buttons`, in FlexLayout's button bar), with its margins. */
function buttonsWidth(outer: HTMLElement): number {
  const group = outer.querySelector<HTMLElement>(".app-tab-strip-buttons");
  if (group === null) return 0;
  const style = getComputedStyle(group);
  return (
    group.getBoundingClientRect().width + Number.parseFloat(style.marginLeft) + Number.parseFloat(style.marginRight)
  );
}
