import { expect, test, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  config: vi.fn(),
  worker: vi.fn(function () { return { local: true }; }),
}));

vi.mock("@monaco-editor/react", () => ({ loader: { config: mocks.config } }));
vi.mock("monaco-editor/editor/editor.api.js", () => ({ editor: {} }));
vi.mock("monaco-editor/editor/editor.worker.js?worker", () => ({ default: mocks.worker }));

import * as monaco from "monaco-editor/editor/editor.api.js";
import { configureLocalMonaco } from "./editorConfig";

test("Monaco is configured once with the installed ESM editor and local worker", () => {
  configureLocalMonaco();
  configureLocalMonaco();
  expect(mocks.config).toHaveBeenCalledExactlyOnceWith({ monaco });
  expect(globalThis.MonacoEnvironment?.getWorker?.("editor", "ttl")).toEqual({ local: true });
  expect(mocks.worker).toHaveBeenCalledOnce();
});
