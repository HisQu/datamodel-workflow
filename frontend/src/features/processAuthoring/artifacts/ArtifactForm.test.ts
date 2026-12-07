import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";
import type { ArtifactContent } from "../../../api/content/authoring/processContentDecoders";
import { MODELLING_ISSUE_SCHEMA } from "../../../api/content/workItemsApi";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import type { AuthoringOptions } from "../draft/authoringOptions";
import ArtifactForm from "./ArtifactForm";

const observed = vi.hoisted(() => ({ blockedBy: undefined as string | null | undefined }));

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../api/content/itemsApi", async (original) => ({ ...await original(), readItemShowing: vi.fn().mockResolvedValue({ projectIds: ["fictional-project"], ownProjectId: "fictional-project" }) }));
vi.mock("../draft/useDefinitionCheck", () => ({ useDefinitionCheck: () => ({ status: "checking" }) }));
vi.mock("../draft/DefinitionPanel", () => ({ default: () => null, CheckSummary: () => null }));
vi.mock("../draft/FieldProblems", () => ({ default: () => null }));
vi.mock("../similar/SimilarItemsPanel", () => ({ default: () => null }));
vi.mock("../draft/AddToChangeSet", () => ({ default: (props: { blockedBy: string | null }) => { observed.blockedBy = props.blockedBy; return null; } }));

const ITEM_ID = "01a24e00-0000-7000-8000-00000000155e";
const options = { projectId: "fictional-project", items: [] } as unknown as AuthoringOptions;
const issue = (reason: string): ArtifactContent => ({
  kind: "artifact", name: "Witness of the act", description: "A fictional gap.", media_type: "application/json", schema: MODELLING_ISSUE_SCHEMA, derived_from: [],
  content: { problem: "No witness role.", occurrences: [], cqs: [], resolution: { reason, evidence: [`${ITEM_ID}@${"a".repeat(40)}`] } },
});
const render = (content: ArtifactContent) => {
  renderToStaticMarkup(withWorkspace(createElement(MemoryRouter, null, createElement(ArtifactForm, { projectId: "fictional-project", options, base: { reference: `${ITEM_ID}@${"b".repeat(40)}`, itemId: ITEM_ID, content } }))));
  return observed.blockedBy;
};

// Spec: J-XD1 A (a resolution needs a reason and evidence), round 3 R1-06: the form does not send what the server refuses.
describe("a data model issue's form", () => {
  it("blocks saving a resolution with a blank reason, and saves it once the reason is given", () => {
    expect(render(issue(" "))).toBe("authoring.artifact.issue.resolutionUnfinished");
    expect(render(issue("Modelled as the witness role."))).toBeNull();
  });
});
