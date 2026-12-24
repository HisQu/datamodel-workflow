import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { decodeProcessItemContent, type LabelListContent } from "../../../api/content/authoring/processContentDecoders";
import type { CommitBuilder } from "../../changeSets/changeSetChoice";
import type { DefinitionCheck } from "../draft/useDefinitionCheck";
import LabelListForm from "./LabelListForm";
import { listProjectItems } from "../../../api/content/authoring/processAuthoringApi";

interface ObservedForm {
  check: DefinitionCheck;
  content: unknown;
  itemId: string | null;
  commits: (() => readonly CommitBuilder[]) | null;
  blockedBy: string | null;
}

const observed = vi.hoisted<ObservedForm>(() => ({
  check: {
    status: "checked",
    problems: [],
    plans: null,
    declaredInputs: null,
    inputFills: null,
    shapes: { status: "checked", shapes: null },
  },
  content: null,
  itemId: null,
  commits: null,
  blockedBy: null,
}));

// The edited item is the project's own: it is replaced, not copied (`GET /content/items/{ref}/projects`).
vi.mock("../../../api/content/itemsApi", async (original) => ({
  ...(await original()),
  readItemShowing: vi.fn().mockResolvedValue({ projectIds: ["fictional-project"], ownProjectId: "fictional-project" }),
}));
vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../draft/useDefinitionCheck", () => ({
  useDefinitionCheck: (_project: string, content: unknown, itemId: string | null) => {
    observed.content = content;
    observed.itemId = itemId;
    return observed.check;
  },
}));
vi.mock("../draft/UnsavedDraftGuard", () => ({ default: () => null }));
vi.mock("../draft/DefinitionPanel", () => ({ default: () => null }));
vi.mock("../draft/FieldProblems", () => ({ default: () => null }));
vi.mock("../draft/AddToChangeSet", () => ({
  default: (props: { commits: () => readonly CommitBuilder[]; blockedBy: string | null }) => {
    observed.commits = props.commits;
    observed.blockedBy = props.blockedBy;
    return null;
  },
}));

const ITEM_ID = "0192f0e2-aaaa-7000-8000-000000000001";
const BLOB = "a".repeat(40);
const CONTENT: LabelListContent = {
  kind: "label_list",
  name: "Fictional corpus labels",
  description: "For fictional letters.",
  labels: [
    {
      key: "person",
      name: "Person",
      description: "A named individual.",
      guidelines: "Mark **names** only.\nLeave titles out.",
      examples: ["Ada\nFictional", "Bo Fictional"],
      ontology_terms: ["urn:fictional:Person", "https://example.invalid/Actor"],
    },
    { key: "place", name: "Place", description: "", guidelines: "", examples: [], ontology_terms: [] },
  ],
};

beforeEach(() => {
  observed.check = {
    status: "checked",
    problems: [],
    plans: null,
    declaredInputs: null,
    inputFills: null,
    shapes: { status: "checked", shapes: null },
  };
  observed.content = null;
  observed.commits = null;
  vi.unstubAllGlobals();
});

describe("label-list authoring", () => {
  it.each<DefinitionCheck>([
    { status: "checking" },
    { status: "failed", error: { kind: "serverUnreachable" } },
    {
      status: "checked",
      problems: [
        {
          path: "content.label_list.labels",
          message: "label keys must be unique",
          check: null,
          limit: null,
          rule: null,
        },
      ],
      plans: null,
      declaredInputs: null,
      inputFills: null,
      shapes: { status: "checked", shapes: null },
    },
  ])("blocks saving until the current server check passes: $status", (check) => {
    observed.check = check;
    renderToStaticMarkup(createElement(LabelListForm, { projectId: "fictional-project", base: null }));
    expect(observed.blockedBy).toBe("authoring.labelList.blocked");
    expect(observed.content).toEqual({ kind: "label_list", name: "", description: "", labels: [] });
    expect(observed.itemId).toBeNull();
  });

  // A new item's save, across edits, is checked on the live form in authoringRoundTrip.test.ts.
  it("lets a new item be saved once the current server check passes", () => {
    renderToStaticMarkup(createElement(LabelListForm, { projectId: "fictional-project", base: null }));
    expect(observed.blockedBy).toBeNull();
  });

  it("round-trips every field into a replacement based on the version opened", async () => {
    const decoded = decodeProcessItemContent("label_list", CONTENT);
    if (decoded?.kind !== "label_list") throw new Error("fixture");
    const html = renderToStaticMarkup(
      createElement(LabelListForm, {
        projectId: "fictional-project",
        base: { reference: `${ITEM_ID}@${BLOB}`, itemId: ITEM_ID, content: decoded.definition },
      }),
    );
    expect(observed.content).toEqual(CONTENT);
    expect(observed.itemId).toBe(ITEM_ID);
    expect(html).toContain("Ada\nFictional");
    expect(html).toContain("urn:fictional:Person");
    expect(html).toContain("https://example.invalid/Actor");
    expect(html).toContain("authoring.labelList.moveUp");
    expect(html).toContain("authoring.labelList.removeLabel");
    const build = observed.commits?.()[0];
    expect(await build?.(null)).toEqual([{ operation: "replace", item_id: ITEM_ID, based_on: BLOB, content: CONTENT }]);
  });

  // Spec: content.md D-17: the version the person read, so the server refuses where the change set holds another.
  it("bases an edit on the version opened, whatever the selected change set holds", async () => {
    const headBlob = "b".repeat(40);
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          Response.json({ total_item_count: 1, items: [{ item_id: ITEM_ID, reference: `${ITEM_ID}@${headBlob}` }] }),
        ),
    );
    renderToStaticMarkup(
      createElement(LabelListForm, {
        projectId: "fictional-project",
        base: { reference: `${ITEM_ID}@${BLOB}`, itemId: ITEM_ID, content: CONTENT },
      }),
    );
    const build = observed.commits?.()[0];
    expect(await build?.("c".repeat(40))).toEqual([
      { operation: "replace", item_id: ITEM_ID, based_on: BLOB, content: CONTENT },
    ]);
  });

  // The version it saved there is named by the save (draft/savedTwice.test.ts).
  it("replaces a new item already saved in the chosen change set", async () => {
    const headBlob = "b".repeat(40);
    const { itemEditAt } = await import("../draft/itemEdits");
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          Response.json({ total_item_count: 1, items: [{ item_id: ITEM_ID, reference: `${ITEM_ID}@${headBlob}` }] }),
        ),
    );
    expect(await itemEditAt("fictional-project", "c".repeat(40), { itemId: ITEM_ID, base: null }, CONTENT)).toEqual({
      operation: "replace",
      item_id: ITEM_ID,
      based_on: null,
      content: CONTENT,
    });
  });

  it("opens authoring with no existing content, without hiding other missing resources", async () => {
    const missing = (resource: string) =>
      Response.json(
        { status: 404, code: "resource_not_found", details: { resource_kind: resource } },
        { status: 404, headers: { "Content-Type": "application/problem+json" } },
      );
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce(missing("project_content"))
        .mockResolvedValueOnce(missing("project"))
        .mockResolvedValueOnce(missing("project_content")),
    );
    expect(await listProjectItems("fictional-project", null)).toEqual({ version: null, items: [] });
    await expect(listProjectItems("fictional-project", null)).rejects.toThrow();
    await expect(listProjectItems("fictional-project", "a".repeat(40))).rejects.toThrow();
  });
});
