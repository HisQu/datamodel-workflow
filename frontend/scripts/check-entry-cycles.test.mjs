import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { expect, it } from "vitest";
import { compareWithBaseline, entryCycles } from "./check-entry-cycles.mjs";

/** A fictional source root with `files` (path -> text), handed to `use` and removed after. */
function withSource(files, use) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "dmw-entry-cycles-"));
  try {
    for (const [file, text] of Object.entries(files)) {
      fs.mkdirSync(path.dirname(path.join(root, file)), { recursive: true });
      fs.writeFileSync(path.join(root, file), text);
    }
    return use(root);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
}

// Spec: two features whose entries lead to each other through inner modules form one loop, shown
// with the path round it (the 28 Nov loop: search -> sources -> chatReferences -> threads -> search).
it("finds a loop between two entries through their inner modules, with its path", () => {
  const cycles = withSource(
    {
      "features/search/index.ts": 'export { default as Search } from "./Search";\n',
      "features/search/Search.tsx":
        'import { useNamer } from "../sources";\nexport default function Search() { return useNamer(); }\n',
      "features/sources/index.ts":
        'export { useNamer } from "./useNamer";\nexport { default as Reader } from "./Reader";\n',
      "features/sources/useNamer.ts": "export function useNamer() { return 1; }\n",
      "features/sources/Reader.tsx":
        'import { Search } from "../search";\nexport default function Reader() { return Search(); }\n',
    },
    (root) => entryCycles(root),
  );
  expect(cycles).toEqual([
    {
      features: ["search", "sources"],
      path: [
        "features/search/index.ts",
        "features/search/Search.tsx",
        "features/sources/index.ts",
        "features/sources/Reader.tsx",
        "features/search/index.ts",
      ],
    },
  ]);
});

// Spec: `import type` and `export type` are dropped at build and lazy `import()` runs later, so
// neither closes a loop; an inline `type` binding keeps its module under verbatimModuleSyntax.
it("counts only the imports that load a module when the entry is evaluated", () => {
  const files = (sourcesImport) => ({
    "features/search/index.ts": 'import { useNamer } from "../sources";\nexport const name = useNamer;\n',
    "features/sources/index.ts": `${sourcesImport}\nexport function useNamer() { return 1; }\n`,
  });
  const loopsWith = (sourcesImport) =>
    withSource(files(sourcesImport), (root) => entryCycles(root).map((cycle) => cycle.features));
  expect(loopsWith('import type { name } from "../search";')).toEqual([]);
  expect(loopsWith('export type { name } from "../search";')).toEqual([]);
  expect(loopsWith('export const later = () => import("../search");')).toEqual([]);
  expect(loopsWith('import { type name } from "../search";')).toEqual([["search", "sources"]]);
});

// Spec: the baseline only shrinks: a loop it doesn't list fails, and so does an entry no loop matches
// exactly, a grown loop counting as both.
it("fails a loop the baseline doesn't list and an entry that no longer matches", () => {
  const found = [{ features: ["a", "b", "c"], path: [] }];
  expect(compareWithBaseline(found, [{ features: ["b", "a", "c"], reason: "listed" }])).toEqual({
    unlisted: [],
    stale: [],
  });
  const grown = compareWithBaseline(found, [{ features: ["a", "b"], reason: "smaller" }]);
  expect(grown.unlisted.map((cycle) => cycle.features)).toEqual([["a", "b", "c"]]);
  expect(grown.stale.map((entry) => entry.features)).toEqual([["a", "b"]]);
});
