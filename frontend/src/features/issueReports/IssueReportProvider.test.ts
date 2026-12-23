// @vitest-environment happy-dom
import { act, createElement, Fragment } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import ErrorNotice from "../../errors/ErrorNotice";
import type { UiError } from "../../errors/uiError";
import i18n from "../../i18n";
import HelpMenu from "../help/HelpMenu";
import IssueReportPage from "./IssueReportPage";
import IssueReportProvider from "./IssueReportProvider";

const workspaceOpen = vi.hoisted(() => vi.fn());
const paneQuery = vi.hoisted(() => ({ current: new URLSearchParams() }));
// The help menu opens help as Personal preferences say; their defaults will do.
vi.mock("../profile/preferences/userPreferences", async () => {
  const { DEFAULT_USER_PREFERENCES } = await import("../../api/userPreferencesApi");
  return { useUserPreferences: () => ({ preferences: DEFAULT_USER_PREFERENCES }) };
});
vi.mock("../../shell/workspace", () => ({
  useWorkspace: () => ({ open: workspaceOpen }),
  usePaneQuery: () => [paneQuery.current, vi.fn()],
}));

/** A server error, a fault of DMW's own: the kind of error a notice offers for a report (PRV-182). */
const FAILED_REQUEST: UiError = {
  kind: "problem",
  problem: {
    type: "urn:dmw:error:internal_error",
    title: "",
    status: 500,
    detail: "",
    instance: "/",
    code: "internal_error",
    requestId: "01fictional-request",
    details: {},
  },
};

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  workspaceOpen.mockClear();
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
});

/** The working app's part that matters here: the help menu and a failed request's error box. */
const render = (withProvider: boolean) =>
  act(async () => {
    await Promise.resolve();
    const page = createElement(
      Fragment,
      null,
      createElement(HelpMenu),
      createElement(ErrorNotice, { error: FAILED_REQUEST }),
    );
    const element = withProvider ? createElement(IssueReportProvider, null, page) : page;
    root.render(createElement(RouterProvider, { router: createMemoryRouter([{ path: "/", element }]) }));
  });
const click = (element: Element | undefined) =>
  act(async () => {
    await Promise.resolve();
    (element as HTMLElement | undefined)?.click();
  });
const byText = (selector: string, text: string) =>
  [...document.querySelectorAll(selector)].find((element) => element.textContent === text);
describe("Report a problem (F13)", () => {
  it("is offered in the help menu and opens an empty report with the content preference (Johannes, 5 Nov 17:51)", async () => {
    await render(true);
    await click(document.querySelector('[aria-haspopup="menu"]') ?? undefined);
    await click(byText('[role="menuitem"]', "Report a problem…"));
    expect(workspaceOpen).toHaveBeenCalledWith("/report-a-problem", { placement: "content" });
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });

  it("opens from an error's reference with the reference in the route", async () => {
    await render(true);
    await click(byText("button", "Report this problem"));
    expect(workspaceOpen).toHaveBeenCalledWith("/report-a-problem?reference=01fictional-request", {
      placement: "content",
    });
  });

  it("starts the description with the reference the route carries", async () => {
    paneQuery.current = new URLSearchParams({ reference: "01fictional-request" });
    await act(async () => {
      await Promise.resolve();
      root.render(
        createElement(RouterProvider, {
          router: createMemoryRouter([{ path: "/", element: createElement(IssueReportPage) }]),
        }),
      );
    });
    expect(document.querySelector("textarea")?.value).toContain("01fictional-request");
  });

  it("asks to quote the reference where no report can be sent", async () => {
    await render(false);
    expect(byText("button", "Report this problem")).toBeUndefined();
    expect(container.textContent).toContain("quote the reference 01fictional-request");
  });
});
