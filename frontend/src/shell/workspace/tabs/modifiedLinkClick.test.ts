// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import { modifiedLinkClick } from "./modifiedLinkClick";

it("opens an app link in a new tab on Ctrl, Cmd or middle click, beside on Alt, and leaves a plain click to the link (F90 Q2)", async () => {
  const open = vi.fn();
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  const handler = modifiedLinkClick(open);
  await act(async () => {
    root.render(
      createElement(
        "div",
        { onClickCapture: handler, onAuxClickCapture: handler },
        createElement("a", { href: "/documents/d-1@v1?x=1#2" }, "Letter"),
      ),
    );
    await Promise.resolve();
  });
  const link = host.querySelector("a");
  const click = (type: "click" | "auxclick", init: MouseEventInit) => {
    const event = new MouseEvent(type, { bubbles: true, cancelable: true, ...init });
    link?.dispatchEvent(event);
    return event.defaultPrevented;
  };
  expect(click("click", { button: 0, ctrlKey: true })).toBe(true);
  expect(click("click", { button: 0, metaKey: true })).toBe(true);
  expect(click("auxclick", { button: 1 })).toBe(true);
  expect(click("click", { button: 0, altKey: true })).toBe(true);
  link?.addEventListener(
    "click",
    (event) => {
      event.preventDefault();
    },
    { once: true },
  );
  click("click", { button: 0 });
  expect(open.mock.calls).toEqual([
    ["/documents/d-1@v1?x=1#2", "newTab"],
    ["/documents/d-1@v1?x=1#2", "newTab"],
    ["/documents/d-1@v1?x=1#2", "newTab"],
    ["/documents/d-1@v1?x=1#2", "beside"],
  ]);
  act(() => {
    root.unmount();
  });
  host.remove();
});
