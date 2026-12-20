import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import "../../../../i18n";
import OutputsSoFar from "./OutputsSoFar";

vi.mock("../threadPageContext", () => ({
  useThreadContext: () => ({
    threadId: "fictional-thread",
    workflowNameOf: () => null,
    stepNameIn: (workflow: string, key: string) =>
      workflow === "draft@1" && key === "expand" ? "Abkürzungen auflösen" : null,
  }),
}));

// Spec: RL-2: a Thread's output and switch labels use the same translated producer name.
it("names an output's producer using the Thread's localized step catalogue", () => {
  const html = renderToStaticMarkup(
    createElement(
      MemoryRouter,
      null,
      createElement(OutputsSoFar, {
        made: [
          {
            entry: 4,
            part: "expanded",
            stepKey: "expand",
            stepName: "Expand abbreviations",
            workflow: "draft@1",
            kind: "text",
            value: { name: "expanded", kind: "text", entry: 4, text: "Fictional entry" },
          },
        ],
      }),
    ),
  );
  expect(html).toContain("Abkürzungen auflösen");
  expect(html).not.toContain("Expand abbreviations");
});
