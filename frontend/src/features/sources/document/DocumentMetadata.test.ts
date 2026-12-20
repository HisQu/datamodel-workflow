// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import DocumentMetadata from "./DocumentMetadata";
import { PAGES_METADATA_KEY } from "./pageMap";

it("reads a document's metadata as one line of names and values, under no heading of its own", async () => {
  // Spec: usability round 5 (4 Nov), P3: a "Metadata" block took about 150 px for one lowercase volume field; "Fold the
  // volume into the header"; no eyebrow or system labels (IM-RULES). The page map stays out.
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    await act(async () => {
      root.render(createElement(DocumentMetadata, { metadata: { volume: "3", [PAGES_METADATA_KEY]: "{}" } }));
      await Promise.resolve();
    });
    expect(host.querySelector("h1, h2, h3, h4")).toBeNull();
    expect(host.textContent).not.toContain("Metadata");
    const pairs = [...host.querySelectorAll("dt")].map(
      (term) => `${term.textContent} ${term.nextElementSibling?.textContent ?? ""}`,
    );
    expect(pairs).toEqual(["volume 3"]);
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    vi.unstubAllGlobals();
  }
});
