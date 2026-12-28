// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, createPath } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { DEFAULT_USER_PREFERENCES, type UserPreferences } from "../../api/userPreferencesApi";
import "../../i18n";
import { inNewWindow } from "../../projects/projectContextFixture";
import { activeTab, tabById, tabsOf } from "./tabs/tabLayout";
import TabLayoutView from "./tabs/TabLayoutView";
import { useWorkspaceOwner } from "./useWorkspaceOwner";
import { WorkspaceController } from "./workspaceController";

vi.mock("../../api/threads/threadsApi", () => ({ readThread: vi.fn() }));
vi.mock("./tabs/TabHost", () => ({ default: () => null }));
// No Run runs here; the marks have their own test (runTabMarks.test.ts).
vi.mock("../../features/threads", () => ({ RunTabMark: () => null, useRunTabMarks: () => new Map() }));
const account = vi.hoisted(() => ({ preferences: null as UserPreferences | null }));
vi.mock("../../features/profile", () => ({ useUserPreferences: () => account }));

const STORAGE_KEY = "dmw.workspace.tabs.fictional-closing";
/** Each window opened here, closed after its test: one left open saves its layout into the next test's. */
const openWindows: (() => void)[] = [];

/** A window whose tabs are named by the last letter of their address: `a` opens first, alone. */
function windowWith(...others: readonly string[]) {
  const router = createMemoryRouter([{ path: "*" }], { initialEntries: ["/threads/a"] });
  const controller = new WorkspaceController({ router, isWorkspacePath: () => true }, STORAGE_KEY);
  const detach = controller.attach();
  openWindows.push(detach);
  const idOf = (name: string) =>
    controller.listTabs().find((tab) => tab.name === `/threads/${name}`)?.id ?? `no tab ${name}`;
  const open = (name: string, from: string, placement: "newTab" | "beside" = "newTab") => {
    controller.open(idOf(from), `/threads/${name}`, placement);
  };
  for (const other of others) open(other, "a");
  /** Works in each tab in turn. */
  const work = (...names: readonly string[]) => {
    for (const name of names) controller.selectTab(idOf(name));
  };
  const close = (name: string) => {
    controller.close(idOf(name));
  };
  const shown = () => activeTab(controller.model)?.getName().slice("/threads/".length);
  const address = () => createPath(router.state.location);
  return { router, controller, detach, idOf, open, work, close, shown, address };
}

const settle = () => new Promise((resolve) => setTimeout(resolve, 0));

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
});
afterEach(() => {
  for (const close of openWindows.splice(0)) close();
  vi.unstubAllGlobals();
  localStorage.clear();
});

// Spec: IM-SHELL (2 Dec) and issue #263: closing the tab worked in goes to the last active tab, not to a neighbour.
describe("closing the tab worked in", () => {
  it("shows the tab worked in before it, and the one before that after the next close", () => {
    const { work, close, shown, address } = windowWith("b", "c", "d");
    work("b", "d", "a", "c");
    close("c");
    expect(shown()).toBe("a");
    expect(address()).toBe("/threads/a");
    close("a");
    expect(shown()).toBe("d");
  });

  it("is one step of Back, which opens the closed tab again as the newest", async () => {
    const { router, work, close, shown } = windowWith("b", "c");
    work("a", "c");
    close("c");
    await router.navigate(-1);
    expect(shown()).toBe("c");
    close("c");
    expect(shown()).toBe("a");
  });

  it("goes to the other group when that was worked in before, and each group shows its own newest", () => {
    const { controller, open, work, close, shown, idOf } = windowWith("b", "c");
    open("x", "a", "beside");
    work("a", "x", "c");
    close("c");
    expect(shown()).toBe("x");
    const group = tabById(controller.model, idOf("a"))?.getParent();
    expect(tabsOf(controller.model).filter((tab) => tab.getParent() === group && tab.isSelected())).toEqual([
      tabById(controller.model, idOf("a")),
    ]);
  });

  it("goes to the last active tab when a group's only tab closes, not to the first group", () => {
    const { open, work, close, shown } = windowWith("b");
    open("x", "a", "beside");
    open("y", "x");
    work("a", "y", "x", "b", "y");
    close("y");
    expect(shown()).toBe("b");
    work("x");
    close("x");
    expect(shown()).toBe("b");
  });

  it("on a narrow screen shows the last active tab, whichever group holds it", () => {
    const { controller, open, work, close, shown } = windowWith("b", "c");
    open("x", "a", "beside");
    controller.setNarrow(true);
    work("a", "x", "c");
    close("c");
    expect(shown()).toBe("x");
    expect(controller.model.getMaximizedTabset()?.getSelectedNode()?.getName()).toBe("/threads/x");
  });
});

// Spec: P28 design note, accepted 28 Dec: only closing the tab worked in moves the person.
describe("closing another tab", () => {
  it("keeps the tab worked in, also when the closed one was the other group's shown tab", () => {
    const { open, work, close, shown } = windowWith("b", "c");
    open("x", "a", "beside");
    open("y", "x");
    work("x", "y", "b", "a");
    close("y");
    expect(shown()).toBe("a");
    close("c");
    expect(shown()).toBe("a");
  });

  it("keeps the tab whose menu said Close others, whatever was worked in before", () => {
    const { controller, open, work, shown, idOf } = windowWith("b", "c");
    open("x", "a", "beside");
    work("x", "c");
    controller.closeOthers(idOf("b"));
    expect(shown()).toBe("b");
    expect(controller.listTabs().map(({ name }) => name)).toEqual(["/threads/b", "/threads/x"]);
  });
});

// Spec: issue #263: a preference switches it; the other choice is the layout's own neighbour, here the right one.
it.each([
  ["the last active tab", true, "/threads/a"],
  ["the neighbouring tab", false, "/threads/d"],
])("shows %s where the account says so, from the next close on", (_, closingReturnsToLastTab, expected) => {
  const router = createMemoryRouter([{ path: "*" }], { initialEntries: ["/threads/a"] });
  const browser = { router, isWorkspacePath: () => true };
  let controller: WorkspaceController | undefined;
  function Owner() {
    controller = useWorkspaceOwner(browser, "fictional-closing").controller;
    return null;
  }
  const root = createRoot(document.createElement("div"));
  const draw = (preferences: UserPreferences) => {
    account.preferences = preferences;
    act(() => {
      root.render(createElement(Owner));
    });
  };
  draw(DEFAULT_USER_PREFERENCES);
  const first = controller?.getSnapshot().activeTab ?? "";
  for (const name of ["b", "c", "d"]) controller?.open(first, `/threads/${name}`, "newTab");
  const middle = controller?.listTabs()[2]?.id ?? "";
  controller?.selectTab(first);
  controller?.selectTab(middle);
  draw({ ...DEFAULT_USER_PREFERENCES, closingReturnsToLastTab });
  act(() => {
    controller?.close(middle);
  });
  expect(createPath(router.state.location)).toBe(expected);
  act(() => {
    root.unmount();
  });
});

it("shows a neighbour after a reload, when nothing says what was worked in before", async () => {
  const before = windowWith("b", "c");
  before.work("a", "b");
  before.detach();
  await settle();
  const { close, shown } = windowWith();
  expect(shown()).toBe("a");
  close("a");
  expect(shown()).toBe("b");
});

describe("by the person's own hand, in the strip", () => {
  let host: HTMLDivElement;
  let root: Root;
  afterEach(() => {
    act(() => {
      root.unmount();
    });
    host.remove();
  });

  async function draw(controller: WorkspaceController) {
    host = document.body.appendChild(document.createElement("div"));
    root = createRoot(host);
    await act(async () => {
      root.render(inNewWindow(createElement(TabLayoutView, { controller, tabRoutes: { inProject: [], outside: [] } })));
      await Promise.resolve();
    });
  }
  /** The tab's button. Drawn, a tab is named by its page, so each is found by its id. */
  const button = (id: string) => host.querySelector(`[data-tab-id="${id}"]`)?.closest<HTMLElement>('[role="tab"]');
  /** What a browser sends for a key, a press and a click; then the frame after it. */
  const send = (target: Element | null | undefined, ...events: readonly Event[]) =>
    act(async () => {
      for (const event of events) target?.dispatchEvent(event);
      await new Promise((resolve) => requestAnimationFrame(resolve));
    });
  const pressed = () => [
    new PointerEvent("pointerdown", { bubbles: true, button: 0 }),
    new PointerEvent("pointerup", { bubbles: true, button: 0 }),
    new MouseEvent("click", { bubbles: true, button: 0 }),
  ];
  const ctrlDelete = (repeat = false) =>
    new KeyboardEvent("keydown", { key: "Delete", ctrlKey: true, bubbles: true, repeat });

  // Spec: #263: the tab a press only passes on its way to another in its group was never worked in.
  it("goes back to the tab left by a click into the other group, in one step of Back too", async () => {
    const { controller, router, open, work, idOf } = windowWith();
    open("shown", "a", "beside");
    open("hidden", "shown");
    work("shown", "a");
    const [left, hidden] = [idOf("a"), idOf("hidden")];
    await draw(controller);
    const active = () => controller.getSnapshot().activeTab;
    await send(button(hidden), ...pressed());
    expect(active()).toBe(hidden);
    await act(() => router.navigate(-1));
    expect(active()).toBe(left);
    await send(button(hidden), ...pressed());
    act(() => {
      controller.close(hidden);
    });
    expect(active()).toBe(left);
  });

  it("still works in the other group's shown tab when that is what is pressed", async () => {
    const { controller, open, work, idOf } = windowWith();
    open("shown", "a", "beside");
    work("a");
    const other = idOf("shown");
    await draw(controller);
    await send(button(other), ...pressed());
    expect(controller.getSnapshot().activeTab).toBe(other);
  });

  // Spec: WAI-ARIA tabs: after a tab closes by key, the focus is on the tab that shows.
  it.each([["wide"], ["narrow"]])(
    "puts the focus on the tab Ctrl+Delete goes back to, on a %s screen",
    async (screen) => {
      const { controller, open, work, idOf } = windowWith("b", "c");
      open("x", "a", "beside");
      work("x", "b");
      const [before, closed] = [idOf("x"), idOf("b")];
      controller.setNarrow(screen === "narrow");
      await draw(controller);
      button(closed)?.focus();
      await send(button(closed), ctrlDelete());
      expect(controller.getSnapshot().activeTab).toBe(before);
      expect(document.activeElement).toBe(button(before));
    },
  );

  it("leaves the focus where it is while a draft's guard asks, and moves it once the tab closes", async () => {
    const { controller, work, idOf } = windowWith("b", "c");
    work("a", "b");
    const [before, closed] = [idOf("a"), idOf("b")];
    let accept: () => void = () => undefined;
    controller.guardTab(closed, (close) => {
      accept = close;
    });
    await draw(controller);
    button(closed)?.focus();
    await send(button(closed), ctrlDelete());
    expect(document.activeElement).toBe(button(closed));
    accept();
    await send(null);
    expect(document.activeElement).toBe(button(before));
  });

  // Spec: Recently closed holds what the person closed: a held key closes one tab, never the inbox after the last.
  it("closes one tab for a held Ctrl+Delete", async () => {
    const { controller, work, idOf } = windowWith("b");
    work("a", "b");
    const [before, closed] = [idOf("a"), idOf("b")];
    await draw(controller);
    button(closed)?.focus();
    await send(button(closed), ctrlDelete());
    for (let held = 0; held < 3; held += 1) await send(document.activeElement, ctrlDelete(true));
    expect(controller.listTabs().map(({ id }) => id)).toEqual([before]);
    expect(controller.getSnapshot().recentlyClosed.map(({ route }) => route)).toEqual(["/threads/b"]);
  });

  it("moves no focus when a tab closes by its × with the mouse", async () => {
    const { controller, work, idOf } = windowWith("b", "c");
    work("a", "b");
    const [closed, focused] = [idOf("b"), idOf("c")];
    await draw(controller);
    button(focused)?.focus();
    await send(
      button(closed)?.querySelector(".flexlayout__tab_button_trailing"),
      new MouseEvent("click", { bubbles: true }),
    );
    expect(controller.listTabs().map(({ id }) => id)).not.toContain(closed);
    expect(document.activeElement).toBe(button(focused));
  });
});
