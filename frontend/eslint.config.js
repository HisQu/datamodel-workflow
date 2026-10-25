import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import reactRefresh from "eslint-plugin-react-refresh";
import globals from "globals";
import tseslint from "typescript-eslint";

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
    // `app/` is the composition root: it imports the rest, and only main.tsx imports it.
    // Shared routing lives in shared/routing/ (stocktake 25 Oct, move 3).
    files: ["src/**/*.{ts,tsx}"],
    ignores: ["src/app/**", "src/main.tsx"],
    rules: {
      "no-restricted-imports": [
        "error",
        { patterns: [{ regex: "^(\\.\\./)+app(/|$)", message: "Only main.tsx imports app/; move what you need to shared/ or a feature." }] },
      ],
    },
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
);
