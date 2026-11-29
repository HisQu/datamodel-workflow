import { jumpTo } from "../../../ui/navigation/jumpTarget";

/**
 * Brings the unit in focus into view from its top, just below the review's sticky decision bar, where it doesn't
 * already show there: a finding opened from the bar and the unit a mark moved on to land visibly, also at 380 px, where
 * the unit sits below the outline and the bar is tall (#241, #238).
 */
export function showUnit(region: HTMLElement | null, bar: HTMLElement | null): void {
  if (region === null) return;
  const barBottom = bar?.getBoundingClientRect().bottom ?? 0;
  const top = region.getBoundingClientRect().top;
  if (top >= barBottom && top < window.innerHeight / 2) return;
  region.style.scrollMarginTop = `${String((bar?.offsetHeight ?? 0) + 8)}px`;
  jumpTo(region, "start", { takeFocus: false });
}
