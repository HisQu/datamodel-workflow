import { createElement } from "react";
import { renderToString } from "react-dom/server";
import { createMemoryRouter, RouterProvider } from "react-router";
import { describe, expect, it, vi } from "vitest";
import type { WaitingScope } from "../../../api/access/accessRequestsApi";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import RequestsWaitingCard from "./RequestsWaitingCard";

/** PRV-180: where requests the person may grant wait, each opening the page that decides them. Fictional data. */

const CHRONICLE = "0192f0c6-0000-7000-8000-0000000000c1";
const shown = vi.hoisted(() => ({ scopes: [] as WaitingScope[] }));
vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, values?: Record<string, unknown>) => `${key} ${JSON.stringify(values ?? {})}`,
  }),
}));
vi.mock("./requestsWaiting", () => ({ useRequestsWaiting: () => shown.scopes }));

function rendered(): string {
  const router = createMemoryRouter([{ path: "*", element: createElement(RequestsWaitingCard) }]);
  return renderToString(withWorkspace(createElement(RouterProvider, { router }), router));
}

describe("RequestsWaitingCard", () => {
  it("opens a project's Access page and Administration › Accounts, saying how many wait in each", () => {
    shown.scopes = [
      { projectId: CHRONICLE, projectName: "Fictional chronicle", waiting: 2 },
      { projectId: null, waiting: 1 },
    ];
    const html = rendered();
    expect(html).toContain(`access.requests.title`);
    expect(html).toContain(`href="/p/${CHRONICLE}/settings/access"`);
    expect(html).toContain(
      `access.requests.inProject {&quot;count&quot;:2,&quot;project&quot;:&quot;Fictional chronicle&quot;}`,
    );
    expect(html).toContain(`href="/administration/accounts"`);
    expect(html).toContain(`access.requests.forInstallation {&quot;count&quot;:1}`);
  });

  it("shows nothing while no request waits", () => {
    shown.scopes = [];
    expect(rendered()).toBe("");
  });
});
