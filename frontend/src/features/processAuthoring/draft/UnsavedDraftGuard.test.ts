// @vitest-environment happy-dom
import { act, createElement, useImperativeHandle, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider, useNavigate } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import UnsavedDraftGuard from "./UnsavedDraftGuard";
import { useUnsavedDraft } from "./useUnsavedDraft";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
const saved = vi.fn();
let maySave = true;
let editDuringSave = false;
let root: Root;
let container: HTMLDivElement;

function Editor({ close, afterSave }: { close: () => void; afterSave?: () => void }) {
  const [value, setValue] = useState("");
  const draft = useUnsavedDraft({ value, prompt: "", inputs: [] }, 1);
  useImperativeHandle(draft.connectSaver, () => ({
    save: () => {
      if (!maySave) return Promise.resolve(false);
      saved(value);
      draft.markSaved();
      if (editDuringSave) setValue(`${value}later`);
      afterSave?.();
      return Promise.resolve(true);
    },
  }));
  return createElement(
    "div",
    null,
    createElement("output", null, value || "empty"),
    createElement(
      "button",
      {
        onClick: () => {
          setValue(`${value}edit`);
        },
      },
      "Edit",
    ),
    createElement("button", { onClick: draft.markSaved }, "Save"),
    createElement(
      "button",
      {
        onClick: () => {
          draft.requestClose(close);
        },
      },
      "Close",
    ),
  );
}
function Page() {
  const [open, setOpen] = useState(true);
  const navigate = useNavigate();
  return createElement(
    "div",
    null,
    open
      ? createElement(Editor, {
          close: () => {
            setOpen(false);
          },
        })
      : createElement(
          "button",
          {
            onClick: () => {
              setOpen(true);
            },
          },
          "Reopen",
        ),
    createElement(
      "button",
      {
        onClick: () => {
          void navigate("?mode=view");
        },
      },
      "Exit mode",
    ),
    createElement(
      "button",
      {
        onClick: () => {
          void navigate("/away");
        },
      },
      "Away",
    ),
  );
}
function NestedPage() {
  const [value, setValue] = useState("");
  const [drawer, setDrawer] = useState(false);
  const navigate = useNavigate();
  const { connectSaver, markSaved, requestClose } = useUnsavedDraft(value);
  useImperativeHandle(connectSaver, () => ({
    save: () => {
      saved(`workflow:${value}`);
      markSaved();
      return Promise.resolve(true);
    },
  }));
  return createElement(
    "div",
    null,
    createElement(
      "button",
      {
        onClick: () => {
          setDrawer(true);
        },
      },
      "Open drawer",
    ),
    createElement(
      "button",
      {
        onClick: () => {
          requestClose(() => {
            void navigate("/away");
          }, true);
        },
      },
      "Close Workflow",
    ),
    drawer
      ? createElement(Editor, {
          close: () => {
            setDrawer(false);
          },
          afterSave: () => {
            setValue("repinned");
            setDrawer(false);
          },
        })
      : null,
  );
}
/** An editor that connects no saver, like the problem report: it can be kept or dropped, not saved. */
function NoSaverPage() {
  const [value, setValue] = useState("");
  const navigate = useNavigate();
  useUnsavedDraft(value);
  return createElement(
    "div",
    null,
    createElement(
      "button",
      {
        onClick: () => {
          setValue(`${value}edit`);
        },
      },
      "Edit",
    ),
    createElement(
      "button",
      {
        onClick: () => {
          void navigate("/away");
        },
      },
      "Away",
    ),
  );
}
async function mount(nested = false, page?: () => ReturnType<typeof createElement>) {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  maySave = true;
  editDuringSave = false;
  saved.mockClear();
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  const router = createMemoryRouter([
    { path: "/", element: createElement(UnsavedDraftGuard, null, createElement(page ?? (nested ? NestedPage : Page))) },
    { path: "/away", element: createElement("p", null, "Away page") },
  ]);
  await act(async () => {
    await Promise.resolve();
    root.render(createElement(RouterProvider, { router }));
  });
  return router;
}
async function click(label: string) {
  const button = [...document.body.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
  expect(button, label).toBeDefined();
  await act(async () => {
    await Promise.resolve();
    button?.click();
  });
}
// Dialogs render in a portal on the body (ui/overlays/ModalShell).
const asks = () => document.body.textContent.includes("authoring.unsaved.title");
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
  vi.unstubAllGlobals();
});

describe("unsaved editor lifecycle", () => {
  it("offers only keep or drop for an editor that cannot save", async () => {
    await mount(false, NoSaverPage);
    await click("Edit");
    await click("Away");
    expect(asks()).toBe(true);
    expect([...document.body.querySelectorAll("button")].map((button) => button.textContent)).not.toContain(
      "authoring.unsaved.save",
    );
    await click("authoring.unsaved.drop");
    expect(document.body.textContent).toContain("Away page");
  });

  it("asks on close, keeps changes when cancelled, and loses discarded changes", async () => {
    await mount();
    await click("Edit");
    await click("Close");
    expect(asks()).toBe(true);
    await click("authoring.unsaved.keep");
    expect(asks()).toBe(false);
    expect(container.querySelector("output")?.textContent).toBe("edit");
    await click("Close");
    await click("authoring.unsaved.drop");
    expect(container.querySelector("output")).toBeNull();
    await click("Reopen");
    expect(container.querySelector("output")?.textContent).toBe("empty");
  });

  it("discards an explicit Workflow close without asking a second time", async () => {
    const router = await mount(true);
    await click("Open drawer");
    await click("Edit");
    await click("Close Workflow");
    await click("authoring.unsaved.drop");
    expect(router.state.location.pathname).toBe("/away");
    expect(asks()).toBe(false);
  });
  it("counts another edit after saving as dirty again", async () => {
    await mount();
    await click("Edit");
    await click("Save");
    const cleanUnload = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(cleanUnload);
    expect(cleanUnload.defaultPrevented).toBe(false);
    await click("Edit");
    await click("Close");
    expect(asks()).toBe(true);
  });
  it("guards query-only mode exit and pathname navigation", async () => {
    const router = await mount();
    await click("Edit");
    await click("Exit mode");
    expect(asks()).toBe(true);
    expect(router.state.location.search).toBe("");
    await click("authoring.unsaved.keep");
    await click("Away");
    expect(asks()).toBe(true);
    await click("authoring.unsaved.drop");
    expect(router.state.location.pathname).toBe("/away");
  });
  it("saves through the existing saver before closing", async () => {
    await mount();
    await click("Edit");
    await click("Close");
    await click("authoring.unsaved.save");
    await act(async () => {
      await new Promise((resolve) => {
        setTimeout(resolve, 10);
      });
    });
    expect(saved).toHaveBeenCalledWith("edit");
    expect(container.querySelector("output")).toBeNull();
  });
  it("saves a dirty drawer before the Workflow it repins, then navigates", async () => {
    const router = await mount(true);
    await click("Open drawer");
    await click("Edit");
    await click("Close Workflow");
    await click("authoring.unsaved.save");
    await act(async () => {
      await new Promise((resolve) => {
        setTimeout(resolve, 30);
      });
    });
    expect(saved.mock.calls).toEqual([["edit"], ["workflow:repinned"]]);
    expect(router.state.location.pathname).toBe("/away");
  });
  it("keeps intervening edits dirty when an earlier snapshot finishes saving", async () => {
    await mount();
    await click("Edit");
    await click("Close");
    editDuringSave = true;
    await click("authoring.unsaved.save");
    expect(asks()).toBe(true);
    expect(container.querySelector("output")?.textContent).toBe("editlater");
  });
  it("keeps a failed save open and guards reload until the editor unmounts", async () => {
    await mount();
    await click("Edit");
    const unload = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(unload);
    expect(unload.defaultPrevented).toBe(true);
    maySave = false;
    await click("Close");
    await click("authoring.unsaved.save");
    expect(asks()).toBe(true);
    expect(document.querySelector('[role="alert"]')).not.toBeNull();
    await click("authoring.unsaved.drop");
    const afterClose = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(afterClose);
    expect(afterClose.defaultPrevented).toBe(false);
  });
});
