// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import "../../../i18n";
import { DetailLevelContext, type DetailLevel } from "../../../vendor/regest-view/statements/detailLevel";
import TermLink from "./TermLink";

it.each([
  ["essentials", null],
  ["details", null],
  ["technical", "https://example.invalid/fictional#in"],
] as const)(
  "shows a term's address on hover at the %s level only where it is technical",
  (level: DetailLevel, title) => {
    // Spec: #202 step 8 (IM-DOCUMENTS): names are labels, not addresses; IRIs only at the technical level.
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    const host = document.createElement("div"),
      root = createRoot(host);
    try {
      act(() => {
        root.render(
          createElement(
            DetailLevelContext.Provider,
            { value: level },
            createElement(TermLink, { iri: "https://example.invalid/fictional#in", commit: null, cards: null }),
          ),
        );
      });
      expect(host.querySelector("span")?.getAttribute("title")).toBe(title);
    } finally {
      act(() => {
        root.unmount();
      });
    }
  },
);
