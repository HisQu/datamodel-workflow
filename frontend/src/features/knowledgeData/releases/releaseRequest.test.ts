import { describe, expect, it } from "vitest";
import type { AcceptedChoice } from "../datasets/acceptedResults";
import {
  partComplete,
  readReleaseRequest,
  releaseRequestOutput,
  requestWithPart,
  type ReleaseDraft,
  type ReleaseRequest,
} from "./releaseRequest";

const DRAFT: ReleaseDraft = {
  modelVersion: "a".repeat(40),
  overrides: new Map(),
  title: " Fictional – ü ",
  licence: "CC-BY-4.0",
  description: "",
  toResearchSpace: true,
};
const CHOICE = { source: "t#3", lineage: "t#3", defaultIncluded: true, replaces: [] } as unknown as AcceptedChoice;
const LEFT_OUT = { source: "t#4", lineage: "t#4", defaultIncluded: false, replaces: [] } as unknown as AcceptedChoice;

describe("the release request, part by part (ADR-0026 slice 3b)", () => {
  it("starts with what, then each later part keeps what came before and fills its own", () => {
    const what = requestWithPart("what", DRAFT, [CHOICE, LEFT_OUT], null, 2, []);
    expect(what).toEqual({
      model_version: DRAFT.modelVersion,
      members: ["t#3"],
      expected_latest_version: 2,
      metadata: null,
      publish_to_researchspace: null,
    });
    const metadata = requestWithPart("metadata", { ...DRAFT, modelVersion: "b".repeat(40) }, [], what, 9, [
      "fictional",
    ]);
    expect(metadata).toEqual({
      ...what,
      metadata: { title: "Fictional – ü", licence: "CC-BY-4.0", description: "", keywords: ["fictional"] },
    });
    expect(requestWithPart("where", { ...DRAFT, toResearchSpace: false }, [], metadata, 9, [])).toEqual({
      ...metadata,
      publish_to_researchspace: false,
    });
    expect(requestWithPart("metadata", DRAFT, [], null, 0, [])).toBeNull();
  });

  it("asks each part for its own fields only", () => {
    expect(partComplete("what", DRAFT, [])).toBe(false);
    expect(partComplete("what", { ...DRAFT, modelVersion: null }, ["t#3"])).toBe(false);
    expect(partComplete("metadata", { ...DRAFT, licence: " " }, [])).toBe(false);
    expect(partComplete("where", DRAFT, [])).toBe(true);
  });

  it("answers with the digest the server computes for the same value", async () => {
    const request: ReleaseRequest = {
      model_version: "a".repeat(40),
      members: ["t#3"],
      expected_latest_version: 0,
      metadata: { title: "Fictional – ü", licence: "CC-BY-4.0", description: "", keywords: [] },
      publish_to_researchspace: true,
    };
    const output = await releaseRequestOutput(request);
    // `jcs_digest` of the same value in dmw.kernel.json_forms.rfc8785.
    expect(output?.output_kind === "value" ? output.digest : null).toBe(
      "sha256-jcs:3ddf420affb2d6d9f97b5d92777e96840435f7ad99ed4cd2cf6010d0929e588f",
    );
    expect(readReleaseRequest(output)).toEqual(request);
    expect(
      readReleaseRequest({ output_kind: "value", value_kind: "text", value: "x", digest: "sha256-jcs:0" }),
    ).toBeNull();
  });
});
