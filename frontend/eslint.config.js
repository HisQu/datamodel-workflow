import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import reactRefresh from "eslint-plugin-react-refresh";
import globals from "globals";
import tseslint from "typescript-eslint";

import {
  layerOrderRule,
  publicSurfaceRule,
  readLayerDeclaration,
  selfContainedRule,
} from "../scripts/eslint-layer-order.mjs";
import { readSharedComponents, sharedComponentsRule } from "./scripts/eslint-shared-components.mjs";

export default tseslint.config(
  { ignores: ["dist", "coverage", "node_modules", "src/api/generated"] },
  {
    files: ["**/*.{ts,tsx}"],
    extends: [js.configs.recommended, ...tseslint.configs.strictTypeChecked],
    languageOptions: {
      ecmaVersion: 2023,
      globals: globals.browser,
      parserOptions: { projectService: true, tsconfigRootDir: import.meta.dirname },
    },
    plugins: { "react-hooks": reactHooks, "react-refresh": reactRefresh },
    rules: {
      ...reactHooks.configs.recommended.rules,
      "react-refresh/only-export-components": ["error", { allowConstantExport: true }],
      "@typescript-eslint/consistent-type-imports": "error",
      "@typescript-eslint/switch-exhaustiveness-check": "error",
      "@typescript-eslint/restrict-template-expressions": ["error", { allowNumber: true }],
      "no-console": ["error", { allow: ["error", "warn"] }],
      // `_name`: a parameter a seam already declares but does not use yet (see src/api/).
      "@typescript-eslint/no-unused-vars": ["error", { argsIgnorePattern: "^_", ignoreRestSiblings: true }],
    },
  },
  {
    // Imports point down the declared layers (layers.json): only main.tsx imports app/.
    files: ["src/**/*.{ts,tsx}"],
    plugins: {
      dmw: {
        rules: {
          "layer-order": layerOrderRule,
          "public-surface": publicSurfaceRule,
          "self-contained": selfContainedRule,
        },
      },
    },
    rules: {
      "dmw/layer-order": ["error", readLayerDeclaration(import.meta.dirname)],
      "dmw/public-surface": ["error", readLayerDeclaration(import.meta.dirname)],
      "dmw/self-contained": ["error", readLayerDeclaration(import.meta.dirname)],
    },
  },
  {
    // One shared component per presentation job (shared-components.json): no hand-built copies.
    files: ["src/**/*.{ts,tsx}"],
    plugins: { "dmw-ui": { rules: { "shared-components": sharedComponentsRule } } },
    rules: { "dmw-ui/shared-components": ["error", readSharedComponents(import.meta.dirname)] },
  },
  {
    files: ["*.config.{js,ts}", "scripts/**/*.{cjs,mjs}"],
    languageOptions: { globals: globals.node },
  },
  {
    files: ["scripts/**/*.cjs"],
    extends: [js.configs.recommended],
    languageOptions: { sourceType: "commonjs" },
  },
  {
    files: ["scripts/**/*.mjs"],
    extends: [js.configs.recommended],
  },
  {
    // JSON that people read is written in the readable layout (Q-133), never with JSON.stringify's indent.
    files: ["**/*.{ts,tsx}", "scripts/**/*.mjs"],
    rules: {
      "no-restricted-syntax": [
        "error",
        {
          selector: "CallExpression[callee.object.name='JSON'][callee.property.name='stringify'][arguments.length>=3]",
          message:
            "Write JSON for people with readableJsonText (src/shared/formatting/readableJson.ts, Q-133), not JSON.stringify's indent.",
        },
      ],
    },
  },
);
