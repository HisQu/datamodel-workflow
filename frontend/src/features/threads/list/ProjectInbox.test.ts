// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Inbox, InboxEntry } from "../../../api/content/reviewCollaborationApi";
import { fictionalReview } from "../../reviews/state/reviewFixtures";
import ProjectInbox from "./ProjectInbox";

/** The sidebar is the inbox (F108): what the person can answer waits in one group; their own proposals are a shelf. Fictional data only. */

const { inbox } = vi.hoisted((): { inbox: { value: unknown } } => ({ inbox: { value: null } }));

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }) }));
vi.mock("../../../api/content/reviewCollaborationApi", () => ({ getInbox: () => Promise.resolve(inbox.value) }));
vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ projects: { status: "loaded", value: [] } }) }));
vi.mock("../../threads/data/useMemberNames", () => ({ useMemberNames: () => ({ members: [], currentUserId: "u", nameOf: (id: string) => id }) }));
vi.mock("../../reviews/inbox/KnowledgeDataSection", () => ({ default: ({ entries }: { entries: readonly { document: string }[] }) => entries.map((entry) => entry.document).join(" ") }));

const entry = (changeSetId: string, title: string, sentBack: InboxEntry["sentBack"] = null): InboxEntry => {
  const review = fictionalReview();
  return {
    review: { changeSet: { ...review.changeSet, changeSetId, title }, touchedCount: 1, conflictCounts: null, checkStatus: "pass", uncoveredCount: 0, reviewSubject: null } as unknown as InboxEntry["review"],
    toApprove: false,
    requests: [],
    openCandidateCount: 0,
    sentBack,
  };
};
const knowledge = (document: string) => ({ source: `s-${document}`, iri: "i", document, statements: 1, by: "u", recordedAt: "2026-10-29T01:00:00Z", newerPendingCount: 0 });

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(() => {
  act(() => { root.unmount(); });
  vi.unstubAllGlobals();
});

async function show(value: Inbox) {
  inbox.value = value;
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(ProjectInbox, { projectId: "project" })));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
}

it("keeps what was sent back, and knowledge data to review, in Waiting for you (F108, ADR-0031 D4)", async () => {
  await show({
    waitingForMe: [],
    sentBackToMe: [entry("cs-back", "Returned proposal", { actor: "curator", at: "2026-10-29T01:00:00Z", reason: "Please name the source" })],
    myOpenProposals: [],
    knowledgeData: { waitingForMe: [knowledge("Fictional charter")], myProposals: [] },
  });
  const waiting = host.querySelector("section[aria-labelledby]");
  expect(waiting?.textContent).toContain("Returned proposal");
  expect(waiting?.textContent).toContain("Please name the source");
  expect(waiting?.textContent).toContain("Fictional charter");
});

it("shelves the person's own open proposals, collapsed, outside Waiting for you", async () => {
  await show({ waitingForMe: [], sentBackToMe: [], myOpenProposals: [entry("cs-mine", "My proposal")], knowledgeData: { waitingForMe: [], myProposals: [] } });
  expect(host.querySelector("section[aria-labelledby]")).toBeNull();
  expect(host.textContent).toContain("reviews.collaboration.inbox.sections.myOpenProposals.shelf");
  expect(host.textContent).not.toContain("My proposal");
});
