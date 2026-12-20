// ESLint rule `dmw/shared-components`: each presentation job has one shared component or
// helper (Johannes, D16: "reusing working elements, not replicating redundant code"). The
// declaration `shared-components.json` names, per check, an AST selector for the hand-built
// version, the files that own the job and may use it, and the shared replacement.
// Today's exceptions are listed in a baseline, each with a reason. The baseline only shrinks:
// an entry whose file no longer needs it is reported, and an entry for a missing file fails
// the config.
//
// Selectors are esquery syntax. Its regular expressions drop backslash escapes, so write
// `[.]` or a plain substring rather than a backslash escape.
import fs from "node:fs";
import path from "node:path";

/** The package's declaration; throws when a baseline entry names a missing file or check. */
export function readSharedComponents(packageDirectory) {
  const declaration = JSON.parse(fs.readFileSync(path.join(packageDirectory, "shared-components.json"), "utf8"));
  const checks = new Set(declaration.checks.map((check) => check.id));
  const unknown = declaration.baseline.filter((entry) => !checks.has(entry.check));
  if (unknown.length > 0) {
    throw new Error(
      `Shared-component baseline names unknown checks: ${unknown.map((entry) => entry.check).join(", ")}`,
    );
  }
  const missing = declaration.baseline.filter(
    (entry) => !fs.existsSync(path.join(packageDirectory, declaration.sourceRoot, entry.file)),
  );
  if (missing.length > 0) {
    throw new Error(
      `Shared-component baseline names files that no longer exist; remove them: ${missing.map((entry) => entry.file).join(", ")}`,
    );
  }
  return declaration;
}

const optionsSchema = {
  type: "object",
  additionalProperties: false,
  required: ["sourceRoot", "checks", "baseline"],
  properties: {
    description: { type: "string" },
    sourceRoot: { type: "string" },
    checks: {
      type: "array",
      items: {
        type: "object",
        additionalProperties: false,
        required: ["id", "selectors", "owners", "use"],
        properties: {
          id: { type: "string" },
          selectors: { type: "array", items: { type: "string" }, minItems: 1 },
          owners: { type: "array", items: { type: "string" } },
          use: { type: "string", minLength: 1 },
        },
      },
    },
    baseline: {
      type: "array",
      items: {
        type: "object",
        additionalProperties: false,
        required: ["check", "file", "reason"],
        properties: { check: { type: "string" }, file: { type: "string" }, reason: { type: "string", minLength: 1 } },
      },
    },
  },
};

/** Whether `file` (relative, with `/`) is `owner` or inside the folder `owner/`. */
function owns(owner, file) {
  return owner.endsWith("/") ? file.startsWith(owner) : file === owner;
}

/** @type {import("eslint").Rule.RuleModule} */
export const sharedComponentsRule = {
  meta: {
    type: "problem",
    docs: { description: "Presentation jobs with a shared component use it instead of a hand-built copy." },
    schema: [optionsSchema],
    messages: {
      handBuilt: "Use {{use}} (check `{{check}}` in shared-components.json).",
      stale:
        "The shared-component baseline excuses {{file}} from `{{check}}`, but it no longer needs it; remove the entry (the baseline only shrinks).",
    },
  },
  create(context) {
    const { sourceRoot, checks, baseline } = context.options[0];
    const root = path.resolve(context.cwd, sourceRoot);
    const relative = path.relative(root, context.filename);
    if (relative.startsWith("..") || path.isAbsolute(relative)) return {};
    const file = relative.split(path.sep).join("/");
    if (/\.test\.tsx?$/.test(file)) return {};
    const excused = new Set(baseline.filter((entry) => entry.file === file).map((entry) => entry.check));
    const used = new Set();
    const handlers = {};
    for (const check of checks) {
      if (check.owners.some((owner) => owns(owner, file))) continue;
      for (const selector of check.selectors) {
        const previous = handlers[selector];
        handlers[selector] = (node) => {
          previous?.(node);
          if (excused.has(check.id)) {
            used.add(check.id);
            return;
          }
          context.report({ node, messageId: "handBuilt", data: { use: check.use, check: check.id } });
        };
      }
    }
    handlers["Program:exit"] = (program) => {
      for (const check of excused) {
        if (!used.has(check)) {
          context.report({ node: program, messageId: "stale", data: { file, check } });
        }
      }
    };
    return handlers;
  },
};
