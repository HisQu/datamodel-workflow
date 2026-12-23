import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import ItemReferenceName from "./ItemReferenceName";
import { ItemNameCache } from "./itemNameCache";
import { ItemNameContext } from "./itemNameContext";

const REFERENCE = "0192f0e2-aaaa-7000-8000-000000000001@1111111111";

function render(props: { showVersion?: boolean; fallback?: string }): string {
  const cache = new ItemNameCache("session", "project", () => Promise.resolve("Fictional labels"));
  return renderToStaticMarkup(
    createElement(
      ItemNameContext.Provider,
      { value: cache },
      createElement(ItemReferenceName, { reference: REFERENCE, link: false, ...props }),
    ),
  );
}

describe("an item reference without its version (a kept step's note)", () => {
  it("shows no hash, only the fallback until the name is read, and keeps the reference as tooltip", () => {
    const markup = render({ showVersion: false, fallback: "labels" });
    const shown = markup.replace(/ title="[^"]*"/u, "");

    expect(shown).toContain("labels");
    expect(shown).not.toContain("@111111");
    expect(shown).not.toContain("0192f0e2");
    expect(markup).toContain(`title="${REFERENCE}"`);
    // still shows the short version by default.
    expect(render({})).toContain("@111111");
  });
});
