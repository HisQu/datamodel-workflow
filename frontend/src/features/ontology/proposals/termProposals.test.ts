import { afterEach, describe, expect, it, vi } from "vitest";
import { commitPatches } from "../../../api/content/changeSetsApi";
import { getItemVersionById } from "../../../api/content/itemsApi";
import type { TermDetails } from "../../../api/content/ontologyApi";
import { UiErrorException } from "../../../errors/uiError";
import { proposeTermEdits } from "./termProposals";

vi.mock("../../../api/content/changeSetsApi", () => ({
  commitPatches: vi.fn(() => Promise.resolve()),
  proposeChangeSet: vi.fn(),
  readChangeSetHead: vi.fn(() => Promise.resolve("head-commit")),
}));
vi.mock("../../../api/content/itemsApi", () => ({ getItemVersionById: vi.fn() }));

const TERM = "https://example.invalid/fictional#Letter";
const DETAILS: TermDetails = {
  version: "content@1",
  term: { iri: TERM, kind: "class", labels: [], definition: null, parents: [], domain: [], range: [], module: "own@shown" },
  declaredIn: ["own@shown"],
  labels: [],
  definitions: [],
  children: [],
  restrictions: [],
  turtle: "",
  usage: [],
};
const ADD = [{ kind: "addLabel", text: "Charter", language: "en" }] as const;
const EXISTING = { kind: "existing", changeSetId: "fictional-change-set" } as const;
const basedOn = () => vi.mocked(commitPatches).mock.calls[0]?.[2][0]?.basedOn;

afterEach(() => {
  vi.clearAllMocks();
});

describe("term edits added to an open change set (content.md D-17)", () => {
  it("apply to the module as the change set's head holds it, so its earlier edits stay", async () => {
    vi.mocked(getItemVersionById).mockResolvedValue({ reference: "own@at-head", itemId: "own", kind: "ontology_module", name: "Own", text: "", textIsTurtle: true, definition: null });
    await proposeTermEdits("fictional", DETAILS, ADD, EXISTING, new Set(["own@shown"]));
    expect(getItemVersionById).toHaveBeenCalledWith("fictional", "own", "head-commit");
    expect(basedOn()).toBe("at-head");
  });

  it("apply to the version shown when the head no longer holds the module, so the server says why", async () => {
    vi.mocked(getItemVersionById).mockRejectedValue(
      new UiErrorException({
        kind: "problem",
        problem: { type: "urn:dmw:error:resource_not_found", title: "", status: 404, detail: "", instance: "/", code: "resource_not_found", requestId: "", details: { resource_kind: "item" } },
      }),
    );
    await proposeTermEdits("fictional", DETAILS, ADD, EXISTING, new Set(["own@shown"]));
    expect(basedOn()).toBe("shown");
  });
});
