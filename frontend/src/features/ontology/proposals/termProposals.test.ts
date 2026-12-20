import { afterEach, describe, expect, it, vi } from "vitest";
import { getItemVersionById } from "../../../api/content/itemsApi";
import type { TermDetails } from "../../../api/content/ontologyApi";
import { UiErrorException } from "../../../errors/uiError";
import { termEditCommit } from "./termProposals";

vi.mock("../../../api/content/itemsApi", () => ({ getItemVersionById: vi.fn() }));

const TERM = "https://example.invalid/fictional#Letter";
const DETAILS: TermDetails = {
  version: "content@1",
  term: {
    iri: TERM,
    kind: "class",
    labels: [],
    definitions: [],
    parents: [],
    domain: [],
    range: [],
    module: "own@shown",
    deprecated: false,
    replacedBy: [],
  },
  declaredIn: ["own@shown"],
  labels: [],
  definitions: [],
  children: [],
  restrictions: [],
  turtle: "",
  usage: [],
};
const ADD = [{ kind: "addLabel", text: "Charter", language: "en" }] as const;
const basedOn = async (head: string | null) => {
  const [edit] = await termEditCommit("fictional", DETAILS, ADD, new Set(["own@shown"]))(head);
  return edit?.operation === "patch_rdf" ? edit.based_on : undefined;
};

afterEach(() => {
  vi.clearAllMocks();
});

describe("term edits added to an open change set (content.md D-17)", () => {
  it("apply to the module version shown in a new change set", async () => {
    expect(await basedOn(null)).toBe("shown");
    expect(getItemVersionById).not.toHaveBeenCalled();
  });

  it("apply to the module as the change set's head holds it, so its earlier edits stay", async () => {
    vi.mocked(getItemVersionById).mockResolvedValue({
      reference: "own@at-head",
      itemId: "own",
      kind: "ontology_module",
      name: "Own",
      text: "",
      textIsTurtle: true,
      definition: null,
      markdown: null,
    });
    expect(await basedOn("head-commit")).toBe("at-head");
    expect(getItemVersionById).toHaveBeenCalledWith("fictional", "own", "head-commit");
  });

  it("apply to the version shown when the head no longer holds the module, so the server says why", async () => {
    vi.mocked(getItemVersionById).mockRejectedValue(
      new UiErrorException({
        kind: "problem",
        problem: {
          type: "urn:dmw:error:resource_not_found",
          title: "",
          status: 404,
          detail: "",
          instance: "/",
          code: "resource_not_found",
          requestId: "",
          details: { resource_kind: "item" },
        },
      }),
    );
    expect(await basedOn("head-commit")).toBe("shown");
  });
});
