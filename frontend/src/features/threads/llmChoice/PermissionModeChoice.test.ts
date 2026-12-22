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
const ASK_FIRST: OfferedPermissionMode = {
  kind: "standard",
  displayName: "Manual",
  description: "Always ask before making changes",
};
const AUTO: OfferedPermissionMode = {
  kind: "auto_review",
  displayName: "Auto",
  description: "Fictional agent handles permission decisions",
};
const FULL: OfferedPermissionMode = {
  kind: "full_access",
  displayName: "Bypass permissions",
  description: "Accepts all permissions",
};

afterEach(() => {
  vi.unstubAllGlobals();
});

async function rendered(
  selected: PermissionModeKind,
  offered: readonly OfferedPermissionMode[] | null | undefined,
  onChoose = vi.fn(),
  startSaysChosenWithheld = false,
) {
  const i18n = createInstance();
  await i18n.init({ lng: "en", resources: { en: { translation: ENGLISH } }, interpolation: { escapeValue: false } });
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  await act(async () => {
    root.render(
      createElement(
        I18nextProvider,
        { i18n },
        createElement(PermissionModeChoice, {
          selected,
          offered,
          pc: "Fictional laptop",
          mayChoose: true,
          onChoose,
          busy: false,
          error: null,
          startSaysChosenWithheld,
        }),
      ),
    );
    await Promise.resolve();
  });
  const button = (text: string) => [...container.querySelectorAll("button")].find((each) => each.textContent === text);
  return {
    container,
    button,
    onChoose,
    unmount: () => {
      act(() => {
        root.unmount();
      });
    },
  };
}

describe("the Run's permission mode (connector.md TA-3)", () => {
  // Spec: Johannes, 2 Dec 17:22, "run picks that ceiling but auto is standard": Auto unless the start chooses otherwise.
  it("starts a Run on Auto and sends the mode the start chose", () => {
    const draft = draftWithDefault(null, { connectorId: "pc-a", route: AGENT });
    expect(startRoutesOf(draft).permission_mode).toBe("auto_review");
    expect(startRoutesOf({ ...draft, permissionMode: "standard" }).permission_mode).toBe("standard");
    // Another LLM keeps the Run's choice.
    expect(
      draftWithDefault({ ...draft, permissionMode: "standard" }, { connectorId: "pc-b", route: AGENT }).permissionMode,
    ).toBe("standard");
  });

  // Spec: "we can'T restrictit artificially": the ceiling is what the agent offers on the PC, and only that.
  it("offers what the agent offers on the PC, and says why the rest is withheld and what to do", async () => {
    const view = await rendered("auto_review", [ASK_FIRST, AUTO]);
    try {
      expect(view.button("Auto")?.getAttribute("aria-pressed")).toBe("true");
      expect(view.button("Ask first")?.disabled).toBe(false);
      expect(unavailable(view.button("Full access"))).toBe(true);
      await act(async () => {
        view.button("Ask first")?.click();
        await Promise.resolve();
      });
      expect(view.onChoose).toHaveBeenCalledWith("standard");
      // Sol round 1, F7, and the image check of 14 Dec: the reason and the next step are in the text, which a keyboard
      // reaches, not only on hover over a disabled choice.
      expect(view.container.textContent).toContain(
        "Not offered by the agent on Fictional laptop: Full access. Another LLM's agent may offer it, or whoever manages the PC can allow it in the agent's settings.",
      );
    } finally {
      view.unmount();
    }
  });

  // Spec: image check of 14 Dec: the chosen mode explains itself in one sentence, in the person's language, so the
  // default says what it lets the agent do; Full access's sentence is its warning.
  it("says in one sentence what the chosen mode lets the agent do", async () => {
    const auto = await rendered("auto_review", [ASK_FIRST, AUTO, FULL]);
    try {
      expect(auto.container.textContent).toContain(
        "The agent asks only before actions it judges unsafe. This is the default.",
      );
    } finally {
      auto.unmount();
    }
    const full = await rendered("full_access", [ASK_FIRST, AUTO, FULL]);
    try {
      expect(full.container.textContent).toContain(
        "The agent acts without asking and can reach the internet and any file on the PC.",
      );
      // The agent's own English words are not the UI's.
      expect(full.container.textContent).not.toContain("Accepts all permissions");
    } finally {
      full.unmount();
    }
  });

  // Spec: image check of 14 Dec: a Run whose saved choice the PC's agent doesn't offer must not look as if it had it,
  // and the re-check: what to do names the modes that can be chosen, so nobody picks another withheld one.
  it("shows no mode as chosen when the chosen one is withheld, and names the ones that can be chosen", async () => {
    const view = await rendered("full_access", [ASK_FIRST, AUTO]);
    try {
      expect(
        ["Ask first", "Auto", "Full access"].map((text) => view.button(text)?.getAttribute("aria-pressed")),
      ).toEqual(["false", "false", "false"]);
      expect(view.container.textContent).toContain(
        "Full access is chosen, but the agent on Fictional laptop does not offer it. Choose Ask first or Auto, or another LLM whose agent offers Full access.",
      );
      expect(view.container.textContent).not.toContain("The agent acts without asking");
    } finally {
      view.unmount();
    }
    // The re-check of 14 Dec: on the start form it is said once, as why Start is not offered.
    const start = await rendered("full_access", [ASK_FIRST, AUTO], vi.fn(), true);
    try {
      expect(start.container.textContent).not.toContain("is chosen");
    } finally {
      start.unmount();
    }
  });

  // Spec: the shape note's compatibility table (orchestrator's OK, 3 Dec): connectors 0.1.14 and 0.1.15 run their own
  // mode, so the choice is greyed and says to update; what isn't known yet is left open.
  it("greys the choice and asks for an update where the PC's connector can't apply it, and leaves it open while unknown", async () => {
    const old = await rendered("auto_review", null);
    try {
      expect(["Ask first", "Auto", "Full access"].map((text) => unavailable(old.button(text)))).toEqual([
        true,
        true,
        true,
      ]);
      expect(old.container.textContent).toContain("Update the DMW Connector on Fictional laptop");
    } finally {
      old.unmount();
    }
    const unknown = await rendered("auto_review", []);
    try {
      expect(["Ask first", "Auto", "Full access"].map((text) => unknown.button(text)?.disabled)).toEqual([
        false,
        false,
        false,
      ]);
    } finally {
      unknown.unmount();
    }
  });
});

/** Whether an option can't be chosen: natively disabled, or focusable and saying why (C-B27, `UnavailableButton`). */
function unavailable(button: HTMLButtonElement | undefined): boolean {
  return button?.disabled === true || button?.getAttribute("aria-disabled") === "true";
}
