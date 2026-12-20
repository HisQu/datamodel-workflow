// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../i18n";
import ConnectionIndicator from "./ConnectionIndicator";

vi.mock("./useServerConnection", () => ({
  useServerConnection: () => ({ connection: { status: "unreachable" }, checkNow: vi.fn() }),
}));

let host: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  await act(async () => {
    root.render(createElement(ConnectionIndicator));
    await Promise.resolve();
  });
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
  vi.unstubAllGlobals();
});

it("explains the status to screen readers, and on hover and focus in a tooltip", async () => {
  const button = host.querySelector("button");
  if (button === null) throw new Error("Missing button");
  const explanation = i18n.t("connection.explanation.unreachable");
  expect(document.getElementById(button.getAttribute("aria-describedby") ?? "")?.textContent).toBe(explanation);
  const tooltip = () => document.body.querySelector(".app-anchored-tooltip")?.textContent ?? null;
  expect(tooltip()).toBeNull();
  await act(async () => {
    button.focus();
    await Promise.resolve();
  });
  expect(tooltip()).toBe(`${i18n.t("connection.status.unreachable")}${explanation}`);
  await act(async () => {
    button.blur();
    button.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
    await Promise.resolve();
  });
  expect(tooltip()).not.toBeNull();
});
