// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import { getItemVersion } from "../../api/content/itemsApi";
import i18n from "../../i18n";
import ItemNameProvider from "./ItemNameProvider";
import ItemReferenceName from "./ItemReferenceName";

vi.mock("../../api/content/itemsApi", () => ({ getItemVersion: vi.fn() }));
vi.mock("../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "fictional-project" }) }));
vi.mock("../../session/sessionContext", () => ({
  useSession: () => ({ session: { status: "signedIn", session: { csrfToken: "fictional-session" } } }),
}));

// Spec: S8, IM-RULES P-E: changing language rereads a pinned item's name in that language.
it("replaces a cached English name when the language changes without changing session or project", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const host = document.createElement("div");
  const root = createRoot(host);
  vi.mocked(getItemVersion).mockImplementation(() =>
    Promise.resolve({
      reference: "fictional@version",
      itemId: "fictional",
      kind: "workflow",
      name: i18n.resolvedLanguage === "de" ? "Den Eintrag vorbereiten" : "Prepare the entry",
      text: "",
      textIsTurtle: false,
      definition: null,
      markdown: null,
    }),
  );
  try {
    await i18n.changeLanguage("en");
    await act(async () => {
      root.render(
        createElement(
          ItemNameProvider,
          null,
          createElement(ItemReferenceName, {
            reference: "fictional@version",
            link: false,
            showVersion: false,
            fallback: "Loading",
          }),
        ),
      );
      await Promise.resolve();
    });
    expect(host.textContent).toBe("Prepare the entry");
    await act(async () => {
      await i18n.changeLanguage("de");
    });
    expect(host.textContent).toBe("Den Eintrag vorbereiten");
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    await i18n.changeLanguage("en");
    vi.unstubAllGlobals();
  }
});
