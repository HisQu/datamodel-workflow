// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import {
  declineRequest,
  grantRequest,
  listRequestsToDecide,
  listWaitingScopes,
  type DecidableRequest,
} from "../../../api/access/accessRequestsApi";
import { UiErrorException } from "../../../errors/uiError";
import type { AccessList, ListedGroup } from "../../../api/access/accessModel";
import i18n from "../../../i18n";
import { groupNamer } from "../model/groupNames";
import RequestsToDecide from "./RequestsToDecide";

/** The project's list as the hosting page holds it: Contributors is DMW's own group; Administrators isn't listed. */
const CONTRIBUTORS: ListedGroup = {
  groupId: "fictional-contributors",
  name: "Contributors",
  parentId: null,
  projectId: "fictional-project",
  system: "contributors",
  grants: [],
  overrides: [],
  effective: [],
  fixed: [],
  memberIds: [],
  peopleIds: [],
  manageable: true,
  membersManageable: true,
  removableMemberIds: [],
};
const LIST: AccessList = {
  projectId: "fictional-project",
  revision: 1,
  groups: [CONTRIBUTORS],
  people: [],
  includableGroupIds: [],
  givable: new Set(),
  itemKinds: [],
  namedGroups: new Map([[CONTRIBUTORS.groupId, CONTRIBUTORS]]),
  namedPeople: new Map(),
};

vi.mock("../../../api/access/accessRequestsApi", () => ({
  listRequestsToDecide: vi.fn(),
  grantRequest: vi.fn(),
  declineRequest: vi.fn(),
  listWaitingScopes: vi.fn(),
}));

const CLARA: DecidableRequest = {
  request: {
    requestId: "fictional-request",
    projectId: "fictional-project",
    needs: "propose",
    reason: "I'd like to correct three regests.",
    state: "pending",
    requestedAt: "2026-11-01T08:00:00Z",
  },
  requesterName: "Clara Muster",
  offers: [
    {
      groupId: "fictional-contributors",
      name: "Contributors",
      adds: [
        { projectId: "fictional-project", needs: "propose" },
        { projectId: "fictional-project", needs: "release" },
      ],
    },
    {
      groupId: "fictional-administrators",
      name: "Administrators",
      adds: [
        { projectId: "fictional-project", needs: "propose" },
        { projectId: "fictional-project", needs: "manage_people" },
      ],
    },
  ],
};

/** What the top bar's read says waits here, as module A serves it (PRV-180). */
const HERE = { projectId: "fictional-project", projectName: "Fictional project", waiting: 1 };

let container: HTMLDivElement;
let root: Root;
const onGranted = vi.fn();
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.mocked(listRequestsToDecide).mockResolvedValue([CLARA]);
  vi.mocked(listWaitingScopes).mockResolvedValue([HERE]);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  await act(async () => {
    root.render(
      createElement(RequestsToDecide, { projectId: "fictional-project", namer: groupNamer(i18n.t, LIST), onGranted }),
    );
    await Promise.resolve();
    await Promise.resolve();
  });
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
  vi.clearAllMocks();
});

const button = (name: string) =>
  [...document.querySelectorAll("button")].find((candidate) => candidate.textContent === name);
const press = (name: string) =>
  act(async () => {
    button(name)?.click();
    await Promise.resolve();
    await Promise.resolve();
  });

// Spec: accounts.md GS-8 and redesign R3-3 `access`: who asks for what and why; granting offers
// the group that adds least first, with what it adds, the broader ones on request; or decline.
it("says who asks for what and why, and grants through the group that adds least, with what it adds", async () => {
  vi.mocked(grantRequest).mockResolvedValue({ ...CLARA.request, state: "granted" });
  expect(container.textContent).toContain(
    "Clara Muster asks for “Propose changes” · “I'd like to correct three regests.”",
  );
  expect(container.textContent).toContain("adds Propose changes and Make and publish data releases");

  await press("Add to Contributors");
  expect(grantRequest).toHaveBeenCalledExactlyOnceWith("fictional-request", "fictional-contributors");
  expect(onGranted).toHaveBeenCalledOnce();
  expect(listRequestsToDecide).toHaveBeenCalledTimes(2);
  expect(listWaitingScopes).toHaveBeenCalledTimes(2); // PRV-180: the top bar's count is read again at once
});

it("offers the broader groups only on request", async () => {
  vi.mocked(grantRequest).mockResolvedValue({ ...CLARA.request, state: "granted" });
  expect(button("Add to Administrators")).toBeUndefined();
  await press("Other groups");
  const broader = [...document.querySelectorAll("[role=menuitem]")].find((item) =>
    item.textContent.startsWith("Add to Administrators"),
  );
  expect(broader?.textContent).toContain("adds Propose changes and Manage people and groups below your highest group");
  await act(async () => {
    (broader as HTMLElement | undefined)?.click();
    await Promise.resolve();
    await Promise.resolve();
  });
  expect(grantRequest).toHaveBeenCalledWith("fictional-request", "fictional-administrators");
});

it("declines, and counts a grant whose request ended meanwhile as granted once the person is in", async () => {
  vi.mocked(declineRequest).mockResolvedValue({ ...CLARA.request, state: "declined" });
  await press("Decline");
  expect(declineRequest).toHaveBeenCalledWith("fictional-request");
  expect(onGranted).not.toHaveBeenCalled();
  expect(listWaitingScopes).toHaveBeenCalledTimes(2); // PRV-180: the top bar's count follows a decision here

  vi.mocked(grantRequest).mockRejectedValue(
    new UiErrorException({
      kind: "problem",
      problem: {
        type: "urn:dmw:error:illegal_state_transition",
        title: "Illegal state transition",
        status: 409,
        detail: "",
        instance: "",
        code: "illegal_state_transition",
        requestId: "",
        details: { joined_group: "fictional-contributors" },
      },
    }),
  );
  await press("Add to Contributors");
  expect(onGranted).toHaveBeenCalledOnce();
  expect(container.querySelector("[role=alert]")).toBeNull();
});

// Spec: Sol critique C2 (slice 3): an offered group has the name the list gives it, DMW's own
// groups in the reader's language; one the list doesn't hold keeps the served name.
it("names the offered groups as the list does, DMW's own in the reader's language", async () => {
  await act(async () => {
    await i18n.changeLanguage("de");
    await Promise.resolve();
  });
  expect(button("Zu „Mitwirkende“ hinzufügen")).toBeDefined();
  await press("Andere Gruppen");
  expect(
    [...document.querySelectorAll("[role=menuitem]")].some((item) =>
      item.textContent.startsWith("Zu „Administrators“ hinzufügen"),
    ),
  ).toBe(true);
});

// Spec: PRV-180: the card's link may focus this page opened before the request came; when the top bar's read says
// another number waits here, the list is read again, so the request the card led to is listed.
it("reads its list again when the top bar's read says a different number waits here", async () => {
  expect(listRequestsToDecide).toHaveBeenCalledTimes(1);
  vi.mocked(listWaitingScopes).mockResolvedValue([{ ...HERE, waiting: 2 }]);
  await act(async () => {
    window.dispatchEvent(new Event("focus"));
    await Promise.resolve();
    await Promise.resolve();
  });
  expect(listRequestsToDecide).toHaveBeenCalledTimes(2);
});
