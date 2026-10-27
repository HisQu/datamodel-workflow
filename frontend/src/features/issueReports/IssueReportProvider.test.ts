// @vitest-environment happy-dom
import { act, createElement, Fragment } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import ErrorNotice from "../../errors/ErrorNotice";
import type { UiError } from "../../errors/uiError";
import i18n from "../../i18n";
import HelpMenu from "../help/HelpMenu";
import IssueReportProvider from "./IssueReportProvider";

const FAILED_REQUEST: UiError = {
  kind: "problem",
  problem: { type: "urn:dmw:error:not_found", title: "", status: 404, detail: "", instance: "/", code: "not_found", requestId: "01fictional-request", details: {} },
};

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
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
});

/** The working app's part that matters here: the help menu and a failed request's error box. */
const render = (withProvider: boolean) =>
  act(async () => {
    await Promise.resolve();
    const page = createElement(Fragment, null, createElement(HelpMenu), createElement(ErrorNotice, { error: FAILED_REQUEST }));
    const element = withProvider ? createElement(IssueReportProvider, null, page) : page;
    root.render(createElement(RouterProvider, { router: createMemoryRouter([{ path: "/", element }]) }));
  });
const click = (element: Element | undefined) => act(async () => { await Promise.resolve(); (element as HTMLElement | undefined)?.click(); });
const byText = (selector: string, text: string) => [...document.querySelectorAll(selector)].find((element) => element.textContent === text);
const dialog = () => document.querySelector('[role="dialog"]');
const description = () => dialog()?.querySelector("textarea")?.value;

describe("Report a problem (F13)", () => {
  it("is offered in the help menu and opens an empty report", async () => {
    await render(true);
    await click(document.querySelector('[aria-haspopup="menu"]') ?? undefined);
    await click(byText('[role="menuitem"]', "Report a problem…"));
    expect(dialog()?.textContent).toContain("Report a problem");
    expect(description()).toBe("");
  });

  it("opens from an error's reference with the reference filled in", async () => {
    await render(true);
    await click(byText("button", "Report this problem"));
    expect(description()).toContain("01fictional-request");
  });

  it("asks to quote the reference where no report can be sent", async () => {
    await render(false);
    expect(byText("button", "Report this problem")).toBeUndefined();
    expect(container.textContent).toContain("quote the reference 01fictional-request");
  });
});
