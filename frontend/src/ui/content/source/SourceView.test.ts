// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import SourceView from "./SourceView";

// Counts imports of the editor module: SourceView loads it lazily.
const monaco = vi.hoisted(() => ({ loads: 0 }));
vi.mock("./monaco/MonacoSource", () => {
  monaco.loads += 1;
  return {
    default: ({ label }: { label: string }) => createElement("div", { "data-testid": "editor", "aria-label": label }),
  };
});

let container: HTMLDivElement;
let root: Root;
const act0 = (action: () => void) =>
  act(async () => {
    await Promise.resolve();
    action();
  });
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act0(() => {
    root.unmount();
  });
  container.remove();
});

describe("SourceView", () => {
  it("shows inline text without loading the editor until the full view opens", async () => {
    await act0(() => {
      root.render(createElement(SourceView, { label: "Fictional file", language: "json", value: '{"a": 1}' }));
    });
    expect(container.querySelector("pre")?.textContent).toBe('{"a": 1}');
    expect(monaco.loads).toBe(0);
    const openFull = [...container.querySelectorAll("button")].find(
      (button) => button.textContent === i18n.t("common.source.openFull"),
    );
    await act0(() => {
      openFull?.click();
    });
    await vi.waitFor(() => {
      expect(document.querySelector('[data-testid="editor"]')).not.toBeNull();
    });
    expect(monaco.loads).toBe(1);
  });
});
