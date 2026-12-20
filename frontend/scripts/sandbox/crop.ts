import type { Page } from "playwright-core";

/** A literal visible panel, bounded by the current viewport. Never scroll or resize it. */
export async function panelBounds(page: Page, selector: string) {
  const visible = page.locator(selector).filter({ visible: true });
  if ((await visible.count()) !== 1) throw new Error("clip must match exactly one visible element");
  const bounds = await visible.boundingBox();
  const viewport = page.viewportSize();
  if (
    bounds === null ||
    viewport === null ||
    !Object.values(bounds).every(Number.isFinite) ||
    bounds.width <= 0 ||
    bounds.height <= 0 ||
    bounds.x < 0 ||
    bounds.y < 0 ||
    bounds.x + bounds.width > viewport.width ||
    bounds.y + bounds.height > viewport.height
  ) {
    throw new Error("clip must fit within the viewport with positive finite dimensions");
  }
  return bounds;
}
