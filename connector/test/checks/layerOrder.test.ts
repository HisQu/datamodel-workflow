import fs from "node:fs";
import path from "node:path";

import { Linter, type Rule } from "eslint";
import { describe, expect, it } from "vitest";
import tseslint from "typescript-eslint";

import { temporaryDirectory } from "../support/fixtures.js";

interface BaselineEntry {
  readonly file: string;
  readonly imports: string;
  readonly reason: string;
}
interface LayerOrderOptions {
  readonly sourceRoot: string;
  readonly layers: readonly (readonly string[])[];
  readonly baseline: readonly BaselineEntry[];
}
interface LayerOrderModule {
  readonly layerOrderRule: Rule.RuleModule;
  readonly publicSurfaceRule: Rule.RuleModule;
  readonly assertBaselineFilesExist: (packageDirectory: string, options: LayerOrderOptions) => void;
}

const ruleModule = (await import(new URL("../../../scripts/eslint-layer-order.mjs", import.meta.url).href)) as LayerOrderModule;

const cwd = path.resolve("/layer-fixture");
const layers = [["routes"], ["gta", "hub"], ["protocol"]];
const vitestLoaders = ["mock", "doMock", "importActual", "importMock"];

function messagesOf(file: string, code: string, baseline: readonly BaselineEntry[] = [], siblings = "independent", declaredLayers = layers): string[] {
  const linter = new Linter({ cwd });
  const config: Linter.Config[] = [
    {
      files: ["**/*.{ts,tsx}"],
      languageOptions: { parser: tseslint.parser },
      plugins: { dmw: { rules: { "layer-order": ruleModule.layerOrderRule } } },
      rules: { "dmw/layer-order": ["error", { sourceRoot: "src", siblings, layers: declaredLayers, baseline }] },
    },
  ];
  return linter.verify(code, config, { filename: path.join(cwd, "src", file) }).map((message) => message.message);
}

describe("the layer order of a TypeScript package (ESLint dmw/layer-order)", () => {
  it("allows imports down the layers, inside a folder and of packages", () => {
    const code = 'import { a } from "../gta/a.js";\nimport { b } from "../../protocol/b.js";\nimport { c } from "./c.js";\nimport ws from "ws";\nexport const all = [a, b, c, ws];\n';
    expect(messagesOf("routes/acp/turn.ts", code)).toEqual([]);
  });

  it("reports an import up the layers, a sibling in the same layer and a dynamic import", () => {
    const code = 'import { a } from "../routes/a.js";\nimport { b } from "../hub/b.js";\nexport const later = import("../routes/c.js");\nexport const all = [a, b];\n';
    const messages = messagesOf("gta/client.ts", code);
    expect(messages).toHaveLength(3);
    expect(messages[0]).toContain("src/gta/ (layer 2) may not import src/routes/ (layer 3)");
    expect(messages[1]).toContain("src/gta/ and src/hub/ share layer 2 and stay independent");
    expect(messages[2]).toContain("may not import src/routes/");
  });

  // Spec: QL-R9b-2 R2 applies layer boundaries to constant-template dynamic imports.
  it("refuses an upward constant-template dynamic import", () => {
    expect(messagesOf("protocol/a.ts", 'export const later = import(`../routes/a.js`);')).toEqual([
      expect.stringContaining("may not import src/routes/"),
    ]);
  });

  // Spec: QL-R9b-2 fix round 2 makes Vitest's literal and constant-template loaders obey layers.
  it.each(vitestLoaders)("refuses an upward vi.%s load", (loader) => {
    for (const source of ['"../routes/a.js"', '`../routes/a.js`']) {
      expect(messagesOf("protocol/a.ts", `vi.${loader}(${source});`)).toEqual([
        expect.stringContaining("may not import src/routes/"),
      ]);
    }
  });

  it("lets folders in one layer import each other when the declaration says so", () => {
    expect(messagesOf("gta/client.ts", 'import { b } from "../hub/b.js";\nexport const all = [b];\n', [], "free")).toEqual([]);
  });

  it("reports a folder that is in no layer", () => {
    expect(messagesOf("extras/thing.ts", "export const x = 1;\n")).toEqual([expect.stringContaining("src/extras/ is in no layer")]);
  });

  it("lets the baseline allow a listed import, and reports an entry the file no longer needs", () => {
    const baseline = [{ file: "gta/client.ts", imports: "routes", reason: "known debt" }];
    expect(messagesOf("gta/client.ts", 'import { a } from "../routes/a.js";\nexport const all = [a];\n', baseline)).toEqual([]);
    expect(messagesOf("gta/client.ts", "export const x = 1;\n", baseline)).toEqual([
      expect.stringContaining("allows gta/client.ts to import src/routes/, but it no longer does"),
    ]);
  });

  // Spec: finding 5 exempts only the root main.tsx; all other root sources need roles.
  it("rejects an undeclared root re-export and ambient source, and exempts only main.tsx", () => {
    const code = 'export { default } from "./routes/a.js";';
    expect(messagesOf("bypass.ts", code)).toEqual([expect.stringContaining("root source file")]);
    expect(messagesOf("vite-env.d.ts", '/// <reference types="vite/client" />')).toEqual([expect.stringContaining("root source file")]);
    expect(messagesOf("main.tsx", code)).toEqual([]);
    expect(messagesOf("extras/main.tsx", "export {};" )).toEqual([expect.stringContaining("is in no layer")]);
  });

  it("enforces a root file's declared layer role in both import directions", () => {
    const declared = [["bootstrap.ts"], ...layers];
    expect(messagesOf("bootstrap.ts", 'export * from "./routes/a.js";', [], "independent", declared)).toEqual([]);
    expect(messagesOf("protocol/a.ts", 'export * from "../bootstrap.js";', [], "independent", declared)).toEqual([expect.stringContaining("may not import src/bootstrap.ts/")]);
  });

  // Spec: finding 5 applies the same layer rule to TypeScript import forms.
  it.each([
    'export type S = typeof import("../routes/a.js").default;',
    'import S = require("../routes/a.js");',
  ])("rejects the upward TypeScript dependency %s", (code) => {
    expect(messagesOf("protocol/a.ts", code)).toEqual([expect.stringContaining("may not import src/routes/")]);
  });

  it("fails on a baseline entry whose file is gone", () => {
    const root = temporaryDirectory("layer-order");
    fs.mkdirSync(path.join(root, "src", "gta"), { recursive: true });
    fs.writeFileSync(path.join(root, "src", "gta", "client.ts"), "export {};\n");
    const options = { sourceRoot: "src", layers, baseline: [{ file: "gta/client.ts", imports: "routes", reason: "r" }] };
    expect(() => {
      ruleModule.assertBaselineFilesExist(root, options);
    }).not.toThrow();
    const gone = { ...options, baseline: [{ file: "gta/removed.ts", imports: "routes", reason: "r" }] };
    expect(() => {
      ruleModule.assertBaselineFilesExist(root, gone);
    }).toThrow("gta/removed.ts");
  });
});

function surfaceMessagesOf(file: string, code: string, baseline: readonly BaselineEntry[] = []): string[] {
  const linter = new Linter({ cwd });
  const surfaces = { folders: ["features"], entry: "index.ts", baseline };
  const config: Linter.Config[] = [
    {
      files: ["**/*.{ts,tsx}"],
      languageOptions: { parser: tseslint.parser },
      plugins: { dmw: { rules: { "public-surface": ruleModule.publicSurfaceRule } } },
      rules: { "dmw/public-surface": ["error", { sourceRoot: "src", layers: [["features", "shared"]], baseline: [], surfaces }] },
    },
  ];
  return linter.verify(code, config, { filename: path.join(cwd, "src", file) }).map((message) => message.message);
}

// Spec: DR-A-08. Code outside features/X/ imports only features/X/index.ts.
describe("the public surface of a feature folder (ESLint dmw/public-surface)", () => {
  it("refuses a reach into another feature's internals, as reviews once read the Thread member names", () => {
    const code = 'import { useMemberNames } from "../../threads/data/useMemberNames";\nexport const all = [useMemberNames];\n';
    expect(surfaceMessagesOf("features/reviews/page/ReviewPage.tsx", code)).toEqual([
      expect.stringContaining("src/features/threads/ shows only its index.ts to code outside it"),
    ]);
    expect(surfaceMessagesOf("shared/routing/appPaths.ts", 'export { LIBRARY_TAB_PARAMETER } from "../../features/workflows/library/libraryTabs";\n')).toHaveLength(1);
  });

  // Spec: DR-A-08 applies to constant-template dynamic imports (QL-R9b-2 R2).
  it("refuses a constant-template dynamic import of another feature's internals", () => {
    expect(surfaceMessagesOf("shared/routing/appPaths.ts", 'export const later = import(`../../features/threads/status/threadStatus`);')).toEqual([
      expect.stringContaining("src/features/threads/ shows only its index.ts to code outside it"),
    ]);
  });

  // Spec: DR-A-08 covers the Vitest loader bypass in QL-R9b-2 fix round 2, GraphLegend.test.ts:13.
  it.each(vitestLoaders)("refuses a vi.%s load of another feature's internals", (loader) => {
    for (const source of ['"../../help/content/en/glossary.md?raw"', '`../../help/content/en/glossary.md?raw`']) {
      expect(surfaceMessagesOf("features/workflows/graph/GraphLegend.test.ts", `vi.${loader}(${source});`)).toEqual([
        expect.stringContaining("src/features/help/ shows only its index.ts to code outside it"),
      ]);
    }
  });

  it("allows the feature's own files and its index.ts", () => {
    const code = 'import { a } from "../../threads";\nimport { b } from "../../threads/index";\nimport { c } from "./c";\nexport const all = [a, b, c];\n';
    expect(surfaceMessagesOf("features/reviews/page/ReviewPage.tsx", code)).toEqual([]);
    expect(surfaceMessagesOf("features/threads/page/ThreadPage.tsx", 'import { d } from "../data/useMemberNames";\nexport const all = [d];\n')).toEqual([]);
  });

  it("lets the baseline allow a listed reach, and reports an entry the file no longer needs", () => {
    const baseline = [{ file: "features/reviews/page/ReviewPage.tsx", imports: "features/threads", reason: "known debt" }];
    const code = 'import { useMemberNames } from "../../threads/data/useMemberNames";\nexport const all = [useMemberNames];\n';
    expect(surfaceMessagesOf("features/reviews/page/ReviewPage.tsx", code, baseline)).toEqual([]);
    expect(surfaceMessagesOf("features/reviews/page/ReviewPage.tsx", "export const x = 1;\n", baseline)).toEqual([
      expect.stringContaining("allows features/reviews/page/ReviewPage.tsx to reach into src/features/threads/, but it no longer does"),
    ]);
  });
});
