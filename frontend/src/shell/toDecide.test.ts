import { createElement } from "react";
import { renderToString } from "react-dom/server";
import { expect, it, vi } from "vitest";
import type { SidebarSectionId } from "./appSections";
import { useSidebarOutsideProject } from "./toDecide";

/**
 * A tab outside every project has a sidebar only for what waits for the person to decide, which belongs to no project
 * (Q-60, PRV-180): the Runs one, while something waits. With nothing waiting the window looks as before. Fictional.
 */

const waiting = vi.hoisted(() => ({ offers: 0, requests: 0 }));
vi.mock("../features/threads", () => ({
  useHostOfferInbox: () => waiting.offers,
  openHostOffers: (offers: number) => Array.from({ length: offers }),
}));
vi.mock("../features/access", () => ({
  useRequestsWaiting: () => waiting.requests,
  requestsWaitingCount: (requests: number) => requests,
}));

function outside(section: SidebarSectionId | null, offers: number, requests: number): string {
  waiting.offers = offers;
  waiting.requests = requests;
  const Probe = () => String(useSidebarOutsideProject(section));
  return renderToString(createElement(Probe));
}

it("shows the Runs sidebar outside a project only while a request or an offer waits, and no other section's", () => {
  expect(outside("threads", 0, 1)).toBe("true");
  expect(outside("threads", 1, 0)).toBe("true");
  expect(outside("threads", 0, 0)).toBe("false");
  expect(outside("sources", 1, 1)).toBe("false");
  expect(outside(null, 1, 1)).toBe("false");
});
