// ESLint rule `dmw/layer-order`, the TypeScript counterpart of the server's import-linter
// contracts. Every top-level folder of a package's source root sits in one declared layer,
// and a file imports only folders in lower layers. Folders that share a layer stay
// independent unless the declaration says `"siblings": "free"`. Imports that break the order
// today are listed in a baseline, each with a reason. The baseline only shrinks: an entry the
// file no longer needs is reported, and an entry for a missing file fails the config.
//
// Each package declares its layers in `layers.json` beside its eslint.config.js; the code
// map (scripts/code_map.py) reads the same files.
//
// ESLint rule `dmw/public-surface` checks the folders of a layer that have a public surface
// (`surfaces` in layers.json): code outside `features/X/` imports only `features/X/index.ts`.
// Its baseline lists today's files that reach past it, by the folder they reach into.
import fs from "node:fs";
import path from "node:path";

/** The package's layer declaration; throws when a baseline entry names a missing file. */
export function readLayerDeclaration(packageDirectory) {
  const declaration = JSON.parse(fs.readFileSync(path.join(packageDirectory, "layers.json"), "utf8"));
  assertBaselineFilesExist(packageDirectory, declaration);
  return declaration;
}

export function assertBaselineFilesExist(packageDirectory, { sourceRoot, baseline, surfaces, selfContained = [] }) {
  const astray = selfContained.flatMap((entry) => entry.baseline.filter((row) => !row.file.startsWith(`${entry.folder}/`)));
  if (astray.length > 0) {
    throw new Error(`A self-contained baseline names files outside its folder: ${astray.map((row) => row.file).join(", ")}`);
  }
  const missing = [...baseline, ...(surfaces?.baseline ?? []), ...selfContained.flatMap((entry) => entry.baseline)].filter((entry) => !fs.existsSync(path.join(packageDirectory, sourceRoot, entry.file)));
  if (missing.length > 0) {
    throw new Error(`Layer baseline names files that no longer exist; remove them: ${missing.map((entry) => entry.file).join(", ")}`);
  }
}

const baselineSchema = {
  type: "array",
  items: {
    type: "object",
    additionalProperties: false,
    required: ["file", "imports", "reason"],
    properties: { file: { type: "string" }, imports: { type: "string" }, reason: { type: "string", minLength: 1 } },
  },
};

const surfacesSchema = {
  type: "object",
  additionalProperties: false,
  required: ["folders", "entry", "baseline"],
  properties: { description: { type: "string" }, folders: { type: "array", items: { type: "string" } }, entry: { type: "string" }, baseline: baselineSchema },
};

// A folder that must stand alone, such as a package another repository owns and this one pins (vendor/): it imports
// only its own files and the npm packages listed for it.
const selfContainedSchema = {
  type: "array",
  items: {
    type: "object",
    additionalProperties: false,
    required: ["folder", "packages", "baseline"],
    properties: {
      description: { type: "string" },
      folder: { type: "string" },
      packages: { type: "array", items: { type: "string" } },
      // Packages only the folder's tests may import, such as the app's test host: a production file that imports one
      // would pass the type check and then fail the app's build.
      testPackages: { type: "array", items: { type: "string" } },
      baseline: baselineSchema,
    },
  },
};

const optionsSchema = {
  type: "object",
  additionalProperties: false,
  required: ["sourceRoot", "layers", "baseline"],
  properties: {
    description: { type: "string" },
    sourceRoot: { type: "string" },
    siblings: { enum: ["independent", "free"] },
    layers: { type: "array", items: { type: "array", items: { type: "string" }, minItems: 1 } },
    baseline: baselineSchema,
    surfaces: surfacesSchema,
    selfContained: selfContainedSchema,
  },
};

function topFolderOf(root, file) {
  const parts = path.relative(root, file).split(path.sep);
  return parts[0] === ".." || path.isAbsolute(parts[0]) ? null : parts[0];
}

const stem = (name) => name.replace(/\.[cm]?[jt]sx?$/u, "");

function specifierOf(source) {
  if (source?.type === "Literal") return source.value;
  if (source?.type === "TemplateLiteral" && source.expressions.length === 0) return source.quasis[0].value.cooked;
  return undefined;
}

/** The visitors that hand every module specifier of a file to `check`. */
function importVisitors(check) {
  return {
    TSImportType: (node) => check(node, node.source?.value ?? node.argument?.literal?.value),
    TSImportEqualsDeclaration: (node) => node.moduleReference.type === "TSExternalModuleReference" && check(node, node.moduleReference.expression.value),
    ImportDeclaration: (node) => check(node, node.source.value),
    ExportAllDeclaration: (node) => check(node, node.source.value),
    ExportNamedDeclaration: (node) => node.source && check(node, node.source.value),
    ImportExpression: (node) => check(node, specifierOf(node.source)),
    CallExpression(node) {
      const callee = node.callee;
      if (callee.type === "MemberExpression" && callee.object.name === "vi" && !callee.computed && ["mock", "doMock", "importActual", "importMock"].includes(callee.property.name)) check(node, specifierOf(node.arguments[0]));
    },
  };
}

/** @type {import("eslint").Rule.RuleModule} */
export const layerOrderRule = {
  meta: {
    type: "problem",
    docs: { description: "Top-level source folders import only folders in lower layers." },
    schema: [optionsSchema],
    messages: {
      upward: "{{root}}/{{from}}/ (layer {{fromLayer}}) may not import {{root}}/{{to}}/ (layer {{toLayer}}): imports point down the declared layers.",
      sibling: "{{root}}/{{from}}/ and {{root}}/{{to}}/ share layer {{fromLayer}} and stay independent.",
      undeclaredRoot: "{{root}}/{{folder}} is a root source file with no declared layer role; declare its filename in the layer list.",
      undeclared: "{{root}}/{{folder}}/ is in no layer; declare it in the layer list.",
      stale: "The layer baseline allows {{file}} to import {{root}}/{{to}}/, but it no longer does; remove the entry (the baseline only shrinks).",
    },
  },
  create(context) {
    const { sourceRoot, layers, baseline, siblings = "independent" } = context.options[0];
    const root = path.resolve(context.cwd, sourceRoot);
    const from = topFolderOf(root, context.filename);
    if (from === null || path.relative(root, context.filename) === "main.tsx") return {};
    const layerOf = new Map(layers.flatMap((folders, index) => folders.map((folder) => [folder, layers.length - index])));
    const relativeFile = path.relative(root, context.filename).split(path.sep).join("/");
    const allowed = new Set(baseline.filter((entry) => entry.file === relativeFile).map((entry) => entry.imports));
    const used = new Set();

    function check(node, specifier) {
      if (typeof specifier !== "string" || !specifier.startsWith(".")) return;
      let to = topFolderOf(root, path.resolve(path.dirname(context.filename), specifier));
      // A root role is its source filename; imports may use the emitted .js or no suffix.
      if (to !== null && !layerOf.has(to)) {
        to =[...layerOf.keys()].find((role) => stem(role) === stem(to)) ?? to;
      }
      if (to === null || to === from || !layerOf.has(from) || !layerOf.has(to)) return;
      const fromLayer = layerOf.get(from);
      const toLayer = layerOf.get(to);
      if (toLayer < fromLayer || (toLayer === fromLayer && siblings === "free")) return;
      if (allowed.has(to)) {
        used.add(to);
        return;
      }
      context.report({ node, messageId: toLayer === fromLayer ? "sibling" : "upward", data: { root: sourceRoot, from, to, fromLayer, toLayer } });
    }

    return {
      Program(node) {
        if (!layerOf.has(from)) context.report({ node, messageId: relativeFile.includes("/") ? "undeclared" : "undeclaredRoot", data: { root: sourceRoot, folder: from } });
      },
      ...importVisitors(check),
      "Program:exit"(node) {
        for (const to of allowed) {
          if (!used.has(to)) context.report({ node, messageId: "stale", data: { root: sourceRoot, file: relativeFile, to } });
        }
      },
    };
  },
};

/** @type {import("eslint").Rule.RuleModule} */
export const publicSurfaceRule = {
  meta: {
    type: "problem",
    docs: { description: "Code outside a feature folder imports only that folder's public entry file." },
    schema: [optionsSchema],
    messages: {
      internal: "{{root}}/{{target}}/ shows only its {{entry}} to code outside it: import {{root}}/{{target}}, and export what you need from its {{entry}}.",
      stale: "The public-surface baseline allows {{file}} to reach into {{root}}/{{target}}/, but it no longer does; remove the entry (the baseline only shrinks).",
    },
  },
  create(context) {
    const { sourceRoot, surfaces } = context.options[0];
    const root = path.resolve(context.cwd, sourceRoot);
    const relativeFile = path.relative(root, context.filename).split(path.sep).join("/");
    if (surfaces === undefined || relativeFile.startsWith("../")) return {};
    const allowed = new Set(surfaces.baseline.filter((entry) => entry.file === relativeFile).map((entry) => entry.imports));
    const used = new Set();

    function check(node, specifier) {
      if (typeof specifier !== "string" || !specifier.startsWith(".")) return;
      const parts = path.relative(root, path.resolve(path.dirname(context.filename), specifier)).split(path.sep);
      if (!surfaces.folders.includes(parts[0]) || parts.length < 2) return;
      const target = `${parts[0]}/${parts[1]}`;
      const throughEntry = parts.length === 2 || (parts.length === 3 && stem(parts[2]) === stem(surfaces.entry));
      if (relativeFile.startsWith(`${target}/`) || throughEntry) return;
      if (allowed.has(target)) {
        used.add(target);
        return;
      }
      context.report({ node, messageId: "internal", data: { root: sourceRoot, target, entry: surfaces.entry } });
    }

    return {
      ...importVisitors(check),
      "Program:exit"(node) {
        for (const target of allowed) {
          if (!used.has(target)) context.report({ node, messageId: "stale", data: { root: sourceRoot, file: relativeFile, target } });
        }
      },
    };
  },
};

/**
 * ESLint rule `dmw/self-contained`: a declared folder (`selfContained` in layers.json) imports only its own files and
 * its listed npm packages, so it can leave this repository with nothing around it, as a pinned package does. Its
 * baseline lists today's exceptions by file and import, and only shrinks.
 * @type {import("eslint").Rule.RuleModule}
 */
const TEST_FILE = /\.test\.[cm]?[jt]sx?$/u;

export const selfContainedRule = {
  meta: {
    type: "problem",
    docs: { description: "A self-contained folder imports only itself and its listed packages." },
    schema: [optionsSchema],
    messages: {
      outside: "{{root}}/{{folder}}/ stands alone (selfContained in layers.json) and may not import {{specifier}}: give it what it needs through its own seam.",
      stale: "The self-contained baseline allows {{file}} to import {{specifier}}, but it no longer does; remove the entry (the baseline only shrinks).",
    },
  },
  create(context) {
    const { sourceRoot, selfContained = [] } = context.options[0];
    const root = path.resolve(context.cwd, sourceRoot);
    const relativeFile = path.relative(root, context.filename).split(path.sep).join("/");
    const declared = selfContained.find((entry) => relativeFile.startsWith(`${entry.folder}/`));
    if (declared === undefined) return {};
    const folder = path.resolve(root, declared.folder);
    const allowed = new Set(declared.baseline.filter((entry) => entry.file === relativeFile).map((entry) => entry.imports));
    const used = new Set();

    function check(node, specifier) {
      if (typeof specifier !== "string") return;
      const listed = (names) => names.some((name) => specifier === name || specifier.startsWith(`${name}/`));
      const inside = specifier.startsWith(".") ? !path.relative(folder, path.resolve(path.dirname(context.filename), specifier)).startsWith("..")
        : listed(declared.packages) || (TEST_FILE.test(context.filename) && listed(declared.testPackages ?? []));
      if (inside) return;
      if (allowed.has(specifier)) {
        used.add(specifier);
        return;
      }
      context.report({ node, messageId: "outside", data: { root: sourceRoot, folder: declared.folder, specifier } });
    }

    return {
      ...importVisitors(check),
      "Program:exit"(node) {
        for (const specifier of allowed) {
          if (!used.has(specifier)) context.report({ node, messageId: "stale", data: { root: sourceRoot, file: relativeFile, specifier } });
        }
      },
    };
  },
};
