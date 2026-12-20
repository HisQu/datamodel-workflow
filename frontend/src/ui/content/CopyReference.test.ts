import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import CopyReference from "./CopyReference";
import { copyText } from "./useCopyToClipboard";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const REFERENCE = `01a15806-0000-7000-8000-000000000000@${"b".repeat(40)}`;

describe("copy reference", () => {
  it("is an icon button named for what it copies and described by the value", () => {
    const html = renderToStaticMarkup(createElement(CopyReference, { value: REFERENCE }));
    expect(html).toContain('aria-label="common.copyReference.label"');
    const describedBy = /aria-describedby="([^"]+)"/.exec(html)?.[1];
    expect(describedBy).toBeDefined();
    // The element the button points to holds the copied value, whatever else it carries.
    const description = new RegExp(`<[^>]*\\bid="${describedBy ?? ""}"[^>]*>([^<]*)<`).exec(html)?.[1];
    expect(description).toBe(REFERENCE);
    // takes a caller's accessible name.
    {
      const html = renderToStaticMarkup(
        createElement(CopyReference, { value: REFERENCE, label: "Copy the item reference" }),
      );
      expect(html).toContain('aria-label="Copy the item reference"');
    }
  });

  it("copies the exact value and reports failure instead of throwing", async () => {
    const writeText = vi.fn(() => Promise.resolve());
    await expect(copyText(REFERENCE, { writeText })).resolves.toBe("copied");
    expect(writeText).toHaveBeenCalledWith(REFERENCE);
    await expect(copyText(REFERENCE, { writeText: () => Promise.reject(new Error("denied")) })).resolves.toBe("failed");
    await expect(copyText(REFERENCE, undefined)).resolves.toBe("failed");
  });
});
