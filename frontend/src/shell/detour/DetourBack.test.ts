// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { HOME_PATH } from "../../shared/routing/appPaths";
import { pressInEditor } from "../../ui/content/source/monaco/editorInput.test.fixture";
import DetourBack from "./DetourBack";
import { asDetour } from "./detourRoutes";

const workspace = vi.hoisted(() => ({ isActive: true, back: vi.fn() }));
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../workspace", () => ({ useWorkspace: () => workspace }));

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  workspace.back.mockClear();
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  const router = createMemoryRouter(
    [{ path: "/connectors/pair", element: createElement(DetourBack), handle: asDetour({}) }],
    { initialEntries: ["/connectors/pair"] },
  );
  await act(async () => {
    root.render(createElement(RouterProvider, { router }));
    await Promise.resolve();
  });
});

afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
});

it("takes the workspace's one step back by its control and by Escape, the browser's Back step (F87, TR-A1-03)", async () => {
  await act(async () => {
    container.querySelector("button")?.click();
    await Promise.resolve();
  });
  await act(async () => {
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(workspace.back.mock.calls).toEqual([[HOME_PATH], [HOME_PATH]]);
});

// Spec: F87: Escape goes back in the tab worked in, but belongs to what is typed in, the source editor too (#356).
it("leaves Escape to the source editor", async () => {
  await act(async () => {
    pressInEditor("Escape");
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(workspace.back).not.toHaveBeenCalled();
});
