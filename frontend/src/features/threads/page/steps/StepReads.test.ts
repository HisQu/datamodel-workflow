import { createElement, type AnchorHTMLAttributes, type ComponentProps } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it, vi } from "vitest";
import i18n from "../../../../i18n";
import StepReads from "./StepReads";

vi.mock("../threadPageContext", () => ({ useThreadContext: () => ({ overview: { projectId: "fictional" } }) }));
vi.mock("../../prepare", () => ({
  useThreadPreparation: () => ({ prepare: () => undefined }),
  useHerePath: () => "/fictional",
  useNewThread: () => ({ decision: { refusal: null, concern: null, remedy: null, projectId: "fictional" } }),
}));
vi.mock("../../../../shell/workspace", () => ({
  WorkspaceLink: ({ children, title }: AnchorHTMLAttributes<HTMLAnchorElement>) =>
    createElement("a", { title }, children),
}));

// Spec: vocabulary row 16: a Run's read tooltip uses the input's declared label in the
// current language, rather than spacing out its internal key. The read still names its item.
it.each([
  ["en", "Research corpus"],
  ["de", "Forschungskorpus"],
])("names the read's input in %s", async (language, expected) => {
  await i18n.changeLanguage(language);
  const node: ComponentProps<typeof StepReads>["node"] = {
    kind: "step",
    id: "annotate",
    stepKey: "annotate",
    inWorkflow: "schema@1",
    progressKey: "annotate",
    number: "1",
    start: "automatic",
    reference: "annotate@1",
    parentId: null,
    band: "main",
    depth: 0,
    tool: null,
    bindings: {},
    ports: [
      {
        id: "in:corpus",
        name: "corpus",
        direction: "input",
        side: "top",
        kinds: ["text"],
        need: "required",
        connected: true,
        filledBy: null,
        reads: null,
        bindable: false,
      },
    ],
    step: {
      reference: "annotate@1",
      name: "Annotate",
      description: "",
      kind: "talk",
      tool: null,
      proposes: null,
      selectorReads: [],
      ports: null,
      definition: {
        kind: "talk",
        name: "Annotate",
        description: "",
        prompt: "prompt@1",
        declared_inputs: [{ name: "corpus", label: "Research corpus", description: "", accepts: [], required: true }],
        translations: { de: { name: "Annotate", description: "", input_labels: { corpus: "Forschungskorpus" } } },
      },
    },
  };
  const html = renderToStaticMarkup(
    createElement(StepReads, {
      node,
      bindings: null,
      reads: [{ slot: "corpus", name: "Fictional archive guide", reference: "guide@1", role: null }],
    }),
  );
  expect(html).toContain(`title="${expected}"`);
  expect(html).toContain("Fictional archive guide");
  expect(html).not.toContain('title="corpus"');
});
