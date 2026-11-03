import js from "@eslint/js";
import globals from "globals";
import tseslint from "typescript-eslint";

import { layerOrderRule, readLayerDeclaration } from "../scripts/eslint-layer-order.mjs";

export default tseslint.config(
  { ignores: ["dist", "coverage", "node_modules", "src/protocol/generated", "src/config/generated", "src/gta/generated"] },
  {
    files: ["**/*.ts"],
    extends: [js.configs.recommended, ...tseslint.configs.strictTypeChecked],
    languageOptions: {
      ecmaVersion: 2024,
      globals: globals.node,
      parserOptions: { projectService: true, tsconfigRootDir: import.meta.dirname },
    },
    rules: {
      "@typescript-eslint/consistent-type-imports": "error",
      // A `default` branch is an explicit choice to ignore the remaining cases.
      "@typescript-eslint/switch-exhaustiveness-check": ["error", { considerDefaultExhaustiveForUnions: true }],
      "@typescript-eslint/restrict-template-expressions": ["error", { allowNumber: true }],
      "@typescript-eslint/no-unused-vars": ["error", { argsIgnorePattern: "^_", ignoreRestSiblings: true }],
      // The CLI writes to the terminal through src/cli/terminal.ts only; everything else logs.
      "no-console": "error",
    },
  },
  {
    // Imports point down the declared layers (layers.json).
    files: ["src/**/*.ts"],
    plugins: { dmw: { rules: { "layer-order": layerOrderRule } } },
    rules: { "dmw/layer-order": ["error", readLayerDeclaration(import.meta.dirname)] },
  },
  {
    files: ["scripts/**/*.mjs", "tool-launchers/**/*.mjs", "eslint.config.js"],
    extends: [js.configs.recommended],
    languageOptions: { globals: globals.node },
  },
  {
    // JSON that people read is written in the readable layout (Q-133), never with JSON.stringify's indent.
    files: ["**/*.ts", "scripts/**/*.mjs", "tool-launchers/**/*.mjs"],
    rules: {
      "no-restricted-syntax": [
        "error",
        {
          selector: "CallExpression[callee.object.name='JSON'][callee.property.name='stringify'][arguments.length>=3]",
          message: "Write JSON for people with readableJsonText (src/storage/readableJson.ts, Q-133), not JSON.stringify's indent.",
        },
      ],
    },
  },
);
