import { Linter } from "eslint";
import { fileURLToPath } from "node:url";
import tseslint from "typescript-eslint";
import { expect, it } from "vitest";
import { selfContainedRule } from "../../scripts/eslint-layer-order.mjs";

const PACKAGE = fileURLToPath(new URL("../", import.meta.url));

/** What `dmw/self-contained` reports for `code` written at `file` (under src/), with the given baseline. */
function reported(file, code, baseline = []) {
  const linter = new Linter({ cwd: PACKAGE });
  const options = {
    sourceRoot: "src",
    layers: [["vendor", "ui"]],
    baseline: [],
    selfContained: [{ folder: "vendor/view", packages: ["react"], baseline }],
  };
  return linter
    .verify(
      code,
      [
        {
          files: ["**/*.tsx"],
          languageOptions: { parser: tseslint.parser, parserOptions: { ecmaFeatures: { jsx: true } } },
          plugins: { dmw: { rules: { "self-contained": selfContainedRule } } },
          rules: { "dmw/self-contained": ["error", options] },
        },
      ],
      `${PACKAGE}src/${file}`,
    )
    .map((message) => [message.line, message.messageId]);
}

const CODE = [
  `import { useState } from "react";`,
  `import { Row } from "./parts/Row";`,
  `import { AppButton } from "../../ui/AppButton";`,
  `import { format } from "date-fns";`,
  `export { termName } from "../../features/ontology";`,
].join("\n");

// Spec: Johannes, 3 Dec 10:50 and 10:54 (M4 P7): the shared regest view stands alone, so it can leave DMW and a
// change to it touches one place: inside its folder it imports only its own files and its listed packages.
it("lets a self-contained folder import only itself and its listed packages", () => {
  expect(reported("vendor/view/View.tsx", CODE)).toEqual([[3, "outside"], [4, "outside"], [5, "outside"]]);
});

it("leaves files outside the declared folder to the other rules", () => {
  expect(reported("features/page/Page.tsx", CODE)).toEqual([]);
});

// Spec: AGENTS.md ratchet-baselines: a listed exception passes, and once the file no longer needs it the baseline
// entry itself is reported, so the baseline only shrinks.
it("passes a baseline exception and reports it once it is no longer used", () => {
  const baseline = [{ file: "vendor/view/View.tsx", imports: "../../ui/AppButton", reason: "today's exception" }];
  expect(reported("vendor/view/View.tsx", CODE, baseline)).toEqual([[4, "outside"], [5, "outside"]]);
  expect(reported("vendor/view/View.tsx", `import { useState } from "react";`, baseline)).toEqual([[1, "stale"]]);
});
