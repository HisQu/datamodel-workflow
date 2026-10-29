// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Inbox } from "../../../api/content/reviewCollaborationApi";
import { notifyChangeSetsChanged } from "../../changeSets/changeSetEvents";
import { refreshReviewInbox, useReviewInbox } from "./useReviewInbox";

/** The one reader of a project's review inbox, for the sidebar and the badge alike (TR-B3-04, F108). Fictional data only. */

const { getInbox } = vi.hoisted(() => ({ getInbox: vi.fn() }));
vi.mock("../../../api/content/reviewCollaborationApi", () => ({ getInbox }));

const inboxWith = (waiting: number): Inbox => ({
  waitingForMe: [],
  sentBackToMe: [],
  myOpenProposals: [],
  knowledgeData: { waitingForMe: Array.from({ length: waiting }, (_, index) => ({ source: `s${String(index)}`, iri: "i", document: "d", statements: 1, by: "u", recordedAt: "2026-10-29T01:00:00Z", newerPendingCount: 0 })), myProposals: [] },
});

function Shows({ name }: { name: string }) {
  const state = useReviewInbox("project");
  return createElement("span", { "data-name": name }, state?.status === "loaded" ? String(state.value.knowledgeData.waitingForMe.length) : "-");
}

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  getInbox.mockReset();
  getInbox.mockResolvedValue(inboxWith(0));
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  vi.unstubAllGlobals();
});

it("reads the inbox again when a change set changes, so a saved proposal shows in My open proposals (TR-B3-04)", async () => {
  await act(async () => { root.render(createElement(Shows, { name: "sidebar" })); await Promise.resolve(); });
  expect(getInbox).toHaveBeenCalledTimes(1);
  await act(async () => { notifyChangeSetsChanged(); await Promise.resolve(); });
  expect(getInbox).toHaveBeenCalledTimes(2);
});

it("reads once for every place that shows it, and a refresh reaches them all (F108, Sol r1 S3)", async () => {
  getInbox.mockResolvedValueOnce(inboxWith(0)).mockResolvedValueOnce(inboxWith(1));
  await act(async () => {
    root.render(createElement("div", null, createElement(Shows, { name: "sidebar" }), createElement(Shows, { name: "badge" })));
    await Promise.resolve();
  });
  expect(getInbox).toHaveBeenCalledOnce();
  expect(host.textContent).toBe("00");
  await act(async () => { refreshReviewInbox("project"); await Promise.resolve(); });
  expect(host.textContent).toBe("11");
});
