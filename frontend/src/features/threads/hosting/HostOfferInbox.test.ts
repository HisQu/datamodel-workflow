import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { createElement } from "react";
import { renderToString } from "react-dom/server";
import { createMemoryRouter, RouterProvider } from "react-router";
import { describe, expect, it, vi } from "vitest";
import type { IncomingHostOffer } from "../../../api/threads/threadDecoders";
import HostOfferInbox from "./HostOfferInbox";

const THREAD = "0192f0c6-0000-7000-8000-00000000000a";
const LATER = "2099-01-01T00:00:00Z";

function item(offerId: string, state: IncomingHostOffer["state"]): IncomingHostOffer {
  return {
    offerId,
    threadId: THREAD,
    fromUser: "0192f0c6-0000-7000-8000-0000000000a1",
    toUser: "0192f0c6-0000-7000-8000-0000000000b2",
    state,
    expiresAt: LATER,
    projectId: "0192f0c6-0000-7000-8000-0000000000c1",
    threadTitle: "Annotate the fictional entry",
    fromDisplayName: "Ada Fictional",
    takerRefusal: null,
    toDisplayName: "Bo Fictional",
  };
}

const inbox = vi.hoisted(() => ({ offers: [] as IncomingHostOffer[] }));
vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, values?: Record<string, string>) => `${key} ${JSON.stringify(values ?? {})}`,
    i18n: { resolvedLanguage: "en" },
  }),
}));
vi.mock("./incomingHostOffers", () => ({
  useHostOfferInbox: () => inbox,
  openHostOffers: (value: typeof inbox) => value.offers,
}));

function rendered(): string {
  const router = createMemoryRouter([{ path: "*", element: createElement(HostOfferInbox) }]);
  return renderToString(withWorkspace(createElement(RouterProvider, { router }), router));
}

describe("HostOfferInbox", () => {
  // F55: a request for your role waits here too; it opens the Thread, whose hosting line hands it over.
  it("names who asks for your role and opens the Thread, and keeps an offer opening the offer", () => {
    inbox.offers = [item("offer-1", "pending"), item("request-1", "requested")];
    const html = rendered();
    expect(html).toContain(`threads.inbox.hostOffer {&quot;from&quot;:&quot;Ada Fictional&quot;`);
    expect(html).toContain(`href="/threads/${THREAD}/host-offers/offer-1"`);
    expect(html).toContain(`threads.inbox.hostRequest {&quot;from&quot;:&quot;Bo Fictional&quot;`);
    expect(html).toContain(`href="/threads/${THREAD}"`);
  });
});
