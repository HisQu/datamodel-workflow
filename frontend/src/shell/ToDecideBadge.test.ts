import { createElement } from "react";
import { renderToString } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import ToDecideBadge from "./ToDecideBadge";

/**
 * The top bar's one count of what waits for the person to decide (F133; Q-60 host offers, PRV-180 requests for
 * access): their sum, and a title and screen-reader text that name each kind. Fictional data.
 */

const waiting = vi.hoisted(() => ({ offers: 0, requests: 0 }));
vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, values?: { count: number }) => `${String(values?.count)} ${key}`,
    i18n: { resolvedLanguage: "en" },
  }),
}));
vi.mock("../features/threads", () => ({
  useHostOfferInbox: () => waiting.offers,
  openHostOffers: (offers: number) => Array.from({ length: offers }),
}));
vi.mock("../features/access", () => ({
  useRequestsWaiting: () => waiting.requests,
  requestsWaitingCount: (requests: number) => requests,
}));

function badge(offers: number, requests: number): string {
  waiting.offers = offers;
  waiting.requests = requests;
  return renderToString(createElement(ToDecideBadge));
}

describe("ToDecideBadge", () => {
  it("counts host offers and requests for access as one number and names both", () => {
    const html = badge(1, 2);
    expect(html).toMatch(/>3</);
    expect(html).toContain(`title="1 threads.inbox.badge and 2 access.requests.waiting"`);
    expect(html).toContain(`<span class="sr-only">1 threads.inbox.badge and 2 access.requests.waiting</span>`);
  });

  it("names only the kind that waits", () => {
    expect(badge(0, 2)).toContain(`title="2 access.requests.waiting"`);
    expect(badge(1, 0)).toContain(`title="1 threads.inbox.badge"`);
  });

  it("shows nothing while nothing waits", () => {
    expect(badge(0, 0)).toBe("");
  });
});
