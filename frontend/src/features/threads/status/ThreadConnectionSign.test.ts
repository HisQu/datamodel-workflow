import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import i18n from "../../../i18n";
import ThreadConnectionSign from "./ThreadConnectionSign";

const sign = (state: "live" | "saved" | "closed") =>
  renderToStaticMarkup(createElement(ThreadConnectionSign, { state }));

// Spec: Johannes, 4 Nov 09:28: "Verbunden" is a connection, not a Run's progress; the orchestrator, 09:43: the
// connection becomes a small secondary sign, not the badge. A closed Run runs nowhere, so it has none.
it("says whether the Run is connected as a small sign, not a badge", async () => {
  await i18n.changeLanguage("de");
  expect(sign("live")).toContain("Verbunden");
  expect(sign("saved")).toContain("Nicht verbunden");
  expect(sign("live")).not.toContain("app-chip");
  expect(sign("closed")).toBe("");
});
