// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import { RunMarginsRequestContext, useRunMargins } from "./runMargins";

it("asks the Run page for its margins only while the step wants them, and gives them back when it stops", async () => {
  // Spec: usability round 6 (4 Nov), P2: at 1,277 px, while the review was still loading, the Run's column already
  // narrowed for margins nobody drew, so the step card and the message box were the narrowest part of the page. A step
  // asks for margins once its panes render (orchestrator, 21:31).
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const released = vi.fn();
  const request = vi.fn(() => released);
  function Step({ wanted }: { wanted: boolean }) {
    useRunMargins(wanted);
    return null;
  }
  const host = document.createElement("div");
  const root = createRoot(host);
  const show = async (wanted: boolean) => {
    await act(async () => {
      root.render(
        createElement(RunMarginsRequestContext.Provider, { value: request }, createElement(Step, { wanted })),
      );
      await Promise.resolve();
    });
  };
  try {
    await show(false);
    expect(request).not.toHaveBeenCalled();
    await show(true);
    expect(request).toHaveBeenCalledOnce();
    await show(false);
    expect(released).toHaveBeenCalledOnce();
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});
