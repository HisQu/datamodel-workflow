import type { Page } from "playwright-core";

/** Where a box sits across the window, as the browser measured it. */
export interface Span {
  readonly left: number;
  readonly right: number;
}

/** A row of items that scrolls in a view, such as a tab strip, and what follows the items, such as its buttons. */
export interface RowSpans {
  readonly view: Span;
  /** The items drawn (a hidden one takes no room and is not here), in row order. */
  readonly items: readonly Span[];
  readonly next: Span | null;
  readonly windowWidth: number;
}

/** What `whole` measures: the row (its `nth` match that shows) and, inside it, its items, their view and what follows them. */
export interface RowSelectors {
  readonly row: string;
  readonly items: string;
  readonly view: string;
  readonly next: string;
  readonly nth: number;
}

// Subpixel layout rounds; a cut item misses by far more.
const TOLERANCE_PX = 1;

/**
 * Why a row does not read as a browser's tab strip, or nothing: every item drawn is wholly in its view or wholly out of
 * it (none shows cut), one at least is in, and what follows the items starts within `gap` px after the last one in
 * view and ends inside the window.
 */
export function rowProblems(row: RowSpans, gap: number): string[] {
  const inView = (item: Span) =>
    item.left >= row.view.left - TOLERANCE_PX && item.right <= row.view.right + TOLERANCE_PX;
  const outOfView = (item: Span) =>
    item.right <= row.view.left + TOLERANCE_PX || item.left >= row.view.right - TOLERANCE_PX;
  const problems = row.items.flatMap((item, index) =>
    inView(item) || outOfView(item)
      ? []
      : [`item ${String(index + 1)} is cut by its view (${spanText(item)} in ${spanText(row.view)})`],
  );
  const shown = row.items.filter(inView);
  const last = shown.at(-1);
  if (last === undefined) return [...problems, "no item is wholly in view"];
  if (row.next === null) return [...problems, "nothing follows the items"];
  const after = row.next.left - last.right;
  if (after < -TOLERANCE_PX || after > gap)
    problems.push(`what follows starts ${after.toFixed(1)} px after the last item in view, not within ${String(gap)}`);
  if (row.next.right > row.windowWidth + TOLERANCE_PX)
    problems.push(
      `what follows ends at ${row.next.right.toFixed(1)} px, outside the window's ${String(row.windowWidth)}`,
    );
  return problems;
}

const spanText = (span: Span) => `${span.left.toFixed(1)}–${span.right.toFixed(1)}`;

/** Measures the row in the page; fails when the row, its view or what follows is not there. */
export async function rowSpans(page: Page, selectors: RowSelectors): Promise<RowSpans> {
  const row = page.locator(selectors.row).filter({ visible: true }).nth(selectors.nth);
  return row.evaluate((element, { items, view, next }) => {
    const span = (box: Element): Span => {
      const rect = box.getBoundingClientRect();
      return { left: rect.left, right: rect.right };
    };
    const viewBox = element.querySelector(view);
    if (viewBox === null) throw new Error(`the row holds no ${view}`);
    const nextBox = element.querySelector(next);
    return {
      view: span(viewBox),
      items: [...element.querySelectorAll(items)].filter((item) => item.getBoundingClientRect().width > 0).map(span),
      next: nextBox === null ? null : span(nextBox),
      windowWidth: window.innerWidth,
    };
  }, selectors);
}
