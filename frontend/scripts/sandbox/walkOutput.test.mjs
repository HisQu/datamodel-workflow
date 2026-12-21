import fs from "node:fs";
import { describe, expect, it } from "vitest";
import { complain, hidePasswords, say, verdictText } from "./walkOutput.ts";

// Spec: #338 (S2's walk; the orchestrator, 21 Dec 22:41): no password of the seed's accounts leaves a walk. Every text
// it writes passes the two boundaries here (each stdout or stderr line, and walk.json), which hide it whatever carried
// it; drive.ts writes text nowhere else. Fictional marker passwords only.
const TYPED = "Fictional-0a1b2c3d-Walk!";
const OTHER = "Fictional-4e5f6a7b-Walk!";
hidePasswords([TYPED, OTHER]);

function written(line, boundary) {
  const out = [];
  boundary(line, (text) => out.push(text));
  return out.join("");
}

describe("what a walk writes", () => {
  it.each([
    ["a failed fill's message", `ACTION FAILED: locator.fill: value "${TYPED}" was not accepted`],
    ["a call log line", `  - fill("${TYPED}") on <input type="password">`],
    ["a page error line", `PAGE ERROR: could not keep ${OTHER}`],
    ["a console error line", `CONSOLE ERROR: ${TYPED} and ${OTHER}`],
  ])("hides every seed password in %s, on stdout and stderr", (_carrier, line) => {
    for (const boundary of [say, complain]) {
      const text = written(line, boundary);
      expect(text).not.toContain(TYPED);
      expect(text).not.toContain(OTHER);
      expect(text).toContain("@password");
    }
  });

  it("hides them in every string of the verdict it writes as walk.json", () => {
    const text = verdictText({
      segments: [{ person: "member", actions: 3, completed: 1, failed: { action: 2, error: `fill "${TYPED}"` } }],
      failed: `walk stopped near ${OTHER}`,
    });

    expect(text).not.toContain(TYPED);
    expect(text).not.toContain(OTHER);
    expect(JSON.parse(text).segments[0].failed.error).toBe('fill "@password"');
  });

  it("is the only way drive.ts writes text: no console, no direct stdout or stderr, and two file writes", () => {
    const driver = fs.readFileSync(new URL("./drive.ts", import.meta.url), "utf8");

    expect(driver).not.toMatch(/console\./);
    expect(driver).not.toMatch(/process\.std(out|err)/);
    const fileWrites = driver.match(/fs\.\w*[wW]rite\w*\([^;]*;/gs) ?? [];
    expect(fileWrites).toHaveLength(2);
    // A clipped shot's metadata: its selector, bounds and viewport only.
    expect(fileWrites[0]).toMatch(/\{ selector: clip, bounds, viewport: page\.viewportSize\(\) \}/);
    // The verdict, through its boundary.
    expect(fileWrites[1]).toMatch(/"walk\.json"\),\s*verdictText\(/);
  });
});
