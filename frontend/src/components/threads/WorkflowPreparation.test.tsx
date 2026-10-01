import { fixturePromptSource } from "../../threads/testFixtures";
import React from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import WorkflowPreparation from "./WorkflowPreparation";
import { ApiClient } from "../../api/client";
import { WorkflowPreview } from "../../threads/types";
import { ModelSelection } from "../../types/modelCatalog";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
const selection = { provider: "test" as const, model: "test", connection_id: "installation" };
jest.mock("./GenerationModelPicker", () => ({ __esModule: true, default: ({ onPreview, onGenerate, disabled }: {
  onPreview: (selection: ModelSelection) => Promise<void>; onGenerate: (selection: ModelSelection) => Promise<void>;
  disabled: boolean;
}) => <div><button onClick={() => void onPreview(selection)}>preview</button>
  <button disabled={disabled} onClick={() => void onGenerate(selection)}>run</button></div> }));

const result: WorkflowPreview = { task: "datamodel", prepared_input_sha256: "a".repeat(64),
  prompt: { source: { ...fixturePromptSource, commit_sha: "b".repeat(40) }, sha256: "c".repeat(64), set_id: "installed" },
  selection, sources: [], examples: [], example_actual_count: 0, example_sources: [], example_selection_warnings: [], example_selection_reason: "none",
  context: { identity_sha256: "d".repeat(64), knowledge_mode: "full", interpretation_allowed: false },
  stages: [{ stage_id: "plan", parser: "plan", depends_on: [], status: "ready",
    messages: [{ role: "user", content: "Rendered source" }], estimated_prompt_tokens: 5 }] };
const options = { knowledge_modes: ["full", "ranked"] as Array<"full" | "ranked">,
  max_example_count: 4, default_example_count: 2, interpretation_allowed: true,
  default_knowledge_mode: "full" as const, default_interpretation_allowed: false };

test("context changes invalidate the prepared run and require a new preview", async () => {
  const onPreview = jest.fn(async () => result);
  const onRun = jest.fn(async () => {});
  render(<WorkflowPreparation api={{} as ApiClient} ownerId="owner" useCase="ontology" selectId="picker"
    buttonLabel="Run" busy={false} disabled={false} requestKey="thread:1" contextOptions={options}
    onPreview={onPreview} onRun={onRun} />);
  expect((screen.getByRole("button", { name: "run" }) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "preview" }));
  await waitFor(() => expect((screen.getByRole("button", { name: "run" }) as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByRole("button", { name: "run" }));
  expect(onRun).toHaveBeenCalledWith(selection, { knowledge_mode: "full", example_count: 2,
    interpretation_allowed: false }, result.prepared_input_sha256);
  fireEvent.change(screen.getByLabelText("threads.workflowExamples"), { target: { value: "3" } });
  expect((screen.getByRole("button", { name: "run" }) as HTMLButtonElement).disabled).toBe(true);
  expect(onRun).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("button", { name: "preview" }));
  await waitFor(() => expect((screen.getByRole("button", { name: "run" }) as HTMLButtonElement).disabled).toBe(false));
  expect(onPreview).toHaveBeenLastCalledWith(selection, { knowledge_mode: "full", example_count: 3,
    interpretation_allowed: false });
});

test("automatic example count stays null and clearing an explicit count invalidates preview", async () => {
  const onPreview = jest.fn(async () => result);
  const onRun = jest.fn(async () => {});
  render(<WorkflowPreparation api={{} as ApiClient} ownerId="owner" useCase="ontology" selectId="picker"
    buttonLabel="Run" busy={false} disabled={false} requestKey="thread:1"
    contextOptions={{ ...options, default_example_count: null }} onPreview={onPreview} onRun={onRun} />);
  const examples = screen.getByLabelText("threads.workflowExamples") as HTMLInputElement;
  expect(examples.value).toBe("");
  expect(examples.placeholder).toBe("threads.workflowExamplesAutomatic");
  fireEvent.click(screen.getByRole("button", { name: "preview" }));
  await waitFor(() => expect((screen.getByRole("button", { name: "run" }) as HTMLButtonElement).disabled).toBe(false));
  expect(onPreview).toHaveBeenLastCalledWith(selection, expect.objectContaining({ example_count: null }));

  fireEvent.change(examples, { target: { value: "0" } });
  expect(examples.value).toBe("0");
  expect((screen.getByRole("button", { name: "run" }) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "preview" }));
  await waitFor(() => expect((screen.getByRole("button", { name: "run" }) as HTMLButtonElement).disabled).toBe(false));
  expect(onPreview).toHaveBeenLastCalledWith(selection, expect.objectContaining({ example_count: 0 }));

  fireEvent.change(examples, { target: { value: "" } });
  expect(examples.value).toBe("");
  expect((screen.getByRole("button", { name: "run" }) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "preview" }));
  await waitFor(() => expect((screen.getByRole("button", { name: "run" }) as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByRole("button", { name: "run" }));
  expect(onRun).toHaveBeenLastCalledWith(selection, expect.objectContaining({ example_count: null }),
    result.prepared_input_sha256);
});

test("late preview from a previous input cannot authorize a run", async () => {
  let resolveFirst!: (value: WorkflowPreview) => void;
  const onPreview = jest.fn().mockImplementationOnce(() => new Promise<WorkflowPreview>(resolve => { resolveFirst = resolve; }))
    .mockResolvedValue(result);
  const onRun = jest.fn(async () => {});
  const view = render(<WorkflowPreparation api={{} as ApiClient} ownerId="owner" useCase="ontology" selectId="picker"
    buttonLabel="Run" busy={false} disabled={false} requestKey="thread:1" contextOptions={options}
    onPreview={onPreview} onRun={onRun} />);
  fireEvent.click(screen.getByRole("button", { name: "preview" }));
  view.rerender(<WorkflowPreparation api={{} as ApiClient} ownerId="owner" useCase="ontology" selectId="picker"
    buttonLabel="Run" busy={false} disabled={false} requestKey="thread:2" contextOptions={options}
    onPreview={onPreview} onRun={onRun} />);
  await act(async () => resolveFirst(result));
  expect((screen.getByRole("button", { name: "run" }) as HTMLButtonElement).disabled).toBe(true);
  expect(onRun).not.toHaveBeenCalled();
});

test("existing-schema policy requires a fresh preview and is sent with the run", async () => {
  const onPreview = jest.fn(async () => result);
  const onRun = jest.fn(async () => {});
  render(<WorkflowPreparation api={{} as ApiClient} ownerId="owner" useCase="ontology" selectId="picker"
    buttonLabel="Run" busy={false} disabled={false} requestKey="thread:1"
    contextOptions={{ ...options, schema_term_modes: ["extend_owned", "existing_only"],
      default_schema_term_mode: "extend_owned" }} onPreview={onPreview} onRun={onRun} />);
  fireEvent.click(screen.getByRole("button", { name: "preview" }));
  await waitFor(() => expect((screen.getByRole("button", { name: "run" }) as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByLabelText("threads.workflowExistingTermsOnly"));
  expect((screen.getByRole("button", { name: "run" }) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "preview" }));
  await waitFor(() => expect((screen.getByRole("button", { name: "run" }) as HTMLButtonElement).disabled).toBe(false));
  expect(onPreview).toHaveBeenLastCalledWith(selection, expect.objectContaining({ schema_term_mode: "existing_only" }));
  fireEvent.click(screen.getByRole("button", { name: "run" }));
  expect(onRun).toHaveBeenCalledWith(selection, expect.objectContaining({ schema_term_mode: "existing_only" }),
    result.prepared_input_sha256);
});

test("preview explains missing examples without exposing backend reason codes", async () => {
  const onPreview = jest.fn(async () => ({ ...result, example_selection_reason: "configured_index_missing; no_accepted_examples" }));
  const view = render(<WorkflowPreparation api={{} as ApiClient} ownerId="owner" useCase="ontology" selectId="picker"
    buttonLabel="Run" busy={false} disabled={false} requestKey="thread:1" contextOptions={options}
    onPreview={onPreview} onRun={jest.fn(async () => {})} />);
  fireEvent.click(screen.getByRole("button", { name: "preview" }));
  await screen.findByText(text => text.startsWith("threads.workflowExampleIndexMissing"));
  expect(view.container.textContent).not.toContain("configured_index_missing");
  onPreview.mockResolvedValue({ ...result, example_selection_reason: "disabled_by_context_choice" });
  fireEvent.click(screen.getByRole("button", { name: "preview" }));
  await waitFor(() => expect(screen.queryByText("threads.workflowExampleIndexMissing · threads.workflowNoAcceptedExamples")).toBeNull());
  expect(view.container.textContent).not.toContain("disabled_by_context_choice");
});

test("typed example preview groups tasks once and keeps exact accepted provenance collapsed", async () => {
  const document = { project_id: "p", corpus_id: "c", document_id: "RG-1", revision: "1",
    text_sha256: "a".repeat(64) };
  const evidence = { ...document, document_id: "RG-evidence", revision: "2" };
  const source = { document, evidence_documents: [evidence],
    accepted: { operation_id: "share-1", actor_id: "owner", run_id: "run-1",
      reference: { kind: "model", producer_id: "model", sha256: "c".repeat(64) } }, accepted_output_sha256: "b".repeat(64) };
  const onPreview = jest.fn(async () => ({ ...result, example_sources: [source], example_groups: [
    { task: "datamodel" as const, examples: [document], example_sources: [source], requested_count: 1,
      actual_count: 1, selection_reason: "selected", selection_warnings: [] },
  ] }));
  render(<WorkflowPreparation api={{} as ApiClient} ownerId="owner" useCase="ontology" selectId="picker"
    buttonLabel="Run" busy={false} disabled={false} requestKey="thread:1"
    onPreview={onPreview} onRun={jest.fn(async () => {})} />);
  fireEvent.click(screen.getByRole("button", { name: "preview" }));
  expect(await screen.findByText("threads.workflowExampleTask.datamodel")).toBeTruthy();
  expect(screen.getByText(/threads.workflowExampleGroupSummary/)).toBeTruthy();
  expect(screen.getAllByText("threads.workflowAcceptedProvenance")).toHaveLength(1);
  expect(screen.getByText(/threads.workflowAcceptedRevision/)).toBeTruthy();
  expect(screen.getByText(JSON.stringify(document))).toBeTruthy();
  expect(screen.getByText(JSON.stringify(evidence))).toBeTruthy();
  expect(screen.getByText(JSON.stringify(source.accepted))).toBeTruthy();
  expect(screen.getByText(source.accepted_output_sha256)).toBeTruthy();
});

test("preview shows the exact selected decision and its questions", async () => {
  const onPreview = jest.fn(async () => ({ ...result, selected_cqs: { thread_id: "thread-1",
    decision_item_id: "decision-1", result_sha256: "e".repeat(64),
    questions: [{ id: "q1", question: "Who petitioned?", rationale: "Reviewed source", scope: "document" as const }],
    unresolved: ["Identity remains open"] } }));
  render(<WorkflowPreparation api={{} as ApiClient} ownerId="owner" useCase="ontology" selectId="picker"
    buttonLabel="Run" busy={false} disabled={false} requestKey="thread:1"
    onPreview={onPreview} onRun={jest.fn(async () => {})} />);
  fireEvent.click(screen.getByRole("button", { name: "preview" }));
  expect(await screen.findByText(/Who petitioned/)).toBeTruthy();
  expect(screen.getByText(/decision-1/)).toBeTruthy();
  expect(screen.getByText(/Identity remains open/)).toBeTruthy();
});

test("an explicit-only recipe owns its example count and sends no attempt override", async () => {
  const onPreview = jest.fn(async () => result);
  const onRun = jest.fn(async () => {});
  render(<WorkflowPreparation api={{} as ApiClient} ownerId="owner" useCase="ontology" selectId="picker"
    buttonLabel="Run" busy={false} disabled={false} requestKey="recipe:examples-3" contextOptions={options}
    explicitExampleMax={3} onPreview={onPreview} onRun={onRun} />);
  expect(screen.queryByLabelText("threads.workflowExamples")).toBeNull();
  expect(screen.getByText("threads.workflowExamplesInRecipe")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "preview" }));
  await waitFor(() => expect((screen.getByRole("button", { name: "run" }) as HTMLButtonElement).disabled).toBe(false));
  expect(onPreview).toHaveBeenCalledWith(selection, expect.objectContaining({ example_count: null }));
  fireEvent.click(screen.getByRole("button", { name: "run" }));
  expect(onRun).toHaveBeenCalledWith(selection, expect.objectContaining({ example_count: null }),
    result.prepared_input_sha256);
});

test("preview shows pinned material and accepted-example provenance with full identity in disclosure", async () => {
  const material = { project_id: "p", corpus_id: "c", document_id: "trial-import-b",
    revision: "a".repeat(64), text_sha256: "b".repeat(64) };
  const onPreview = jest.fn(async () => ({ ...result,
    prompt: { ...result.prompt, source: { scope: "personal" as const, owner_id: "historian", repository: "org/prompts", path: "prompts/personal/historian/rules.yaml",
      commit_sha: "e".repeat(40) } },
    reference_materials: [material], materials: [{ alias: "bea", document: material,
      source_id: "source-frozen", role: "reference" as const }],
    examples: [material], example_requested_count: 2, example_actual_count: 1,
    example_selection_warnings: ["accepted record unavailable: other"],
    example_sources: [{ document: material, accepted: { operation_id: "op-1", actor_id: "owner", run_id: "run-1",
      reference: { kind: "model", producer_id: "model", sha256: "c".repeat(64) } },
      accepted_output_sha256: "f".repeat(64) }],
  }));
  const view = render(<WorkflowPreparation api={{} as ApiClient} ownerId="owner" useCase="ontology" selectId="picker"
    buttonLabel="Run" busy={false} disabled={false} requestKey="recipe:material" contextOptions={options}
    onPreview={onPreview} onRun={jest.fn(async () => {})} />);
  fireEvent.click(screen.getByRole("button", { name: "preview" }));
  await waitFor(() => expect(view.container.textContent).toContain("bea · trial-import-b"));
  expect(view.container.textContent).toContain("accepted record unavailable: other");
  fireEvent.click(screen.getByText("threads.workflowExactProvenance"));
  expect(view.container.textContent).toContain("org/prompts / prompts/personal/historian/rules.yaml");
  expect(view.container.textContent).toContain(material.revision);
  expect(view.container.textContent).toContain("run-1");
  expect(view.container.textContent).toContain("c".repeat(64));
});
