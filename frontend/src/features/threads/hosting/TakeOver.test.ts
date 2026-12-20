// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { ShownHostOffer } from "./HostOfferPanel";
import type * as IncomingHostOffers from "./incomingHostOffers";
import TakeOver from "./TakeOver";

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../../../api/access/accessRequestsApi", () => ({ listOwnRequests: vi.fn(() => Promise.resolve([])) }));
vi.mock("../../../api/threads/threadHostingApi", () => ({ listThreadHostOffers: vi.fn(() => Promise.resolve([])) }));
vi.mock("./incomingHostOffers", async (importOriginal) => ({
  ...(await importOriginal<typeof IncomingHostOffers>()),
  useHostOfferInbox: () => ({ offers: [], checkedAt: null, error: null }),
  // Nothing waits in the inbox: the page shows the offer its address names.
  useShownHostOffer: (_threadId: string, addressed: string | null) => addressed,
}));

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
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
  vi.unstubAllGlobals();
});

const REMEDY = { needs: "release", holders: ["Administrators"], deciders: ["Bruno Beispiel"], can_request: false };
const LACKS_RELEASING = {
  refusal: "missing_permission",
  concern: "viewer",
  remedy: REMEDY,
  permission_source: "process_schema",
};
const ALLOWED = { refusal: null, concern: null, remedy: null };

/** Bruno's saved release Run, which Konrad reads: module C's decisions on taking its host role, with or without the host's offer; its steps run on a DMW Connector unless `connector` is false. */
async function show(
  decision: Record<string, unknown>,
  addressedHostOffer: string | null,
  held = false,
  shown: "line" | "offer" = "line",
  connector = true,
): Promise<void> {
  const answering = held
    ? [{ action: "answer_request", target: "2", refusal: "host_lacks_permission", concern: "state", remedy: REMEDY }]
    : [];
  const actions = [
    { action: "request_hosting", target: null, ...decision },
    { action: "accept_hosting", target: null, ...decision },
    ...answering,
  ];
  const overview = {
    threadId: "thread-1",
    projectId: "fictional-project",
    host: "bruno",
    state: "saved",
    viewer: { actions },
    needs: { connector, llm: connector },
    settings: { route: null, fallback_routes: [], permission_profile: "default" },
  };
  const context = {
    threadId: "thread-1",
    overview,
    currentUserId: "konrad",
    nameOf: () => "Bruno Beispiel",
    onForkAt: vi.fn(),
    addressedHostOffer,
  } as unknown as ThreadContextValue;
  await act(async () => {
    const view =
      shown === "line"
        ? createElement(TakeOver, { overview: overview as never, lastEntryNumber: 2, placed: connector })
        : createElement(ShownHostOffer, { lastEntryNumber: 2 });
    root.render(createElement(MemoryRouter, null, createElement(ThreadContext.Provider, { value: context }, view)));
    await Promise.resolve();
  });
}

function button(label: string): HTMLButtonElement {
  const found = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
  if (found === undefined) throw new Error(`no ${label} button in ${container.textContent}`);
  return found;
}

it("shows Take over locked with the remedy to a person the Run's Workflow would not admit as host; one it admits asks", async () => {
  // Spec: the orchestrator on 710adf694: taking the host role passes RunAdmission, and the viewer shows "become host" locked
  // with the remedy, as Fork is, to a person who would be refused.
  await show(LACKS_RELEASING, null);
  const locked = button("threads.header.takeOver");
  expect(locked.getAttribute("aria-disabled")).toBe("true");
  await act(async () => {
    locked.click();
    await Promise.resolve();
  });
  expect(container.textContent).not.toContain("threads.takeOver.explanation");
  expect(container.textContent).toContain("refusals.blocked.haveIt");

  await show(ALLOWED, null);
  const allowed = button("threads.header.takeOver");
  expect(allowed.hasAttribute("aria-disabled")).toBe(false);
  await act(async () => {
    allowed.click();
    await Promise.resolve();
  });
  expect(container.textContent).toContain("threads.takeOver.explanation");
});

it("shows the offer's Accept locked with the remedy to a recipient the Run's Workflow would not admit as host", async () => {
  // Its card is the header's (ThreadHeader.test.ts), beside the hosting line, which then says only where it runs.
  await show(LACKS_RELEASING, "offer-1", false, "offer");
  const locked = button("threads.hostOffer.accept");
  expect(locked.getAttribute("aria-disabled")).toBe("true");
  await act(async () => {
    locked.click();
    await Promise.resolve();
  });
  expect(container.textContent).toContain("refusals.blocked.haveIt");

  await show(ALLOWED, "offer-1", false, "offer");
  expect(button("threads.hostOffer.accept").hasAttribute("aria-disabled")).toBe(false);
  await show(ALLOWED, "offer-1");
  expect(container.textContent).not.toContain("threads.header.takeOver");
});

it("leaves the fork to the header on a saved Run the viewer can't write, and to the waiting step where its host can't answer it", async () => {
  // Spec: the orchestrator's walk 5 on 09cfe156d, fault B: one leading Fork, the header's, where Konrad saw a third in the
  // hosting line; and the walk on 710adf694, fault 1: the step's "Fork and run it yourself" is the one Fork offered.
  await show(ALLOWED, null);
  expect(container.textContent).toContain("threads.header.takeOver");
  expect(container.textContent).not.toContain("threads.header.forkAndRun");
  await show(ALLOWED, null, true);
  expect(container.textContent).not.toContain("threads.header.forkAndRun");
});

/** The host role's texts that place the Run or its agent on someone's PC or subscription. */
const ON_A_PC = [
  "threads.hostOffer.title",
  "threads.hostOffer.explanation",
  "threads.hostOffer.accept",
  "threads.header.takeOver",
  "threads.takeOver.title",
  "threads.takeOver.explanation",
  "threads.header.runsOn",
  "threads.header.notRunningTheirs",
];

it("says nothing of a PC or a subscription in the offer, Take over or its confirmation on a Run that needs no DMW Connector", async () => {
  // Spec: Sol on 09cfe156d, P2 1: nothing of such a Run runs on a PC; taking its host role needs an online DMW Connector,
  // and its words say that, not that the Run or an agent runs on the recipient's PC. A Run on a connector keeps them (above).
  const saysNoPc = () => {
    for (const key of ON_A_PC) expect(container.textContent).not.toContain(key);
  };
  await show(ALLOWED, "offer-1", false, "offer", false);
  expect(container.textContent).toContain("threads.hostRole.offerTitle");
  expect(container.textContent).toContain("threads.hostRole.offerExplanation");
  expect(button("threads.hostRole.accept").hasAttribute("aria-disabled")).toBe(false);
  saysNoPc();

  await show(ALLOWED, null, false, "line", false);
  await act(async () => {
    button("threads.hostRole.takeOver").click();
    await Promise.resolve();
  });
  expect(container.textContent).toContain("threads.hostRole.askTitle");
  expect(container.textContent).toContain("threads.hostRole.askExplanation");
  saysNoPc();
});
