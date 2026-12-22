import { createElement } from "react";
import { renderToString } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import ThreadsSidebar from "./ThreadsSidebar";

/**
 * What waits for the person to decide belongs to no project (Q-60, PRV-180): without a chosen project the Runs
 * sidebar shows those cards and nothing else, as the page says what to do (TR-A2-02). Fictional data only.
 */

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: null }) }));
vi.mock("../../../projects/members/useMemberNames", () => ({
  useMemberNames: () => ({ members: [], currentUserId: null, nameOf: (id: string) => id }),
}));
vi.mock("../../profile", () => ({ useUserPreferences: () => ({ preferences: { runsOrder: "started" } }) }));
vi.mock("../hosting/HostOfferInbox", () => ({ default: () => "Fictional host offers" }));
vi.mock("../../access", () => ({ RequestsWaitingCard: () => "Fictional requests for access" }));

it("shows the cards of what waits to be decided without a chosen project, and no Runs, search or New", () => {
  const html = renderToString(createElement(MemoryRouter, null, createElement(ThreadsSidebar)));
  expect(html).toContain("Fictional host offers");
  expect(html).toContain("Fictional requests for access");
  expect(html).not.toContain("threads.search.label");
  expect(html).not.toContain("threads.prepare.run.newThread");
});
