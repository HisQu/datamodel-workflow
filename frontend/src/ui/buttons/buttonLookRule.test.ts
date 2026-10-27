import { Linter } from "eslint";
import { fileURLToPath } from "node:url";
import tseslint from "typescript-eslint";
import { expect, it } from "vitest";
import { readSharedComponents, sharedComponentsRule } from "../../../scripts/eslint-shared-components.mjs";

const PACKAGE = fileURLToPath(new URL("../../../", import.meta.url));

/** The lines the `button-look` check reports in `code`, written in a feature's file. */
function flaggedLines(code: string): number[] {
  const linter = new Linter({ cwd: PACKAGE });
  const messages = linter.verify(
    code,
    [
      {
        files: ["**/*.tsx"],
        languageOptions: { parser: tseslint.parser, parserOptions: { ecmaFeatures: { jsx: true } } },
        plugins: { "dmw-ui": { rules: { "shared-components": sharedComponentsRule } } },
        rules: { "dmw-ui/shared-components": ["error", readSharedComponents(PACKAGE)] },
      },
    ],
    `${PACKAGE}src/features/example/Example.tsx`,
  );
  return messages.filter((message) => message.message.includes("`button-look`")).map((message) => message.line);
}

// Spec: F48 with Sol (27 Oct): button looks come from AppButton and ButtonLink; the check flags raw button classes where they make a class, not code that reads or names them.
it("flags raw button classes only where they make a class", () => {
  const code = [
    `export const Literal = () => <a className="app-button app-button-primary app-button-sm">x</a>;`,
    "export const Template = (wide: boolean) => <span className={`app-button-ghost ${wide ? 'w-full' : ''}`}>y</span>;",
    `const LINK_CLASS = "app-button app-button-secondary";`,
    `export const Chevron = () => <span className="app-button-chevron">c</span>;`,
    `export const isButton = (node: HTMLElement) => node.classList.contains("app-button");`,
    `export const EXPLANATION = "Raw app-button classes go through AppButton.";`,
  ].join("\n");
  expect(flaggedLines(code)).toEqual([1, 2, 3]);
});
