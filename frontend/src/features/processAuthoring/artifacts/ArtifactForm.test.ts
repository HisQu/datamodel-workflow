// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { describe, expect, it, vi } from "vitest";
import type { AccessDecisions } from "../../../api/access/decisions";
import type { ArtifactContent } from "../../../api/content/authoring/processContentDecoders";
import { MODELLING_ISSUE_SCHEMA } from "../../../api/content/workItemsApi";
import { inChosenProject } from "../../../projects/projectContextFixture";
import { SessionContext, type SessionContextValue } from "../../../session/sessionContext";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import type { AuthoringOptions } from "../draft/authoringOptions";
import ArtifactForm from "./ArtifactForm";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../api/content/itemsApi", async (original) => ({
  ...(await original()),
  readItemShowing: vi.fn().mockResolvedValue({ projectIds: ["fictional-project"], ownProjectId: "fictional-project" }),
}));
vi.mock("../../../api/content/reviewsApi", () => ({
  getReview: vi.fn().mockResolvedValue({ reviewSubject: { threadId: "fictional-thread" } }),
}));
vi.mock("../draft/useDefinitionCheck", () => ({ useDefinitionCheck: () => ({ status: "checking" }) }));
vi.mock("../draft/DefinitionPanel", () => ({ default: () => null, CheckSummary: () => null }));
vi.mock("../similar/SimilarItemsPanel", () => ({ default: () => null }));

const PROPOSING: AccessDecisions = new Map([
  ["propose_change", { refusal: null, concern: null, remedy: null, projectId: "fictional-project" }],
]);
const ITEM_ID = "01a24e00-0000-7000-8000-00000000155e";
const options = { projectId: "fictional-project", items: [] } as unknown as AuthoringOptions;
const issue = (reason: string): ArtifactContent => ({
  kind: "artifact",
  name: "Witness of the act",
  description: "A fictional gap.",
  media_type: "application/json",
  schema: MODELLING_ISSUE_SCHEMA,
  derived_from: [],
  content: {
    problem: "No witness role.",
    occurrences: [],
    cqs: [],
    resolution: { reason, evidence: [`${ITEM_ID}@${"a".repeat(40)}`] },
  },
});

/** Opens the issue's form, presses its save control, and says whether it sent anything to the server. */
async function pressSave(content: ArtifactContent): Promise<boolean> {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  // The server as the form meets it: reads answer empty; a write is what saving sends.
  const server = vi.fn((_url: string, init?: RequestInit) =>
    Promise.resolve(Response.json(init?.method === undefined || init.method === "GET" ? { items: [] } : {})),
  );
  vi.stubGlobal("fetch", server);
  const container = document.createElement("div");
  const root = createRoot(container);
  const form = createElement(ArtifactForm, {
    projectId: "fictional-project",
    options,
    base: { reference: `${ITEM_ID}@${"b".repeat(40)}`, itemId: ITEM_ID, content },
  });
  const signedIn = {
    session: { status: "signedIn", session: { account: { userId: "fictional-user" } } },
  } as unknown as SessionContextValue;
  const router = createMemoryRouter([
    { path: "/", element: createElement(SessionContext.Provider, { value: signedIn }, form) },
  ]);
  try {
    await act(async () => {
      await Promise.resolve();
      root.render(
        inChosenProject(
          withWorkspace(createElement(RouterProvider, { router }), router),
          "fictional-project",
          PROPOSING,
        ),
      );
    });
    const save = [...container.querySelectorAll("button")].find(
      (button) => button.textContent === "authoring.changeSet.add",
    );
    expect(save).toBeDefined();
    await act(async () => {
      save?.click();
      await Promise.resolve();
      await Promise.resolve();
    });
    return server.mock.calls.some(([, init]) => init?.method !== undefined && init.method !== "GET");
  } finally {
    await act(async () => {
      await Promise.resolve();
      root.unmount();
    });
    vi.unstubAllGlobals();
  }
}

// Spec: J-XD1 A (a resolution needs a reason and evidence), round 3 R1-06: the form does not send what the server refuses.
describe("a data model issue's form", () => {
  it("sends nothing when save is pressed with a blank reason, and sends the change set once the reason is given", async () => {
    expect(await pressSave(issue(" "))).toBe(false);
    expect(await pressSave(issue("Modelled as the witness role."))).toBe(true);
  });
});
