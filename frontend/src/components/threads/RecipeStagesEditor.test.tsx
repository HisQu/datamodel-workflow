import React from "react";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import RecipeStagesEditor, { validOrder } from "./RecipeStagesEditor";
import { copyRecipe, insertRecipeStage, recipeContent, RecipeSet, RecipeStageType } from "../../threads/recipes";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("../source/SourceSuggestions", () => ({ __esModule: true, default: ({ children, open, onSelect }: any) => {
  const React = require("react");
  return React.createElement("div", {}, children({ comboboxProps: {}, handleKeyDown: () => {} }),
    open && React.createElement("button", { onClick: () => onSelect({ document_id: "trial-import-b",
      current: { project_id: "p", corpus_id: "c", document_id: "trial-import-b",
        revision: "c".repeat(64), text_sha256: "d".repeat(64) }, preview: "Record" }) }, "pick-source"));
} }));
jest.mock("../source/SourceRevisionPicker", () => ({ __esModule: true, default: ({ onSelect }: any) => {
  const React = require("react");
  return React.createElement("button", { onClick: () => onSelect({ project_id: "p", corpus_id: "c",
    document_id: "trial-import-b", revision: "a".repeat(64), text_sha256: "b".repeat(64) }) }, "choose-old");
} }));
jest.mock("./WorkflowOverview", () => ({ __esModule: true, default: ({ recipe, onSelect }: any) => {
  const React = require("react");
  return React.createElement("nav", {}, recipe.stages.map((stage: any) =>
    React.createElement("button", { key: stage.id, onClick: () => onSelect(stage.id) }, stage.id)));
} }));

const types: RecipeStageType[] = [
  { type: "annotation", output: "annotations", inputs: [], tools: [] },
  { type: "cq", output: "cqs", inputs: [], tools: [] },
  { type: "plan", output: "plan", inputs: [{ name: "annotations", accepts: "annotations", required: false },
    { name: "cqs", accepts: "cqs", required: false }, { name: "prior_model", accepts: "model", required: false }], tools: [] },
  { type: "model", output: "model", inputs: [{ name: "plan", accepts: "plan", required: true }], tools: ["term_details"] },
];
const recipe: RecipeSet = { schema_version: 2, id: "work", stages: [
  { id: "annotate", parser: "annotation", validator: "annotation", inputs: {}, messages: [{ role: "user", template: "{intent}" }] },
  { id: "plan", parser: "plan", validator: "plan", inputs: {}, messages: [{ role: "user", template: "Questions" }] },
  { id: "model", parser: "model", validator: "model", inputs: { plan: "plan" },
    messages: [{ role: "user", template: "Use {input.plan}" }] },
] };

test("installed followups can upgrade the selected stage and retain role/text in copied YAML", () => {
  const onChange = jest.fn();
  const catalog = types.map(type => ({ ...type,
    starter_feedback: [{ role: "developer" as const, template: "Korrigieren: {issues}" }],
    starter_finish: [{ role: "user" as const, template: "Mit vorhandenen Belegen abschließen." }],
  }));
  render(<RecipeStagesEditor recipe={recipe} types={catalog} busy={false} onChange={onChange} onAdd={jest.fn()} />);
  const feedback = screen.getByRole("group", { name: "threads.recipeFollowup.feedback" });
  fireEvent.click(within(feedback).getByRole("button", { name: "threads.recipeUseInstalledFollowup" }));
  const updated = onChange.mock.calls[0][0] as RecipeSet;
  expect(updated.stages[0].feedback).toEqual(catalog[0].starter_feedback);
  const copy = copyRecipe(updated);
  expect(copy.stages[0].feedback).not.toBe(updated.stages[0].feedback);
  expect(recipeContent(copy)).toContain("Korrigieren: {issues}");
  expect(within(feedback).getByRole("option", { name: "{issues}" })).not.toBeNull();
  expect(within(feedback).queryByRole("option", { name: "{intent}" })).toBeNull();
});

test("review pause survives recipe copy and YAML while false remains omitted", () => {
  const onChange = jest.fn();
  render(<RecipeStagesEditor recipe={recipe} types={types} busy={false} onChange={onChange} onAdd={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "plan" }));
  fireEvent.click(screen.getByRole("checkbox", { name: "threads.recipeReviewAfter" }));
  const checked = onChange.mock.calls[0][0] as RecipeSet;
  expect(checked.stages[1].review_after).toBe(true);
  expect(recipeContent(copyRecipe(checked))).toContain("review_after: true");
  const view = render(<RecipeStagesEditor recipe={checked} types={types} busy={false}
    onChange={onChange} onAdd={jest.fn()} />);
  fireEvent.click(screen.getAllByRole("button", { name: "plan" })[1]);
  fireEvent.click(screen.getAllByRole("checkbox", { name: "threads.recipeReviewAfter" })[1]);
  const unchecked = onChange.mock.calls[1][0] as RecipeSet;
  expect(unchecked.stages[1]).not.toHaveProperty("review_after");
  expect(recipeContent(unchecked)).not.toContain("review_after");
  view.unmount();
});

test("input selection adds a typed binding without rewriting existing prompt text", () => {
  const onChange = jest.fn();
  render(<RecipeStagesEditor recipe={recipe} types={types} busy={false} onChange={onChange} onAdd={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "plan" }));
  expect(screen.getAllByLabelText("threads.recipeInput")).toHaveLength(1);
  fireEvent.change(screen.getByLabelText("threads.recipeInput"), { target: { value: "annotate" } });
  const revised = onChange.mock.calls[0][0] as RecipeSet;
  expect(revised.stages[1].inputs).toEqual({ annotations: "annotate" });
  expect(revised.stages[1].messages).toEqual([
    { role: "user", template: "Questions" }, { role: "user", template: "{input.annotations}" },
  ]);
  expect((screen.getByRole("button", { name: "threads.recipeRemoveStage" }) as HTMLButtonElement).disabled).toBe(true);
});

test("an existing optional binding remains visible even if its producer is unavailable", () => {
  const stale: RecipeSet = { ...recipe, stages: recipe.stages.map(stage => stage.id === "plan" ?
    { ...stage, inputs: { prior_model: "older_model" } } : stage) };
  render(<RecipeStagesEditor recipe={stale} types={types} busy={false} onChange={jest.fn()} onAdd={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "plan" }));
  expect(screen.getAllByLabelText("threads.recipeInput")).toHaveLength(2);
  expect((screen.getAllByLabelText("threads.recipeInput")[1] as HTMLSelectElement).value).toBe("older_model");
});

test("renaming a stage keeps its editor open and rebinds downstream inputs", () => {
  function Harness() {
    const [current, setCurrent] = React.useState(recipe);
    return <><RecipeStagesEditor recipe={current} types={types} busy={false} onChange={setCurrent} onAdd={jest.fn()} />
      <output data-testid="downstream">{current.stages[2].inputs?.plan}</output></>;
  }
  render(<Harness />);
  fireEvent.click(screen.getByRole("button", { name: "plan" }));
  const input = screen.getByLabelText("threads.recipeStageId") as HTMLInputElement;
  input.focus();
  fireEvent.change(input, { target: { value: "" } });
  expect(screen.getByLabelText("threads.recipeStageId")).toBe(input);
  // Focus retention is a browser-native interaction contract for the controlled stage id field.
  // eslint-disable-next-line testing-library/no-node-access -- Assert native focus stays on the edited input.
  expect(global.document.activeElement).toBe(input);
  for (const value of ["n", "ne", "new_plan"]) {
    fireEvent.change(input, { target: { value } });
    // Focus retention is a browser-native interaction contract for the controlled stage id field.
    // eslint-disable-next-line testing-library/no-node-access -- Assert native focus stays on the edited input.
    expect(global.document.activeElement).toBe(input);
    expect(screen.getByLabelText("threads.recipeStageId")).toBe(input);
  }
  expect(screen.getByTestId("downstream").textContent).toBe("new_plan");
});

test("an unbound second CQ step points to the plan input without changing its existing selection", () => {
  const withQuestions: RecipeSet = { ...recipe, stages: [
    { id: "cq_2", parser: "cq", validator: "cq", inputs: {}, messages: [{ role: "user", template: "Questions" }] },
    { id: "cq_3", parser: "cq", validator: "cq", inputs: {}, messages: [{ role: "user", template: "Other questions" }] },
    { ...recipe.stages[1], inputs: { cqs: "cq_2" }, messages: [{ role: "user", template: "{input.cqs}" }] },
    recipe.stages[2],
  ] };
  render(<RecipeStagesEditor recipe={withQuestions} types={types} busy={false} onChange={jest.fn()} onAdd={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "cq_3" }));
  expect(screen.getByText("threads.recipeCqUnbound")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "plan" }));
  expect((screen.getAllByLabelText("threads.recipeInput").find(input =>
    (input as HTMLSelectElement).value === "cq_2") as HTMLSelectElement).value).toBe("cq_2");
  expect(screen.getByRole("option", { name: "cq_3" })).toBeTruthy();
});

test("catalogued external CQ source binds the plan and adds its prompt input", () => {
  const catalog = types.map(type => type.type === "plan" ? { ...type, inputs: type.inputs.map(port =>
    port.name === "cqs" ? { ...port, external_sources: [{ id: "prepared.cqs", label: "Selected CQ decision" }] } : port) } : type);
  const onChange = jest.fn();
  render(<RecipeStagesEditor recipe={recipe} types={catalog} busy={false} onChange={onChange} onAdd={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "plan" }));
  fireEvent.change(screen.getAllByLabelText("threads.recipeInput")[1], { target: { value: "prepared.cqs" } });
  const revised = onChange.mock.calls[0][0] as RecipeSet;
  expect(revised.stages[1].inputs?.cqs).toBe("prepared.cqs");
  expect(revised.stages[1].messages.some(message => message.template.includes("{input.cqs}"))).toBe(true);
  expect(validOrder(revised.stages, catalog)).toBe(true);
});

test("selected accepted annotations use the same typed port as a generated annotation stage", () => {
  const catalog = types.map(type => type.type === "plan" ? { ...type, inputs: type.inputs.map(port =>
    port.name === "annotations" ? { ...port, external_sources: [
      { id: "prepared.annotations", label: "Selected accepted annotations" }] } : port) } : type);
  const onChange = jest.fn();
  render(<RecipeStagesEditor recipe={recipe} types={catalog} busy={false} onChange={onChange} onAdd={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "plan" }));
  const annotations = screen.getAllByLabelText("threads.recipeInput")[0];
  expect(screen.getByRole("option", { name: "annotate" })).toBeTruthy();
  expect(screen.getByRole("option", { name: "Selected accepted annotations" })).toBeTruthy();
  fireEvent.change(annotations, { target: { value: "prepared.annotations" } });
  const revised = onChange.mock.calls[0][0] as RecipeSet;
  expect(revised.stages[1].inputs?.annotations).toBe("prepared.annotations");
  expect(revised.stages[1].messages.some(message => message.template.includes("{input.annotations}"))).toBe(true);
  expect(validOrder(revised.stages, catalog)).toBe(true);
});

test("catalogued artifact stages can end a recipe and bind distinct model ports", () => {
  const artifactTypes: RecipeStageType[] = [
    ...types,
    { type: "tbox", output: "tbox", inputs: [], tools: [] },
    { type: "abox", output: "abox", inputs: [], tools: [] },
    { type: "shacl", output: "shacl", inputs: [], tools: [] },
  ];
  const partial: RecipeSet = { schema_version: 2, id: "ontology", stages: [
    { id: "tbox", parser: "tbox", validator: "tbox", inputs: {},
      messages: [{ role: "user", template: "Propose ontology" }] },
  ] };
  expect(validOrder(partial.stages, artifactTypes)).toBe(true);
  const composed: RecipeSet = { ...recipe, stages: [recipe.stages[1], partial.stages[0],
    { id: "abox", parser: "abox", validator: "abox", inputs: {}, messages: [] },
    { id: "shacl", parser: "shacl", validator: "shacl", inputs: {}, messages: [] },
    { ...recipe.stages[2], inputs: { plan: "plan" } },
  ] };
  const catalog = artifactTypes.map(type => type.type === "model" ? { ...type, inputs: [
    ...type.inputs, { name: "tbox", accepts: "tbox", required: false },
    { name: "abox", accepts: "abox", required: false },
    { name: "shacl", accepts: "shacl", required: false },
  ] } : type);
  const onChange = jest.fn();
  render(<RecipeStagesEditor recipe={composed} types={catalog} busy={false} onChange={onChange} onAdd={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "model" }));
  for (const id of ["tbox", "abox", "shacl"])
    expect(screen.getAllByRole("option", { name: id }).length).toBeGreaterThan(0);
  const tboxInput = within(screen.getByRole("region", { name: "threads.recipeSelectedStep" }))
    .getAllByRole("combobox").find(input => within(input).queryByRole("option", { name: "tbox" }));
  fireEvent.change(tboxInput!, { target: { value: "tbox" } });
  const revised = onChange.mock.calls[0][0] as RecipeSet;
  expect(revised.stages[4].inputs?.tbox).toBe("tbox");
  expect(revised.stages[4].messages.some(message => message.template.includes("{input.tbox}"))).toBe(true);
});

test("inserting another ontology stage preserves the model's chosen producer until explicitly rebound", () => {
  const ontology = { id: "tbox_1", parser: "tbox" as const, validator: "tbox" as const, inputs: {},
    messages: [{ role: "user" as const, template: "Ontology" }] };
  const ontologyType: RecipeStageType = { type: "tbox", output: "tbox", inputs: [], tools: [] };
  const catalog: RecipeStageType[] = [...types, ontologyType]
    .map(type => type.type === "model" ? { ...type, inputs: [...type.inputs,
      { name: "tbox", accepts: "tbox", required: false }] } : type);
  const initial: RecipeSet = { ...recipe, stages: [recipe.stages[1], ontology,
    { ...recipe.stages[2], inputs: { plan: "plan", tbox: "tbox_1" },
      messages: [{ role: "user", template: "Use {input.plan} and {input.tbox}" }] }] };
  const inserted = insertRecipeStage(initial, ontology, catalog.find(type => type.type === "tbox")!, catalog);
  expect(inserted.stages.map(stage => stage.id)).toEqual(["plan", "tbox_1", "tbox_2", "model"]);
  expect(inserted.stages[3].inputs?.tbox).toBe("tbox_1");
  const onChange = jest.fn();
  render(<RecipeStagesEditor recipe={inserted} types={catalog} busy={false} onChange={onChange} onAdd={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "model" }));
  const tboxInput = within(screen.getByRole("region", { name: "threads.recipeSelectedStep" }))
    .getAllByRole("combobox").find(input => within(input).queryByRole("option", { name: "tbox_2" }));
  fireEvent.change(tboxInput!, { target: { value: "tbox_2" } });
  const rebound = onChange.mock.calls[0][0] as RecipeSet;
  expect(rebound.stages[3].inputs?.tbox).toBe("tbox_2");
  expect(rebound.stages[3].messages[0].template).toContain("{input.tbox}");
});

test("catalogued deterministic verification binds three parts without prompt or tools", () => {
  const refs = (["tbox", "abox", "shacl"] as const).map(type => ({ id: type, parser: type,
    validator: type, inputs: {}, tools: [], messages: [{ role: "user" as const, template: type }] }));
  const deterministicType: RecipeStageType = { type: "verify_abox", output: "verification",
    execution_mode: "deterministic", starter_messages: [], tools: [], inputs: [
      { name: "tbox", accepts: "tbox", required: true },
      { name: "abox", accepts: "abox", required: true },
      { name: "shacl", accepts: "shacl", required: true },
    ] };
  const catalog: RecipeStageType[] = [...types,
    ...refs.map(ref => ({ type: ref.parser, output: ref.parser, inputs: [], tools: [] })), deterministicType];
  const prior: RecipeSet = { schema_version: 2, id: "verify", stages: [
    ...refs,
    { id: "model", parser: "model", validator: "model", inputs: {}, messages: [] },
  ] };
  const verify = { id: "verify_abox", parser: "verify_abox" as const, validator: "verify_abox" as const,
    inputs: {}, tools: [], messages: [], review_after: true };
  const result = insertRecipeStage(prior, verify, deterministicType, catalog);
  expect(result.stages.at(-1)).toMatchObject({ parser: "verify_abox",
    inputs: { tbox: "tbox", abox: "abox", shacl: "shacl" }, messages: [], tools: [] });
  expect(result.stages.at(-1)).not.toHaveProperty("review_after");
  expect(validOrder(result.stages, catalog)).toBe(true);
  render(<RecipeStagesEditor recipe={result} types={catalog} busy={false} onChange={jest.fn()} onAdd={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "verify_abox_2" }));
  expect(screen.getByText("threads.recipeDeterministicStep")).toBeTruthy();
  expect(screen.queryByLabelText("threads.recipePromptSection")).toBeNull();
  expect(screen.getAllByLabelText(/threads.recipeInput/)).toHaveLength(3);
});

test("renaming a reusable component updates active references and keeps escaped text literal", () => {
  const withBlock: RecipeSet = { ...recipe, blocks: { block_1: "Evidence rules" },
    stages: recipe.stages.map(stage => stage.id === "plan" ? { ...stage, messages: [
      { role: "user", template: "{{block.block_1}} {block.block_1}" },
    ] } : stage) };
  function Harness() {
    const [current, setCurrent] = React.useState(withBlock);
    return <><RecipeStagesEditor recipe={current} types={types} busy={false} onChange={setCurrent} onAdd={jest.fn()} />
      <output data-testid="block-recipe">{recipeContent(current)}</output></>;
  }
  render(<Harness />);
  const name = screen.getByLabelText("threads.recipeComponentName");
  fireEvent.change(name, { target: { value: "evidence_rules" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeRenameComponent" }));
  const content = screen.getByTestId("block-recipe").textContent ?? "";
  expect(content).toContain("evidence_rules: Evidence rules");
  expect(content).toContain("{{block.block_1}} {block.evidence_rules}");
  expect(content).not.toContain("block_1: Evidence rules");
});

test("the shared marker palette inserts examples at a text component caret", () => {
  const initial: RecipeSet = { ...recipe, blocks: { evidence_rules: "Before after" } };
  function Harness() {
    const [current, setCurrent] = React.useState(initial);
    return <><RecipeStagesEditor recipe={current} types={types} busy={false} onChange={setCurrent} onAdd={jest.fn()} />
      <output data-testid="block-body">{current.blocks?.evidence_rules}</output></>;
  }
  render(<Harness />);
  const section = screen.getByRole("region", { name: "threads.recipeTextComponents" });
  const textarea = within(section).getByLabelText("evidence_rules") as HTMLTextAreaElement;
  act(() => textarea.focus());
  textarea.setSelectionRange(7, 7); fireEvent.select(textarea);
  fireEvent.change(within(section).getByRole("combobox", { name: "threads.recipeInsertComponentMarker" }),
    { target: { value: "examples.datamodel" } });
  fireEvent.change(within(section).getByLabelText("threads.recipeExampleCount"), { target: { value: "2" } });
  fireEvent.click(within(section).getByRole("button", { name: "threads.recipeInsert" }));
  expect(screen.getByTestId("block-body").textContent).toBe("Before {examples.datamodel:2}after");
});

test("a material used through a reusable component cannot be removed", () => {
  const withMaterial: RecipeSet = { ...recipe,
    blocks: { evidence: "{material.material_1}" },
    materials: { material_1: { project_id: "p", corpus_id: "c", document_id: "source-a",
      revision: "a".repeat(64), text_sha256: "b".repeat(64) } },
    stages: recipe.stages.map(stage => stage.id === "plan" ?
      { ...stage, messages: [{ role: "user", template: "{block.evidence}" }] } : stage) };
  render(<RecipeStagesEditor recipe={withMaterial} types={types} busy={false} onChange={jest.fn()} onAdd={jest.fn()} />);
  expect((screen.getByRole("button", { name: "threads.recipeRemoveMaterial" }) as HTMLButtonElement).disabled).toBe(true);
});

test("switching stages closes an unfinished source revision choice", () => {
  const onChange = jest.fn();
  const withAt: RecipeSet = { ...recipe, stages: recipe.stages.map(stage =>
    stage.id === "plan" || stage.id === "model" ? { ...stage,
      messages: [{ role: "user", template: "Use @tri" }] } : stage) };
  render(<RecipeStagesEditor recipe={withAt} types={types} busy={false} onChange={onChange} onAdd={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "plan" }));
  const textarea = screen.getByLabelText("threads.recipePromptSection") as HTMLTextAreaElement;
  act(() => textarea.focus());
  textarea.setSelectionRange(8, 8); fireEvent.select(textarea);
  fireEvent.click(screen.getByRole("button", { name: "pick-source" }));
  expect(screen.getByRole("button", { name: "choose-old" })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "model" }));
  expect(screen.queryByRole("button", { name: "choose-old" })).toBeNull();
  expect((screen.getByLabelText("threads.recipePromptSection") as HTMLTextAreaElement).value).toBe("Use @tri");
  expect(onChange).not.toHaveBeenCalled();
});


test("saved output binding declares a typed alias, preserves it in YAML and removes unused declarations", () => {
  const catalog = types.map(type => ({ ...type, inputs: type.inputs.map(port => ({ ...port, saved_artifact: true })) }));
  const onChange = jest.fn();
  const view = render(<RecipeStagesEditor recipe={recipe} types={catalog} busy={false} onChange={onChange} onAdd={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "model" }));
  fireEvent.change(screen.getByLabelText(/threads.recipeInput/), { target: { value: "saved-output" } });
  const saved = onChange.mock.calls[0][0] as RecipeSet;
  expect(saved.external_inputs).toEqual({ saved_plan: "plan" });
  expect(saved.stages[2].inputs).toEqual({ plan: "external.saved_plan" });
  expect(recipeContent(copyRecipe(saved))).toContain("external.saved_plan");
  expect(validOrder(saved.stages, catalog, saved.external_inputs)).toBe(true);
  expect(validOrder(saved.stages, catalog, { saved_plan: "model" })).toBe(false);
  view.rerender(<RecipeStagesEditor recipe={saved} types={catalog} busy={false} onChange={onChange} onAdd={jest.fn()} />);
  expect((screen.getByLabelText(/threads.recipeInput/) as HTMLSelectElement).value).toBe("external.saved_plan");
  fireEvent.change(screen.getByLabelText(/threads.recipeInput/), { target: { value: "plan" } });
  const local = onChange.mock.calls[1][0] as RecipeSet;
  expect(local.external_inputs).toBeUndefined();
  expect(local.stages[2].inputs).toEqual({ plan: "plan" });
});
