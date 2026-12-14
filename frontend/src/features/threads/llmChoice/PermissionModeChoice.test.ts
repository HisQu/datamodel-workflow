// @vitest-environment happy-dom
import { createInstance } from "i18next";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { I18nextProvider } from "react-i18next";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { OfferedPermissionMode, PermissionModeKind } from "../../../api/threads/routeOptions";
import { ENGLISH } from "../../../i18n/localeResources";
import PermissionModeChoice from "./PermissionModeChoice";
import { draftWithDefault, startRoutesOf } from "./startRouteDraft";

const AGENT = { kind: "agent", agent_id: "fictional-agent", model_id: null } as const;
const ASK_FIRST: OfferedPermissionMode = { kind: "standard", displayName: "Manual", description: "Always ask before making changes" };
const AUTO: OfferedPermissionMode = { kind: "auto_review", displayName: "Auto", description: "Fictional agent handles permission decisions" };
const FULL: OfferedPermissionMode = { kind: "full_access", displayName: "Bypass permissions", description: "Accepts all permissions" };

afterEach(() => { vi.unstubAllGlobals(); });

async function rendered(selected: PermissionModeKind, offered: readonly OfferedPermissionMode[] | null | undefined, onChoose = vi.fn()) {
  const i18n = createInstance();
  await i18n.init({ lng: "en", resources: { en: { translation: ENGLISH } }, interpolation: { escapeValue: false } });
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  await act(async () => {
    root.render(createElement(I18nextProvider, { i18n }, createElement(PermissionModeChoice, { selected, offered, pc: "Fictional laptop", mayChoose: true, onChoose, busy: false, error: null })));
    await Promise.resolve();
  });
  const button = (text: string) => [...container.querySelectorAll("button")].find((each) => each.textContent === text);
  return { container, button, onChoose, unmount: () => { act(() => { root.unmount(); }); } };
}

describe("the Run's permission mode (connector.md TA-3)", () => {
  // Spec: Johannes, 2 Dec 17:22, "run picks that ceiling but auto is standard": Auto unless the start chooses otherwise.
  it("starts a Run on Auto and sends the mode the start chose", () => {
    const draft = draftWithDefault(null, { connectorId: "pc-a", route: AGENT });
    expect(startRoutesOf(draft).permission_mode).toBe("auto_review");
    expect(startRoutesOf({ ...draft, permissionMode: "standard" }).permission_mode).toBe("standard");
    // Another LLM keeps the Run's choice.
    expect(draftWithDefault({ ...draft, permissionMode: "standard" }, { connectorId: "pc-b", route: AGENT }).permissionMode).toBe("standard");
  });

  // Spec: "we can'T restrictit artificially": the ceiling is what the agent offers on the PC, and only that.
  it("offers what the agent offers on the PC and nothing it withholds, in the agent's own words", async () => {
    const view = await rendered("auto_review", [ASK_FIRST, AUTO]);
    try {
      expect(view.button("Auto")?.getAttribute("aria-pressed")).toBe("true");
      expect(view.button("Ask first")?.disabled).toBe(false);
      expect(view.button("Full access")?.disabled).toBe(true);
      await act(async () => { view.button("Ask first")?.click(); await Promise.resolve(); });
      expect(view.onChoose).toHaveBeenCalledWith("standard");
      expect(view.container.textContent).toContain("Manual: Always ask before making changes");
      // Sol round 1, F7: why a choice is withheld is said in the text, which a keyboard reaches, not only on hover.
      expect(view.container.textContent).toContain("Its agent doesn't offer this on this PC: Full access.");
    } finally {
      view.unmount();
    }
  });

  // Spec: TA-3: beside the mode that never asks, the agent's own description is its warning.
  it("shows the agent's own warning while Full access is chosen", async () => {
    const view = await rendered("full_access", [ASK_FIRST, AUTO, FULL]);
    try {
      expect(view.container.textContent).toContain("Accepts all permissions");
    } finally {
      view.unmount();
    }
  });

  // Spec: the shape note's compatibility table (orchestrator's OK, 3 Dec): connectors 0.1.14 and 0.1.15 run their own
  // mode, so the choice is greyed and says to update; what isn't known yet is left open.
  it("greys the choice and asks for an update where the PC's connector can't apply it, and leaves it open while unknown", async () => {
    const old = await rendered("auto_review", null);
    try {
      expect(["Ask first", "Auto", "Full access"].map((text) => old.button(text)?.disabled)).toEqual([true, true, true]);
      expect(old.container.textContent).toContain("Update the DMW Connector on Fictional laptop");
    } finally {
      old.unmount();
    }
    const unknown = await rendered("auto_review", []);
    try {
      expect(["Ask first", "Auto", "Full access"].map((text) => unknown.button(text)?.disabled)).toEqual([false, false, false]);
    } finally {
      unknown.unmount();
    }
  });
});
