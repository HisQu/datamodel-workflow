// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { listWaitingScopes, type WaitingScope } from "../api/access/accessRequestsApi";
import { inNewWindow } from "../projects/projectContextFixture";
import ToDecideBadge from "./ToDecideBadge";

/**
 * The top bar's one count of what waits for the person to decide (F133; Q-60 host offers, PRV-180 requests for
 * access), over the real store of waiting requests: their sum, a title and screen-reader text that name each kind,
 * and the bare number hidden from screen readers. Fictional data.
 */

const offers = vi.hoisted(() => ({ open: 0 }));
vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, values?: { count: number }) => `${String(values?.count)} ${key}`,
    i18n: { resolvedLanguage: "en" },
  }),
}));
vi.mock("../api/access/accessRequestsApi", () => ({ listWaitingScopes: vi.fn() }));
vi.mock("../features/threads", () => ({
  useHostOfferInbox: () => offers.open,
  openHostOffers: (open: number) => Array.from({ length: open }),
}));

const CHRONICLE: WaitingScope = { projectId: "fictional-chronicle", projectName: "Fictional chronicle", waiting: 2 };
const INSTALLATION: WaitingScope = { projectId: null, waiting: 1 };

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
});

async function shown(open: number, scopes: WaitingScope[]): Promise<HTMLElement | null> {
  offers.open = open;
  vi.mocked(listWaitingScopes).mockResolvedValue(scopes);
  // A fresh mount: the last view leaving makes the shared read forget, so this one reads anew.
  act(() => {
    root.unmount();
  });
  root = createRoot(host);
  await act(async () => {
    root.render(inNewWindow(createElement(ToDecideBadge)));
    await Promise.resolve();
    await Promise.resolve();
  });
  return host.querySelector("[title]");
}

describe("ToDecideBadge", () => {
  it("counts host offers and every waiting request as one number and names both kinds", async () => {
    const chip = await shown(1, [CHRONICLE, INSTALLATION]);
    expect(chip?.querySelector("[aria-hidden=true]")?.textContent).toBe("4");
    expect(chip?.getAttribute("title")).toBe("1 threads.inbox.badge and 3 access.requests.waiting");
    expect(chip?.querySelector(".sr-only")?.textContent).toBe("1 threads.inbox.badge and 3 access.requests.waiting");
  });

  it("names only the kind that waits, and shows nothing while nothing does", async () => {
    expect((await shown(0, [INSTALLATION]))?.getAttribute("title")).toBe("1 access.requests.waiting");
    expect(await shown(0, [])).toBeNull();
  });
});
