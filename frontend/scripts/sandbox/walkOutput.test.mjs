import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { complain, cut, hidePasswords, jsonText, say, writeVerdict } from "./walkOutput.ts";

// Spec: the walk tool's contract (orchestrator, 21 Dec): "nothing a walk writes carries a password". Every text the
// driver writes passes walkOutput.ts, which hides each password of the seed's accounts whatever carried it, before any
// cut or serialisation, longest first; no other driver file writes text. Fictional marker passwords only.
const TYPED = "Fictional-0a1b2c3d-Walk!";
const OTHER = "Fictional-4e5f6a7b-Walk!";
// One password inside another: the longer one must go whole.
const SHORT = "Kx7-Fictional";
const LONG = "Kx7-Fictional-Longer-Walk!";
// JSON escapes these characters, so a password holding them changes when serialised.
const ESCAPED = 'Fict"ional\\Walk';
hidePasswords([TYPED, OTHER, SHORT, LONG, ESCAPED]);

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

  it("hides a longer password whole, though a shorter one sits inside it", () => {
    const text = written(`typed ${LONG} and ${SHORT}`, say);

    expect(text).toBe("typed @password and @password\n");
  });

  it("cuts a text only after its passwords are hidden, so no part of one is left at the cut", () => {
    const shown = cut(`${"x".repeat(290)}${TYPED}`, 300);

    expect(shown).toBe(`${"x".repeat(290)}@password`);
    expect(shown).not.toContain(TYPED.slice(0, 6));
  });

  it("serialises a value only after its passwords are hidden, so escaping never hides one from the search", () => {
    const text = jsonText([`input: ${ESCAPED}`, { error: `fill "${TYPED}"` }]);

    expect(text).not.toContain(JSON.stringify(ESCAPED).slice(1, -1));
    expect(JSON.parse(text)).toEqual(["input: @password", { error: 'fill "@password"' }]);
  });

  it("writes walk.json with every string of the verdict hidden", () => {
    const out = fs.mkdtempSync(path.join(os.tmpdir(), "walk-verdict-"));
    try {
      writeVerdict(out, {
        segments: [{ person: "member", actions: 3, completed: 1, failed: { action: 2, error: `fill "${TYPED}"` } }],
        failed: `walk stopped near ${OTHER}`,
      });
      const text = fs.readFileSync(path.join(out, "walk.json"), "utf8");

      expect(text).not.toContain(TYPED);
      expect(text).not.toContain(OTHER);
      expect(JSON.parse(text).segments[0].failed.error).toBe('fill "@password"');
    } finally {
      fs.rmSync(out, { recursive: true });
    }
  });
});

describe("where the driver writes", () => {
  const folder = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"));
  const sources = Object.fromEntries(
    fs
      .readdirSync(folder)
      .filter((name) => name.endsWith(".ts"))
      .map((name) => [name, fs.readFileSync(path.join(folder, name), "utf8")]),
  );

  it("reads every file of the driver", () => {
    expect(Object.keys(sources)).toEqual(
      expect.arrayContaining(["drive.ts", "walk.ts", "walkActions.ts", "walkFormat.ts", "walkOutput.ts"]),
    );
  });

  it("writes stdout and stderr only through walkOutput.ts, and never through the console", () => {
    for (const [name, source] of Object.entries(sources)) {
      expect(source, name).not.toMatch(/\bconsole\./);
      if (name !== "walkOutput.ts") expect(source, name).not.toMatch(/process\.std(out|err)/);
    }
  });

  it("reaches the file system only through `fs` by that name, never through another handle to it", () => {
    for (const [name, source] of Object.entries(sources)) {
      expect(source, name).not.toMatch(/=\s*fs\b|\bfs\[|\bfs\.promises|createWriteStream|appendFile|node:fs\/promises/);
      for (const imported of source.match(/^import .* from "(node:)?fs"/gm) ?? [])
        expect(imported, name).toBe('import fs from "node:fs"');
    }
  });

  it("writes two files of text: a clipped shot's metadata, and walk.json through the boundary", () => {
    const writes = Object.entries(sources).flatMap(([name, source]) =>
      (source.match(/fs\.\w*[wW]rite\w*\([^;]*;/gs) ?? []).map((call) => [name, call]),
    );

    expect(writes).toHaveLength(2);
    const [shot, verdict] = [
      writes.find(([name]) => name === "walkActions.ts"),
      writes.find(([name]) => name === "walkOutput.ts"),
    ];
    // A clipped shot's metadata: its selector, bounds and viewport only.
    expect(shot?.[1]).toMatch(/\{ selector: clip, bounds, viewport: page\.viewportSize\(\) \}/);
    // The verdict, every string hidden.
    expect(verdict?.[1]).toMatch(/"walk\.json"\), jsonText\(verdict\)\)/);
    // drive.ts hands its verdict to that boundary.
    expect(sources["drive.ts"]).toMatch(/writeVerdict\(values\.out, \{/);
  });
});
