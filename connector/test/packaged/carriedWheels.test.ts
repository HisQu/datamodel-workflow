

import { describe, expect, it } from "vitest";
import fs from "node:fs";

interface CarriedWheelsModule {
  readonly missingToolWheels: (manifestText: string, carriedFileNames: readonly string[], options: { readonly withoutGitWheels: boolean }) => readonly string[];
}

const { missingToolWheels } = (await import(new URL("../../scripts/carried-wheels.mjs", import.meta.url).href)) as CarriedWheelsModule;

const manifest = `
[[packages]]
name = "dmw-fictional-embedding"
version = "0.5.1"
git = "ssh://git@example.org/fictional/embedding.git"
commit = "${"a".repeat(40)}"
sha256 = "${"b".repeat(64)}"

[[packages]]
name = "dmw-fictional-corpus"
version = "0.2.0"
path = "tools/fictional-corpus"
sha256 = "${"c".repeat(64)}"
`;

// Spec: #206, connector-release.md RE-2: a release carries a wheel of every first-party package the
// library's tools pin (scripts/tool_wheels.toml), in the pinned version, or its build stops. Only a
// build that says it is none (`--without-git-wheels`) may lack the Git packages' wheels.
describe("the wheels a connector build carries", () => {
  it("names each pinned package the build carries no wheel of in the pinned version", () => {
    const both = ["dmw_fictional_embedding-0.5.1-py3-none-any.whl", "dmw_fictional_corpus-0.2.0-py3-none-any.whl"];
    expect(missingToolWheels(manifest, both, { withoutGitWheels: false })).toEqual([]);
    expect(missingToolWheels(manifest, [both[1] ?? ""], { withoutGitWheels: false })).toEqual(["dmw-fictional-embedding==0.5.1"]);
    expect(missingToolWheels(manifest, ["dmw_fictional_embedding-0.5.0-py3-none-any.whl", both[1] ?? ""], { withoutGitWheels: false })).toEqual(["dmw-fictional-embedding==0.5.1"]);
  });

  it("lets a build that is no release lack the Git packages' wheels, never this repository's", () => {
    expect(missingToolWheels(manifest, ["dmw_fictional_corpus-0.2.0-py3-none-any.whl"], { withoutGitWheels: true })).toEqual([]);
    expect(missingToolWheels(manifest, [], { withoutGitWheels: true })).toEqual(["dmw-fictional-corpus==0.2.0"]);
  });

  it("checks the shipped manifest: today's release must carry embedding", () => {
    const shipped = fs.readFileSync(new URL("../../../scripts/tool_wheels.toml", import.meta.url), "utf8");
    expect(missingToolWheels(shipped, [], { withoutGitWheels: false })).toContain("embedding==0.5.1");
  });
});
