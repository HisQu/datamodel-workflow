import { Linter } from "eslint";
import { fileURLToPath } from "node:url";
import tseslint from "typescript-eslint";
import { expect, it } from "vitest";
import { readSharedComponents, sharedComponentsRule } from "./eslint-shared-components.mjs";

const PACKAGE = fileURLToPath(new URL("../", import.meta.url));

/** The lines the check `check` reports in `code`, written in a feature's file. */
function flaggedLines(check, code) {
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
  return messages.filter((message) => message.message.includes(`\`${check}\``)).map((message) => message.line);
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
  expect(flaggedLines("button-look", code)).toEqual([1, 2, 3]);
});

// Spec: Johannes, 19 Nov 15:28 ("STOP reinventing new components, use the existing ones"): a card
// outside ui/ is drawn by Section, ListCard or ExpandableSection. Lines 1 to 3 are the tool page's
// hand-built card of 19 Nov (wt/tool-page 177602f4d, ToolDeclaration.tsx:63).
it("flags a hand-built card, not a card's variant or a selector that finds cards", () => {
  const code = [
    "export const Part = ({ title }: { title: string }) => (",
    `  <section className="app-card space-y-2 p-3"><h3 className="app-title text-base font-semibold">{title}</h3></section>`,
    ");",
    "export const Row = (active: boolean) => <li className={`group app-card p-2 ${active ? 'x' : ''}`} />;",
    `const ROW_CLASS = "app-card block w-full";`,
    `export const Muted = () => <p className="app-card-muted p-3">m</p>;`,
    `export const cards = () => document.querySelectorAll(".app-card");`,
  ].join("\n");
  expect(flaggedLines("card", code)).toEqual([2, 4, 5]);
});

// Spec: as above, for a fold: line 1 is the tool page's hand-built fold of 19 Nov
// (wt/tool-page 177602f4d, ToolDetails.tsx:44), beside the shared ExpandableSection.
it("flags a hand-built fold, not the word in text", () => {
  const code = [
    `export const Stored = () => <details className="app-card p-3"><summary>Stored file</summary></details>;`,
    `export const strip = (markup: string) => markup.replace(/<details>/u, "");`,
  ].join("\n");
  expect(flaggedLines("fold", code)).toEqual([1]);
});
