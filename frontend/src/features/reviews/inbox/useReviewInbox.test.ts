// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import { getInbox } from "../../../api/content/reviewCollaborationApi";
import { notifyChangeSetsChanged } from "../../changeSets/changeSetEvents";
import { useReviewInbox } from "./useReviewInbox";

vi.mock("../../../api/content/reviewCollaborationApi", () => ({ getInbox: vi.fn().mockResolvedValue({}) }));

it("reads the inbox again when a change set changes, so a saved proposal shows in My open proposals (TR-B3-04)", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  function Inbox() {
    useReviewInbox("fictional-project");
    return null;
  }
  const root = createRoot(document.createElement("div"));
  try {
    await act(async () => { root.render(createElement(Inbox)); await Promise.resolve(); });
    expect(getInbox).toHaveBeenCalledTimes(1);
    await act(async () => { notifyChangeSetsChanged(); await Promise.resolve(); });
    expect(getInbox).toHaveBeenCalledTimes(2);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    vi.unstubAllGlobals();
  }
});
