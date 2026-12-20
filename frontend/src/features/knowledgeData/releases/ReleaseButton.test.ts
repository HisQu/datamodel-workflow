// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import type { Decision } from "../../../api/access/decisions";
import { UiErrorException } from "../../../errors/uiError";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import ReleaseButton from "./ReleaseButton";
import { RELEASE_RECHECK_MILLISECONDS, releaseBlocker, type ReleaseBlocker } from "./releaseContext";

const fixture = vi.hoisted(
  (): {
    blocker: ReleaseBlocker | null;
    blockerRead: number;
    decision: Decision | null;
    deciding: (() => Promise<Decision | null>) | null;
  } => ({ blocker: null, blockerRead: 0, decision: null, deciding: null }),
);
vi.mock("./releaseContext", async (original) => ({
  ...(await original()),
  loadReleaseBlocker: () => {
    fixture.blockerRead += 1;
    return Promise.resolve(fixture.blocker);
  },
}));
vi.mock("./releaseStart", () => ({
  loadReleaseStartDecision: () => fixture.deciding?.() ?? Promise.resolve(fixture.decision),
}));
vi.mock("../../../api/access/accessRequestsApi", () => ({ listOwnRequests: vi.fn(() => Promise.resolve([])) }));

it("knows a release needs a data model and an accepted result", () => {
  // Spec: the server takes a release request only with a data model version and at least one
  // accepted result (`ReleaseRequestValue`, members min_length=1).
  expect(releaseBlocker(0, 3)).toBe("noDataModel");
  expect(releaseBlocker(2, 0)).toBe("noAccepted");
  expect(releaseBlocker(2, 3)).toBeNull();
});

it("says on the Data model page why a release cannot start, instead of opening a preparation with only Cancel", async () => {
  // Spec: the orchestrator, 16 Nov: in a project with nothing to release, the preparation offered
  // only Cancel or the generic New run; say on the Data model page why a release cannot start.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  fixture.decision = { refusal: null, concern: null, remedy: null, projectId: "fictional-project" };
  for (const [language, blocker] of [
    ["en", "noAccepted"],
    ["de", "noDataModel"],
    ["en", null],
  ] as const) {
    await i18n.changeLanguage(language);
    fixture.blocker = blocker;
    const host = document.createElement("div");
    const root = createRoot(host);
    try {
      await act(async () => {
        root.render(
          withWorkspace(
            createElement(MemoryRouter, null, createElement(ReleaseButton, { projectId: "fictional-project" })),
          ),
        );
        await new Promise((resolve) => setTimeout(resolve, 0));
      });
      const button = host.querySelector("button");
      if (blocker === null) {
        expect(button?.getAttribute("aria-disabled")).toBeNull();
        expect(host.textContent).not.toContain(i18n.t("data.release.blocked.noAccepted"));
      } else {
        expect(button?.getAttribute("aria-disabled")).toBe("true");
        expect(host.textContent).toContain(i18n.t(`data.release.blocked.${blocker}`));
      }
    } finally {
      await act(async () => {
        root.unmount();
        await Promise.resolve();
      });
    }
  }
  await i18n.changeLanguage("en");
});

it("becomes available once a result is accepted elsewhere, without reopening the page", async () => {
  // Spec: Sol r7: with the Data model page open and nothing accepted, accepting the first result
  // in another pane left the button unavailable until the page was opened again.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
  fixture.blocker = "noAccepted";
  fixture.decision = { refusal: null, concern: null, remedy: null, projectId: "fictional-project" };
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    await act(async () => {
      root.render(
        withWorkspace(
          createElement(MemoryRouter, null, createElement(ReleaseButton, { projectId: "fictional-project" })),
        ),
      );
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(host.querySelector("button")?.getAttribute("aria-disabled")).toBe("true");
    fixture.blocker = null;
    await act(async () => {
      vi.advanceTimersByTime(RELEASE_RECHECK_MILLISECONDS);
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(host.querySelector("button")?.getAttribute("aria-disabled")).toBeNull();
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    vi.useRealTimers();
  }
});

it("reads the start's decision on the release and shows a person who may not release what they need, on hover and on a press", async () => {
  // Spec: the orchestrator's walk on ba58c3c7c, fault 2: the button showed Konrad a lock and nothing else, while
  // the Run start said exactly what Konrad needs. It reads the same server decision as the start (`start-decision`)
  // and shows it as the start does: what is needed, the groups that have it and who can add it.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  fixture.decision = {
    refusal: "missing_permission",
    concern: "viewer",
    remedy: {
      needs: "release",
      holders: [{ name: "Administrators", system: null }],
      deciders: ["Bruno Beispiel"],
      canRequest: false,
    },
    projectId: "fictional-project",
  };
  fixture.blocker = "noAccepted";
  fixture.blockerRead = 0;
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  try {
    await act(async () => {
      root.render(
        withWorkspace(
          createElement(MemoryRouter, null, createElement(ReleaseButton, { projectId: "fictional-project" })),
        ),
      );
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    const button = host.querySelector("button");
    expect(button?.getAttribute("aria-disabled")).toBe("true");
    expect(fixture.blockerRead).toBe(0);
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
    expect(host.textContent).toContain("Bruno Beispiel can add you.");
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    host.remove();
  }
});

it("stays unavailable, saying so, while the decision is read, and opens once it allows the release", async () => {
  // Spec: Sol's round on 2912df2bd, P2 2: the button was available while its decision was unknown; checking is a state
  // of its own, unavailable with a reason.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  let decide: (decision: Decision) => void = () => undefined;
  fixture.deciding = () =>
    new Promise((resolve) => {
      decide = resolve;
    });
  fixture.blocker = null;
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  try {
    await act(async () => {
      root.render(
        withWorkspace(
          createElement(MemoryRouter, null, createElement(ReleaseButton, { projectId: "fictional-project" })),
        ),
      );
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    const checking = host.querySelector("button");
    expect(checking?.getAttribute("aria-disabled")).toBe("true");
    await act(async () => {
      checking?.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
      await Promise.resolve();
    });
    expect(document.querySelector(".app-anchored-tooltip")?.textContent).toBe(i18n.t("data.release.checking"));
    await act(async () => {
      decide({ refusal: null, concern: null, remedy: null, projectId: "fictional-project" });
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(host.querySelector("button")?.getAttribute("aria-disabled")).toBeNull();
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    host.remove();
    fixture.deciding = null;
  }
});

it("stays unavailable where the decision couldn't be read, and reads it again on Try again", async () => {
  // Spec: Sol's round on 2912df2bd, P2 2: a failed read swallowed its error and left the button available; failing is a
  // state of its own, unavailable with a reason, with a way to read the decision again.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  fixture.deciding = () => Promise.reject(new UiErrorException({ kind: "serverUnreachable" }));
  fixture.blocker = null;
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  try {
    await act(async () => {
      root.render(
        withWorkspace(
          createElement(MemoryRouter, null, createElement(ReleaseButton, { projectId: "fictional-project" })),
        ),
      );
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    const shown = host.querySelectorAll("button");
    const release = shown[0];
    const retry = shown[1];
    expect(release?.getAttribute("aria-disabled")).toBe("true");
    await act(async () => {
      release?.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
      await Promise.resolve();
    });
    expect(document.querySelector(".app-anchored-tooltip")?.textContent).toBe(i18n.t("data.release.checkFailed"));
    expect(retry?.textContent).toBe(i18n.t("errors.retry"));
    fixture.deciding = null;
    fixture.decision = { refusal: null, concern: null, remedy: null, projectId: "fictional-project" };
    await act(async () => {
      retry?.click();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    const buttons = host.querySelectorAll("button");
    expect(buttons).toHaveLength(1);
    expect(buttons[0]?.getAttribute("aria-disabled")).toBeNull();
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    host.remove();
    fixture.deciding = null;
  }
});
