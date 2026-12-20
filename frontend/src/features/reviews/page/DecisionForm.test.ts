// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { decideOnReview, mergeReview } from "../../../api/content/reviewsApi";
import i18n from "../../../i18n";
import { useSubmission } from "../../../shared/state/useSubmission";
import type { DecisionAction } from "../state/decisionRules";
import { fictionalBlockedReview, fictionalReview } from "../state/reviewFixtures";
import DecisionForm from "./DecisionForm";

vi.mock("../../../api/content/reviewsApi", () => ({
  decideOnReview: vi.fn(),
  mergeReview: vi.fn(),
  resubmitChangeSet: vi.fn(),
}));
vi.mock("../../versions/merge/useVersionPlan", () => ({
  useVersionPlan: () => ({ state: { status: "loaded", value: null } }),
}));
vi.mock("../../versions/merge/MergeVersionFields", () => ({
  default: () => createElement("fieldset", { "data-versions": "" }),
}));

let host: HTMLDivElement;
let root: Root;
const sent = vi.fn();

function Form({ action }: { action: DecisionAction }) {
  return createElement(DecisionForm, {
    action,
    review: fictionalBlockedReview(),
    state: { head: "h1", acknowledged: true, technical: false },
    dispatch: vi.fn(),
    submission: useSubmission(),
    unmarked: 0,
    prefill: "- Existing curator note",
    onCancel: vi.fn(),
    onSent: sent,
  });
}

beforeEach(async () => {
  await i18n.changeLanguage("en");
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
  vi.unstubAllGlobals();
});

// Spec: CU-7 / F95: send-back starts with the violations; the curator may edit the text before sending it.
it("opens an editable report and sends the curator's edited comment to the producing step", async () => {
  await act(async () => {
    root.render(createElement(Form, { action: "request_changes" }));
    await Promise.resolve();
  });
  const field = host.querySelector("textarea");
  expect(field?.value).toContain("Fictional shapes — Benefice: Name a diocese.");
  expect(field?.value).toContain("- Existing curator note");
  const edited = `${field?.value ?? ""}\nPlease revise the shapes first.`;
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(field, edited);
    field?.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
  await act(async () => {
    host.querySelector("form")?.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await Promise.resolve();
  });
  expect(decideOnReview).toHaveBeenCalledExactlyOnceWith("cs", {
    kind: "request_changes",
    reviewedHead: "h1",
    comment: edited,
  });
  expect(sent).toHaveBeenCalledOnce();
});

// Spec: R-3: even an old open merge form cannot offer acknowledgement or send a blocked head.
it("offers no acknowledgement for a blocked head and refuses submitting the merge form", async () => {
  await act(async () => {
    root.render(createElement(Form, { action: "merge" }));
    await Promise.resolve();
  });
  expect(host.querySelector("input[type=checkbox]")).toBeNull();
  expect(host.querySelector<HTMLButtonElement>("button[type=submit]")?.disabled).toBe(true);
  await act(async () => {
    host.querySelector("form")?.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await Promise.resolve();
  });
  expect(mergeReview).not.toHaveBeenCalled();
});

// Spec: Johannes, 4 Nov 19:22, of Daniel on live: "it said the field above was big"; the merge-anyway panel opened with
// every version and item listed. It opens compact: the confirmation and its reason first, the versions folded.
it("opens a merge with open findings compact: the confirmation and its reason, the versions folded", async () => {
  await act(async () => {
    root.render(
      createElement(() =>
        createElement(DecisionForm, {
          action: "merge",
          review: fictionalReview(),
          state: { head: "h1", acknowledged: false, technical: false },
          dispatch: vi.fn(),
          submission: useSubmission(),
          unmarked: 0,
          prefill: "",
          onCancel: vi.fn(),
          onSent: sent,
        }),
      ),
    );
    await Promise.resolve();
  });
  const confirm = host.querySelector("input[type=checkbox]");
  const versions = host.querySelector("[data-versions]");
  const fold = versions?.closest("details");
  expect(confirm).not.toBeNull();
  expect(fold).not.toBeNull();
  expect(fold?.open).toBe(false);
  expect(fold?.querySelector("summary")?.textContent).toBe(i18n.t("versions.merge.title"));
  expect(confirm?.closest("details")).toBeNull();
});
