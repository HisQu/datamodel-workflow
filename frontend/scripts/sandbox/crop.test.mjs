import { describe, expect, it } from "vitest";
import { chromium } from "playwright-core";
import { panelBounds } from "./crop.ts";

// Spec: accepted R5 crop contract: one visible panel wholly within the viewport.
describe("literal sandbox panel bounds", () => {
  it("measures one visible panel and refuses missing, ambiguous or partial panels", async () => {
    const browser = await chromium.launch({ headless: true, ...(process.env["CHECK_CHROMIUM"] ? { executablePath: process.env["CHECK_CHROMIUM"] } : {}) });
    try {
      const page = await browser.newPage({ viewport: { width: 800, height: 600 } });
      await page.setContent('<div class="panel" style="position:absolute;left:20px;top:30px;width:100px;height:50px"></div><div class="panel" hidden></div>');
      expect(await panelBounds(page, ".panel")).toEqual({ x: 20, y: 30, width: 100, height: 50 });
      await expect(panelBounds(page, ".missing")).rejects.toThrow(/exactly one visible/);
      await page.locator(".panel").last().evaluate((element) => { element.removeAttribute("hidden"); element.setAttribute("style", "width:20px;height:20px"); });
      await expect(panelBounds(page, ".panel")).rejects.toThrow(/exactly one visible/);
      await page.locator(".panel").last().evaluate((element) => element.remove());
      await page.locator(".panel").evaluate((element) => { element.setAttribute("style", "position:absolute;left:790px;top:0;width:100px;height:50px"); });
      await expect(panelBounds(page, ".panel")).rejects.toThrow(/fit within the viewport/);
    } finally {
      await browser.close();
    }
  });
});
