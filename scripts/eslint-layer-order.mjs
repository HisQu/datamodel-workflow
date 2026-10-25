// ESLint rule `dmw/layer-order`, the TypeScript counterpart of the server's import-linter
// contracts. Every top-level folder of a package's source root sits in one declared layer,
// and a file imports only folders in lower layers. Folders that share a layer stay
// independent unless the declaration says `"siblings": "free"`. Imports that break the order
// today are listed in a baseline, each with a reason. The baseline only shrinks: an entry the
// file no longer needs is reported, and an entry for a missing file fails the config.
//
// Each package declares its layers in `layers.json` beside its eslint.config.js; the code
// map (scripts/code_map.py) reads the same files.
import fs from "node:fs";
import path from "node:path";

/** The package's layer declaration; throws when a baseline entry names a missing file. */
export function readLayerDeclaration(packageDirectory) {
  const declaration = JSON.parse(fs.readFileSync(path.join(packageDirectory, "layers.json"), "utf8"));
  assertBaselineFilesExist(packageDirectory, declaration);
  return declaration;
}

export function assertBaselineFilesExist(packageDirectory, { sourceRoot, baseline }) {
  const missing = baseline.filter((entry) => !fs.existsSync(path.join(packageDirectory, sourceRoot, entry.file)));
  if (missing.length > 0) {
    throw new Error(`Layer baseline names files that no longer exist; remove them: ${missing.map((entry) => entry.file).join(", ")}`);
  }
}

const optionsSchema = {
  type: "object",
  additionalProperties: false,
  required: ["sourceRoot", "layers", "baseline"],
  properties: {
    description: { type: "string" },
    sourceRoot: { type: "string" },
    siblings: { enum: ["independent", "free"] },
    layers: { type: "array", items: { type: "array", items: { type: "string" }, minItems: 1 } },
    baseline: {
      type: "array",
      items: {
        type: "object",
        additionalProperties: false,
        required: ["file", "imports", "reason"],
        properties: { file: { type: "string" }, imports: { type: "string" }, reason: { type: "string", minLength: 1 } },
      },
    },
  },
};

function topFolderOf(root, file) {
  const parts = path.relative(root, file).split(path.sep);
  return parts[0] === ".." || path.isAbsolute(parts[0]) ? null : parts[0];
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
        const stem = (name) => name.replace(/\.[cm]?[jt]sx?$/u, "");
        to = [...layerOf.keys()].find((role) => stem(role) === stem(to)) ?? to;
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
      TSImportType: (node) => check(node, node.source?.value ?? node.argument?.literal?.value),
      TSImportEqualsDeclaration: (node) => node.moduleReference.type === "TSExternalModuleReference" && check(node, node.moduleReference.expression.value),
      ImportDeclaration: (node) => check(node, node.source.value),
      ExportAllDeclaration: (node) => check(node, node.source.value),
      ExportNamedDeclaration: (node) => node.source && check(node, node.source.value),
      ImportExpression: (node) => node.source.type === "Literal" && check(node, node.source.value),
      "Program:exit"(node) {
        for (const to of allowed) {
          if (!used.has(to)) context.report({ node, messageId: "stale", data: { root: sourceRoot, file: relativeFile, to } });
        }
      },
    };
  },
};
