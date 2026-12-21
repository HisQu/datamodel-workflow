import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import ts from "typescript";
import { describe, expect, it } from "vitest";
import { complain, cut, hidePasswords, jsonText, lines, say, writeVerdict } from "./walkOutput.ts";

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
// A password over two lines must go whole before a message is split into its lines.
const SPLIT = "Fict-4a5b\nional-Walk!";
hidePasswords([TYPED, OTHER, SHORT, LONG, ESCAPED, SPLIT]);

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

  it("splits a message into lines only after its passwords are hidden, so one over two lines goes whole", () => {
    expect(lines(`ACTION FAILED: kept ${SPLIT}\nCall log: done`)).toEqual([
      "ACTION FAILED: kept @password",
      "Call log: done",
    ]);
  });

  it("cuts a text only after its passwords are hidden, so no part of one is left at the cut", () => {
    const shown = cut(`${"x".repeat(290)}${TYPED}`, 300);

    expect(shown).toBe(`${"x".repeat(290)}@password`);
    expect(shown).not.toContain(TYPED.slice(0, 4));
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

// What a driver file imports and how it reaches the file system, the process's streams and the console, read from its
// syntax tree, so no spelling (a renamed import, an alias, a line break) hides a write.
const MODULES = new Set(["node:fs", "node:path", "node:util", "playwright-core"]);
const BANNED = new Set(["console", "globalThis", "require", "eval"]);

function reaches(source, file) {
  const tree = ts.createSourceFile(file, source, ts.ScriptTarget.Latest, true);
  const found = { imports: [], banned: [], fs: [], streams: [], process: [] };
  const visit = (node) => {
    if (ts.isImportDeclaration(node)) {
      const clause = node.importClause;
      found.imports.push({
        module: node.moduleSpecifier.text,
        name: clause?.name?.text,
        bindings: clause?.namedBindings?.getText(tree),
      });
      return;
    }
    if (ts.isCallExpression(node) && node.expression.kind === ts.SyntaxKind.ImportKeyword)
      found.banned.push("import()");
    if (ts.isIdentifier(node) && BANNED.has(node.text)) found.banned.push(node.text);
    if (ts.isIdentifier(node) && (node.text === "fs" || node.text === "process")) {
      const member = ts.isPropertyAccessExpression(node.parent) && node.parent.expression === node ? node.parent : null;
      if (member === null) found[node.text].push({ member: null, text: node.parent.getText(tree) });
      else {
        const call = ts.isCallExpression(member.parent) && member.parent.expression === member ? member.parent : null;
        found[node.text].push({ member: member.name.text, call: call?.getText(tree) ?? null });
      }
    }
    ts.forEachChild(node, visit);
  };
  visit(tree);
  return found;
}

describe("where the driver writes", () => {
  const folder = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"));
  const files = Object.fromEntries(
    fs
      .readdirSync(folder)
      .filter((name) => name.endsWith(".ts"))
      .map((name) => [name, reaches(fs.readFileSync(path.join(folder, name), "utf8"), name)]),
  );

  it("reads every file of the driver", () => {
    expect(Object.keys(files)).toEqual(
      expect.arrayContaining(["drive.ts", "walk.ts", "walkActions.ts", "walkFormat.ts", "walkOutput.ts"]),
    );
  });

  it("imports the file system only as `fs` from node:fs, and nothing that could write by another way", () => {
    for (const [name, found] of Object.entries(files)) {
      expect(found.banned, name).toEqual([]);
      for (const imported of found.imports) {
        if (imported.module.startsWith(".")) continue;
        expect(MODULES.has(imported.module), `${name} imports ${imported.module}`).toBe(true);
        if (imported.module === "node:fs") expect(imported, name).toEqual({ module: "node:fs", name: "fs" });
        if (imported.module === "node:util")
          expect(imported, name).toEqual({ module: "node:util", bindings: "{ parseArgs }" });
      }
    }
  });

  it("uses `fs` and `process` only by their own members, the streams only in walkOutput.ts", () => {
    for (const [name, found] of Object.entries(files)) {
      for (const use of found.fs)
        expect(["readFileSync", "readdirSync", "mkdirSync", "writeFileSync"], name).toContain(use.member);
      for (const use of found.process) {
        expect(["env", "exit", "stdout", "stderr"], name).toContain(use.member);
        if (name !== "walkOutput.ts") expect(["stdout", "stderr"], name).not.toContain(use.member);
      }
    }
  });

  it("writes two files of text: a clipped shot's metadata, and walk.json through the boundary", () => {
    const writes = Object.entries(files).flatMap(([name, found]) =>
      found.fs.filter((use) => use.member === "writeFileSync").map((use) => [name, use.call]),
    );

    expect(writes).toHaveLength(2);
    expect(writes).toEqual([
      // A clipped shot's metadata: its selector, bounds and viewport only.
      [
        "walkActions.ts",
        "fs.writeFileSync(`${file}.json`, JSON.stringify({ selector: clip, bounds, viewport: page.viewportSize() }))",
      ],
      // The verdict, every string hidden.
      ["walkOutput.ts", 'fs.writeFileSync(path.join(out, "walk.json"), jsonText(verdict))'],
    ]);
  });
});
