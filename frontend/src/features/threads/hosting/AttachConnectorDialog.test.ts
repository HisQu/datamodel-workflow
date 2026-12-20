// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { UiErrorException } from "../../../errors/uiError";
import AttachConnectorDialog from "./AttachConnectorDialog";

vi.mock("../page/threadPageContext", () => ({
  useThreadContext: () => ({
    threadId: "fictional-thread",
    overview: { settings: { route: null }, attachedConnector: "pc-a" },
    runApprovals: new Map([["tool-turn", { toolName: "expand_abbreviations", stepKey: "prepare" }]]),
    stepName: () => "Expand abbreviations",
  }),
}));
vi.mock("./automaticHosting", () => ({
  applyHostingChoice: () =>
    Promise.reject(
      new UiErrorException({
        kind: "problem",
        problem: {
          type: "urn:dmw:error:thread_busy",
          code: "thread_busy",
          title: "Busy",
          status: 409,
          detail: "An agent turn is open",
          instance: "",
          requestId: "",
          details: {},
        },
      }),
    ),
}));
vi.mock("./HostingChoiceForm", () => ({
  default: ({ onSubmit }: { onSubmit: (choice: unknown, chosenFrom: unknown) => void }) =>
    createElement(
      "button",
      {
        onClick: () => {
          onSubmit({ connectorId: "pc-b" }, { route: null, permissionProfile: "reviewed", fallbackRoutes: [] });
        },
      },
      "Move",
    ),
}));

// Spec: RL-3: a move refused during tool approval names the tool and says to answer or cancel it.
it.each([
  ["en", "Expand abbreviations is waiting for approval. Answer or cancel it in the Run, then try again."],
  ["de", "Expand abbreviations wartet auf Freigabe. Im Durchlauf beantworten oder abbrechen, dann erneut versuchen."],
])("explains the waiting tool after a refused move in %s", async (language, message) => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage(language);
  const container = document.createElement("div");
  document.body.append(container);
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(createElement(AttachConnectorDialog, { onClose: vi.fn() }));
      await Promise.resolve();
    });
    await act(async () => {
      [...document.querySelectorAll("button")].find((button) => button.textContent === "Move")?.click();
      await Promise.resolve();
    });
    expect(document.body.textContent).toContain(message);
    expect(document.body.textContent).not.toContain(
      language === "en" ? "An agent turn is running" : "Ein Zug des Agenten",
    );
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    container.remove();
    vi.unstubAllGlobals();
  }
});
