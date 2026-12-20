// @vitest-environment happy-dom
// Spec: Bärbel's session, 26 Nov (IM-THREAD): asking and correcting read apart. A talk begun from a statement's
// "Request a correction" says it takes a correction, outlined as the chosen action; one opened by hand keeps its
// question-or-request wording (F105). Fictional entries only.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import TalkWithAgent from "./TalkWithAgent";

vi.mock("../../../api/threads/threadsApi", () => ({
  talkWithAgent: vi.fn(() => Promise.resolve()),
  newClientKey: () => "fictional-key",
}));

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  HTMLElement.prototype.scrollIntoView = vi.fn();
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
});

const show = async (opening: string | undefined) => {
  await act(async () => {
    root.render(
      createElement(TalkWithAgent, {
        threadId: "thread-1",
        reviewEntry: 7,
        reviewed: "instance_data",
        result: null,
        disabled: false,
        onSent: vi.fn(),
        opening,
      }),
    );
    await Promise.resolve();
  });
};

it("says a talk begun from a statement takes a correction, and outlines it as the chosen action", async () => {
  await show("About the statement on “Ortwin”: ");
  expect(container.textContent).toContain(i18n.t("threads.talk.correction"));
  expect(container.querySelector(".app-chosen-action textarea")).not.toBeNull();
});

it("keeps the question-or-request wording for a talk opened by hand", async () => {
  await show(undefined);
  await act(async () => {
    container.querySelector("button")?.click();
    await Promise.resolve();
  });
  expect(container.textContent).toContain(i18n.t("threads.talk.request"));
  expect(container.textContent).not.toContain(i18n.t("threads.talk.correction"));
});
