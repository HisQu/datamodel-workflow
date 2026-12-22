// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import { refused } from "../../api/access/decisionFixtures";
import type { AccessRemedy, Decision } from "../../api/access/decisions";
import i18n from "../../i18n";
import { RefusalRemedyContext } from "../feedback/refusalRemedy";
import SegmentedControl, { type SegmentOption } from "./SegmentedControl";

// Spec: IM-RULES "hints are subtle, on hover or focus, the same everywhere" and H-22 (28 Oct): an option's hint
// shows on keyboard focus too, in the app's one tooltip; a native title shows on hover only (Sol r1 S2 on the
// Data model page's term kinds).
it("shows an option's hint when it gets keyboard focus, in the shared tooltip", async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const container = document.createElement("div");
  document.body.append(container);
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(
        createElement(SegmentedControl<string>, {
          label: "Kind of entity",
          selected: "classes",
          onSelect: vi.fn(),
          options: [
            { key: "classes", label: "Classes" },
            { key: "data", label: "Data properties", title: "Values a thing has, such as a date or a name" },
          ],
        }),
      );
      await Promise.resolve();
    });
    const data = [...container.querySelectorAll("button")].find((button) => button.textContent === "Data properties");
    await act(async () => {
      data?.focus();
      await Promise.resolve();
    });
    expect(document.querySelector(".app-anchored-tooltip")?.textContent).toBe(
      "Values a thing has, such as a date or a name",
    );
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    container.remove();
  }
});

// Spec: image check of 14 Dec on the Run's permission choice: an option chosen while its hint shows says what it does
// under the control instead, so the hint, which the option no longer has, goes and covers nothing.
it("takes an option's hint away once the option no longer has one", async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const container = document.createElement("div");
  document.body.append(container);
  const root = createRoot(container);
  const render = (selected: string) => {
    root.render(
      createElement(SegmentedControl<string>, {
        label: "Permissions",
        selected,
        onSelect: vi.fn(),
        options: [
          { key: "ask", label: "Ask first", ...(selected === "ask" ? {} : { title: "Asks before it acts" }) },
          {
            key: "auto",
            label: "Auto",
            ...(selected === "auto" ? {} : { title: "Asks only for what it judges unsafe" }),
          },
        ],
      }),
    );
  };
  try {
    await act(async () => {
      render("ask");
      await Promise.resolve();
    });
    const auto = [...container.querySelectorAll("button")].find((button) => button.textContent === "Auto");
    await act(async () => {
      auto?.focus();
      await Promise.resolve();
    });
    expect(document.querySelector(".app-anchored-tooltip")?.textContent).toBe("Asks only for what it judges unsafe");
    await act(async () => {
      render("auto");
      await Promise.resolve();
    });
    expect(document.querySelector(".app-anchored-tooltip")).toBeNull();
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    container.remove();
  }
});

const PROPOSE: AccessRemedy = {
  needs: "propose",
  holders: [{ name: "Contributors", system: "contributors" }],
  deciders: ["Ada Fiktiva"],
  canRequest: true,
};

/** A double of the working app's ways on from a refusal (`WorkingAppRemedies`): one action naming what it asks for. */
const askDouble = (decision: Decision) =>
  createElement("button", { type: "button" }, `Ask (fictional) in ${decision.projectId ?? "the installation"}`);

/** The control, in a router as in the app (a refusal's ways on are links), with its options' `onSelect`. */
async function rendered(options: readonly SegmentOption<string>[], onSelect = vi.fn()) {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const container = document.createElement("div");
  document.body.append(container);
  const root = createRoot(container);
  await act(async () => {
    root.render(
      createElement(
        RefusalRemedyContext.Provider,
        { value: askDouble },
        createElement(
          MemoryRouter,
          null,
          createElement(SegmentedControl<string>, { label: "Where from", selected: "local", onSelect, options }),
        ),
      ),
    );
    await Promise.resolve();
  });
  const option = (label: string) => {
    const found = [...container.querySelectorAll("button")].find((button) => button.textContent === label);
    if (found === undefined) throw new Error(`no option ${label}`);
    return found;
  };
  const press = async (label: string) => {
    await act(async () => {
      option(label).click();
      await Promise.resolve();
    });
  };
  const focus = async (label: string) => {
    await act(async () => {
      option(label).focus();
      await Promise.resolve();
    });
  };
  const tooltip = () => document.querySelector(".app-anchored-tooltip")?.textContent ?? null;
  const done = async () => {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    container.remove();
  };
  return { container, option, press, focus, tooltip, done };
}

// Spec: P-B, P-C and C-B27: a refused option says why on keyboard focus, as every unavailable control does (AppButton's
// `requires`), and stays a segment of its control; choosing it does nothing.
it("keeps a refused option focusable in its control, says why on focus, and doesn't choose it", async () => {
  const onSelect = vi.fn();
  const view = await rendered(
    [
      { key: "local", label: "Local" },
      { key: "cloud", label: "Cloud", requires: { ...refused(), concern: "prerequisite" } },
    ],
    onSelect,
  );
  try {
    const cloud = view.option("Cloud");
    expect(cloud.disabled).toBe(false);
    expect(cloud.getAttribute("aria-disabled")).toBe("true");
    expect(cloud.getAttribute("aria-pressed")).toBe("false");
    expect(cloud.className).toBe(view.option("Local").className.replace(" app-nav-item-active", ""));
    await view.focus("Cloud");
    expect(view.tooltip()).not.toBeNull();
    expect(document.getElementById(cloud.getAttribute("aria-describedby") ?? "")?.textContent).toBe(view.tooltip());
    await view.press("Cloud");
    expect(onSelect).not.toHaveBeenCalled();
  } finally {
    await view.done();
  }
});

// Spec: GS-8 (one refusal shape, one shared screen component) and C-B27 on touch: an option refused for a permission
// one lacks says what it needs on focus, and a press, by touch too, opens the refusal with its way to ask.
it("opens the refusal with its way to ask when an option refused for a missing permission is pressed", async () => {
  const onSelect = vi.fn();
  const view = await rendered(
    [
      { key: "local", label: "Local" },
      { key: "cloud", label: "Cloud", title: "From a Git repository", requires: refused(PROPOSE, "fictional-project") },
    ],
    onSelect,
  );
  try {
    await view.focus("Cloud");
    expect(view.tooltip()).toMatch(/propose/i);
    await view.press("Cloud");
    expect(view.option("Cloud").getAttribute("aria-expanded")).toBe("true");
    expect(view.container.textContent).toContain("Ada Fiktiva");
    // The refusal's own way on, from the working app, is offered for the decision the option was refused by.
    expect(view.option("Ask (fictional) in fictional-project")).toBeDefined();
    expect(onSelect).not.toHaveBeenCalled();
  } finally {
    await view.done();
  }
});

// Spec: P-B: a disabled option given a reason says it on focus (the Run's withheld permission modes); one given none
// stays natively disabled, as before.
it("says a disabled option's title on focus, and leaves one without a title natively disabled", async () => {
  const view = await rendered([
    { key: "local", label: "Local" },
    { key: "full", label: "Full access", title: "This PC doesn't offer it", disabled: true },
    { key: "busy", label: "Busy", disabled: true },
  ]);
  try {
    expect(view.option("Full access").disabled).toBe(false);
    await view.focus("Full access");
    expect(view.tooltip()).toBe("This PC doesn't offer it");
    expect(view.option("Busy").disabled).toBe(true);
  } finally {
    await view.done();
  }
});
