// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { expect, it } from "vitest";
import { EntryValuesContext, newEntryValues, useEntryState } from "./entryState";

function Form() {
  const [choice, setChoice] = useEntryState("choice", "none");
  return createElement(
    "button",
    {
      type: "button",
      onClick: () => {
        setChoice("Letter 12");
      },
    },
    choice,
  );
}

// Spec: Johannes, 25 Nov 15:16: Back in a tab shows the options already clicked through, not the form from the
// beginning; a step opened anew (a new preparation names a new request) starts from the beginning.
it("starts a page with what it held at that step of the tab's history on Back, and fresh on a new step", async () => {
  const router = createMemoryRouter(
    [
      { path: "/form", element: createElement(Form) },
      { path: "/next", element: null },
    ],
    { initialEntries: ["/form?request=1"] },
  );
  const host = document.createElement("div");
  const root = createRoot(host);
  await act(async () => {
    root.render(
      createElement(
        EntryValuesContext.Provider,
        { value: newEntryValues() },
        createElement(RouterProvider, { router }),
      ),
    );
    await Promise.resolve();
  });
  act(() => {
    host.querySelector("button")?.click();
  });
  await act(async () => {
    await router.navigate("/next");
  });
  expect(host.textContent).toBe("");
  // The window's Back moves the tab's router to the step's address anew, replacing its entry (followWindow).
  await act(async () => {
    await router.navigate("/form?request=1", { replace: true });
  });
  expect(host.textContent).toBe("Letter 12");
  await act(async () => {
    await router.navigate("/next");
  });
  await act(async () => {
    await router.navigate("/form?request=2");
  });
  expect(host.textContent).toBe("none");
  act(() => {
    root.unmount();
  });
});
