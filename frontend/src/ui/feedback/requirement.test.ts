// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ALLOWED, refused } from "../../api/access/decisionFixtures";
import type { AccessRemedy, Decision } from "../../api/access/decisions";
import i18n from "../../i18n";
import AppButton from "../buttons/AppButton";
import PageNav from "../navigation/PageNav";
import SegmentedControl from "../navigation/SegmentedControl";

vi.mock("../../api/access/accessRequestsApi", () => ({ listOwnRequests: vi.fn(() => Promise.resolve([])) }));

const REMEDY: AccessRemedy = {
  needs: "release",
  holders: [{ name: "Contributors", system: "contributors" }],
  deciders: ["Ada Fiktiva"],
  canRequest: false,
};
const AFTER_A_STEP: Decision = { refusal: "request_waiting", concern: "prerequisite", remedy: null, projectId: null };
const NOT_HERE: Decision = { refusal: "closed", concern: "state", remedy: null, projectId: null };

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
});

const render = (element: ReturnType<typeof createElement>) =>
  act(async () => {
    root.render(createElement(MemoryRouter, null, element));
    await Promise.resolve();
  });

// Spec: redesign R3-5 and the GS-8 brief: a control takes the served decision; refused about where
// things are (`state`) it isn't shown; about the person or what comes first, it shows disabled with
// why; a missing permission opens BlockedState.
describe("requires", () => {
  it("shows an allowed button as it is, and leaves out one refused for where things are", async () => {
    const onClick = vi.fn();
    await render(
      createElement(
        "div",
        null,
        createElement(AppButton, { requires: ALLOWED, onClick }, "Release…"),
        createElement(AppButton, { requires: NOT_HERE }, "Fork"),
      ),
    );
    const buttons = [...container.querySelectorAll("button")];
    expect(buttons.map((button) => button.textContent)).toEqual(["Release…"]);
    await act(async () => {
      buttons[0]?.click();
      await Promise.resolve();
    });
    expect(onClick).toHaveBeenCalledOnce();
  });

  it("keeps a button refused for what must come first in view, with its reason, and does nothing on a press", async () => {
    const onClick = vi.fn();
    await render(createElement(AppButton, { requires: AFTER_A_STEP, onClick }, "Run"));
    const button = container.querySelector("button");
    expect(button?.getAttribute("aria-disabled")).toBe("true");
    expect(container.textContent).toContain(i18n.t("refusals.request_waiting"));
    await act(async () => {
      button?.click();
      await Promise.resolve();
    });
    expect(onClick).not.toHaveBeenCalled();
  });

  it("locks a button refused for a missing permission, says what it needs on hover, and opens what would open it on a press", async () => {
    // Spec: the orchestrator's walk on ba58c3c7c, fault 2: a lock alone said nothing on hover.
    const onClick = vi.fn();
    await render(createElement(AppButton, { requires: refused(REMEDY, "fictional-project"), onClick }, "Release…"));
    expect(container.textContent).not.toContain("Ada Fiktiva can add you.");
    const button = container.querySelector("button");
    await act(async () => {
      button?.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
      await Promise.resolve();
    });
    expect(document.querySelector(".app-anchored-tooltip")?.textContent).toBe(
      "You need “Make and publish data releases”",
    );
    await act(async () => {
      button?.click();
      await Promise.resolve();
    });
    expect(onClick).not.toHaveBeenCalled();
    expect(container.textContent).toContain("You need “Make and publish data releases”");
    expect(container.textContent).toContain("Ada Fiktiva can add you.");
  });

  it("shows a page one may not open as unavailable with why, and leaves out one refused for where things are", async () => {
    await render(
      createElement(PageNav, {
        label: "Settings",
        pages: [
          { path: "/access", label: "Access" },
          { path: "/history", label: "History", requires: refused({ ...REMEDY, needs: "manage_people" }) },
          { path: "/hidden", label: "Hidden", requires: NOT_HERE },
        ],
      }),
    );
    expect([...container.querySelectorAll("a")].map((link) => link.textContent)).toEqual(["Access"]);
    const history = container.querySelector('[aria-disabled="true"]');
    expect(history?.textContent).toBe("History");
    expect(container.textContent).toContain("You need “Manage people and groups below your highest group”");
    expect(container.textContent).not.toContain("Hidden");
  });

  it("keeps an option one may not choose in view, disabled with why, and leaves out one refused for where things are", async () => {
    const onSelect = vi.fn();
    await render(
      createElement(SegmentedControl<string>, {
        label: "Import from",
        selected: "local",
        onSelect,
        options: [
          { key: "local", label: "This PC" },
          {
            key: "cloud",
            label: "A cloud folder",
            title: "From a shared folder",
            requires: refused({ ...REMEDY, needs: "manage_people" }),
          },
          { key: "hidden", label: "Hidden", requires: NOT_HERE },
        ],
      }),
    );
    const options = [...container.querySelectorAll("button")];
    expect(options.map((option) => option.textContent)).toEqual(["This PC", "A cloud folder"]);
    // C-B27: unavailable but focusable, so its reason reaches keyboard and screen readers, not a title on hover only.
    expect(options[1]?.getAttribute("aria-disabled")).toBe("true");
    expect(document.getElementById(options[1]?.getAttribute("aria-describedby") ?? "")?.textContent).toBe(
      "You need “Manage people and groups below your highest group”",
    );
  });
});
