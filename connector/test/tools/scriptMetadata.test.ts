import { describe, expect, it } from "vitest";

import { readScriptMetadata } from "../../src/tools/python/scriptMetadata.js";

function tool(block: string): string {
  return `# /// dmw-tool\n# format = "dmw-tool/1"\n# ///\n${block}\nprint("fictional")\n`;
}

const pinned = '# /// script\n# requires-python = "==3.13.*"\n# dependencies = ["dmw-annual-reports==1.1.0", "pdfplumber[image]==0.11.10"]\n#\n# [tool.uv]\n# exclude-newer = "2026-10-01T00:00:00Z"\n# ///';

describe("a Python tool's script block (PEP 723)", () => {
  it("reads the pinned environment a tool declares", () => {
    expect(readScriptMetadata(tool(pinned))).toEqual({
      kind: "valid",
      metadata: {
        requiresPython: "==3.13.*",
        dependencies: ["dmw-annual-reports==1.1.0", "pdfplumber[image]==0.11.10"],
        excludeNewer: "2026-10-01T00:00:00Z",
      },
    });
  });

  it.each([
    ["no block", tool("")],
    ["a range instead of a pin", tool(pinned.replace("pdfplumber[image]==0.11.10", "pdfplumber>=0.11"))],
    ["no exclude-newer", tool(pinned.replace('# exclude-newer = "2026-10-01T00:00:00Z"\n', ""))],
    ["no requires-python", tool(pinned.replace('# requires-python = "==3.13.*"\n', ""))],
    ["an unclosed block", tool(pinned.replace("\n# ///", "\nprint(1)"))],
  ])("refuses a tool with %s", (_case, source) => {
    expect(readScriptMetadata(source).kind).toBe("invalid");
  });
});
