import React from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ApiClient } from "../../api/client";
import { RecipeDocument, RecipePreview, RecipeSet } from "../../threads/recipes";
import RecipeControl from "./RecipeControl";
import { clearThreadWorkspaceMemory, getThreadRecipeSelection, setThreadRecipeSelection } from "../../threads/workspaceMemory";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("../source/SourceSuggestions", () => ({ __esModule: true, default: ({ children }: any) =>
  children({ comboboxProps: {}, handleKeyDown: () => {} }) }));
jest.mock("./WorkflowOverview", () => ({ __esModule: true, default: ({ recipe, onSelect }: any) => {
  const React = require("react");
  return React.createElement("nav", {}, recipe.stages.map((stage: any) =>
    React.createElement("button", { key: stage.id, onClick: () => onSelect(stage.id) }, stage.id)));
} }));

const recipe: RecipeSet = { schema_version: 2, id: "model_default", stages: [
  { id: "plan", parser: "plan", validator: "plan", messages: [{ role: "user", template: "Plan {intent}" }] },
  { id: "model", parser: "model", validator: "model", inputs: { plan: "plan" },
    messages: [{ role: "user", template: "Model {input.plan}" }] },
] };
const document: RecipeDocument = { source: { scope: "default", commit_sha: "a".repeat(40) },
  content: "unused", prompt_set: recipe, can_write: true };
const preview: RecipePreview = { task: "datamodel", prompt_sha256: "b".repeat(64), prompt_set: recipe };
const annotationDocument: RecipeDocument = { ...document, prompt_set: { schema_version: 2, id: "annotation_default", stages: [
  { id: "annotate", parser: "annotation", validator: "annotation", messages: [
    { role: "user", template: "Use {intent} {allowed_labels} {guidelines} {document.header} {document.subentries}" },
  ] },
] } };
const stageTypes = { items: [
  { type: "annotation", output: "annotations", inputs: [], tools: [] },
  { type: "cq", output: "cqs", inputs: [{ name: "prior_model", accepts: "model", required: false }], tools: [],
    starter_messages: [{ role: "user", template:
      "Propose source questions for {intent} using {sources}, {guidelines}, {datamodel.relevant}, {interpretation_policy}, and {proposal_schema}." }] },
  { type: "plan", output: "plan", inputs: [{ name: "annotations", accepts: "annotations", required: false },
    { name: "cqs", accepts: "cqs", required: false }, { name: "prior_model", accepts: "model", required: false }], tools: [] },
  { type: "model", output: "model", inputs: [{ name: "plan", accepts: "plan", required: true },
    { name: "prior_model", accepts: "model", required: false }], tools: ["term_details"] },
] };
const deferred = <T,>() => {
  let resolve!: (value: T) => void;
  let reject!: (reason: Error) => void;
  const promise = new Promise<T>((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
};
const setup = (api: ApiClient, starterItems: unknown[] = []) => {
  const onChoiceChange = jest.fn();
  const onPendingChange = jest.fn();
  const wrapped = { ...api, get: (path: string) => path.includes("/stage-types") ? Promise.resolve(stageTypes) :
    path.includes("/starters") ? Promise.resolve({ items: starterItems }) : api.get(path) } as ApiClient;
  const view = render(<RecipeControl api={wrapped} task="datamodel" ownerId="owner" busy={false}
    onChoiceChange={onChoiceChange} onPendingChange={onPendingChange} />);
  return { ...view, onChoiceChange, onPendingChange };
};
const expand = () => fireEvent.click(screen.getByRole("button", { name: "threads.recipeTitle" }));
const threadScope = { threadId: "thread-one", projectId: "project-one", branch: "main" };
const personalSource = { scope: "personal", owner_id: "owner", repository: "team/prompts",
  path: "prompts/personal/owner/my_research.yaml", commit_sha: "c".repeat(40) };
const personalDocument: RecipeDocument = { ...document, source: personalSource,
  prompt_set: { ...recipe, id: "my_research" }, blob_sha: "d".repeat(40) };

beforeEach(clearThreadWorkspaceMemory);

test("reload restores an exact saved recipe to the same run selection after server revalidation", async () => {
  let latest = personalDocument;
  const get = jest.fn((path: string) => Promise.resolve(path.includes("/personal/") ?
    path.includes("commit_sha=") ? personalDocument : latest :
    path.includes("/stage-types") ? stageTypes : path.includes("/starters") ? { items: [] } :
    path.startsWith("/api/prompt-sets/personal?") ? { items: [], next_cursor: null } : document));
  const api = { get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient;
  const firstChoice = jest.fn();
  const firstPending = jest.fn();
  const view = render(<RecipeControl {...threadScope} api={api} task="datamodel" ownerId="owner" busy={false}
    onChoiceChange={firstChoice} onPendingChange={firstPending} />);
  expand();
  await screen.findByLabelText("threads.recipeStageId");
  fireEvent.change(screen.getByLabelText("threads.recipeSavedId"), { target: { value: "my_research" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeLoad" }));
  await waitFor(() => expect(firstChoice).toHaveBeenLastCalledWith({ owner_id: "owner",
    set_id: "my_research", commit_sha: "c".repeat(40) }));
  expect(getThreadRecipeSelection({ ownerId: "owner", projectId: "project-one", branch: "main",
    threadId: "thread-one", task: "datamodel" })).toMatchObject({ repository: personalSource.repository,
      path: personalSource.path, commit_sha: personalSource.commit_sha });
  view.unmount();
  latest = { ...personalDocument, source: { ...personalSource, commit_sha: "e".repeat(40) } };
  const restoredChoice = jest.fn();
  const restoredPending = jest.fn();
  render(<RecipeControl {...threadScope} api={api} task="datamodel" ownerId="owner" busy={false}
    onChoiceChange={restoredChoice} onPendingChange={restoredPending} />);
  await waitFor(() => expect(restoredChoice).toHaveBeenLastCalledWith({ owner_id: "owner",
    set_id: "my_research", commit_sha: "c".repeat(40) }));
  expect(restoredPending).toHaveBeenCalledWith(true);
  expect(restoredPending).toHaveBeenLastCalledWith(false);
  expect(screen.getByText(/my_research/)).toBeTruthy();
  expect(get).toHaveBeenCalledWith(`/api/prompt-sets/personal/owner/my_research?task=datamodel&commit_sha=${"c".repeat(40)}`);
});

test("a changed or missing saved recipe blocks fallback until the researcher chooses installed", async () => {
  const scope = { ownerId: "owner", projectId: "project-one", branch: "main",
    threadId: "thread-one", task: "datamodel" as const };
  setThreadRecipeSelection(scope, { task: "datamodel", owner_id: "owner", set_id: "my_research",
    repository: "team/prompts", branch: "main", commit_sha: "c".repeat(40),
    path: "prompts/personal/owner/my_research.yaml" });
  const changed = { ...personalDocument, source: { ...personalSource, commit_sha: "e".repeat(40) } };
  const get = jest.fn((path: string) => Promise.resolve(path.includes("/personal/") ? changed :
    path.includes("/stage-types") ? stageTypes : path.includes("/starters") ? { items: [] } :
    { ...document, can_write: false }));
  const onChoiceChange = jest.fn();
  const onPendingChange = jest.fn();
  render(<RecipeControl {...threadScope} api={{ get } as unknown as ApiClient} task="datamodel" ownerId="owner"
    busy={false} onChoiceChange={onChoiceChange} onPendingChange={onPendingChange} />);
  expect(await screen.findByText("threads.recipeSelectionChanged")).toBeTruthy();
  await act(async () => {
    expand();
    await new Promise(resolve => setTimeout(resolve, 0));
  });
  expect(screen.getByLabelText("threads.recipeStageId")).toBeTruthy();
  expect(onChoiceChange).toHaveBeenLastCalledWith(null);
  expect(onPendingChange).toHaveBeenLastCalledWith(true);
  expect(getThreadRecipeSelection(scope)?.commit_sha).toBe("c".repeat(40));
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeInstalled" }));
  expect(onPendingChange).toHaveBeenLastCalledWith(false);
  expect(getThreadRecipeSelection(scope)).toBeNull();
});

test("inaccessible saved recipe remains visibly unavailable and cannot select another revision", async () => {
  const scope = { ownerId: "owner", projectId: "project-one", branch: "main",
    threadId: "thread-one", task: "datamodel" as const };
  setThreadRecipeSelection(scope, { task: "datamodel", owner_id: "owner", set_id: "my_research",
    repository: "team/prompts", branch: "main", commit_sha: "c".repeat(40),
    path: "prompts/personal/owner/my_research.yaml" });
  const get = jest.fn((path: string) => path.includes("/personal/") ? Promise.reject(new Error("denied")) :
    Promise.resolve(path.includes("/stage-types") ? stageTypes : path.includes("/starters") ? { items: [] } :
      { ...document, can_write: false }));
  const onChoiceChange = jest.fn();
  const onPendingChange = jest.fn();
  render(<RecipeControl {...threadScope} api={{ get } as unknown as ApiClient} task="datamodel" ownerId="owner"
    busy={false} onChoiceChange={onChoiceChange} onPendingChange={onPendingChange} />);
  expect(await screen.findByText("threads.recipeSelectionUnavailable")).toBeTruthy();
  expect(onChoiceChange).toHaveBeenLastCalledWith(null);
  expect(onPendingChange).toHaveBeenLastCalledWith(true);
});

test("malformed saved selection cannot silently fall back to the installed recipe", () => {
  const scope = { ownerId: "owner", projectId: "project-one", branch: "main",
    threadId: "thread-one", task: "datamodel" as const };
  setThreadRecipeSelection(scope, { task: "datamodel", owner_id: "owner", set_id: "my_research",
    repository: "team/prompts", branch: "main", commit_sha: "c".repeat(40),
    path: "prompts/personal/owner/my_research.yaml" });
  const storageKey = Object.keys(sessionStorage).find(key => key.startsWith("thread-recipe-selection:"));
  expect(storageKey).toBeTruthy();
  sessionStorage.setItem(storageKey!, "{broken-json");
  const onChoiceChange = jest.fn();
  const onPendingChange = jest.fn();
  const get = jest.fn();
  render(<RecipeControl {...threadScope} api={{ get } as unknown as ApiClient} task="datamodel" ownerId="owner"
    busy={false} onChoiceChange={onChoiceChange} onPendingChange={onPendingChange} />);
  expect(screen.getByRole("alert").textContent).toBe("threads.recipeSelectionInvalid");
  expect(onChoiceChange).toHaveBeenLastCalledWith(null);
  expect(onPendingChange).toHaveBeenLastCalledWith(true);
  expect(get).not.toHaveBeenCalled();
  expect(() => getThreadRecipeSelection(scope)).toThrow("invalid stored recipe selection");
});

test("late restoration cannot select a previous thread's private recipe", async () => {
  const scope = { ownerId: "owner", projectId: "project-one", branch: "main",
    threadId: "thread-one", task: "datamodel" as const };
  setThreadRecipeSelection(scope, { task: "datamodel", owner_id: "owner", set_id: "my_research",
    repository: "team/prompts", branch: "main", commit_sha: "c".repeat(40),
    path: "prompts/personal/owner/my_research.yaml" });
  const pending = deferred<RecipeDocument>();
  const get = jest.fn(() => pending.promise);
  const onChoiceChange = jest.fn();
  const onPendingChange = jest.fn();
  const props = { api: { get } as unknown as ApiClient, task: "datamodel" as const, ownerId: "owner",
    projectId: "project-one", branch: "main", busy: false, onChoiceChange, onPendingChange };
  const view = render(<RecipeControl {...props} threadId="thread-one" />);
  expect(onPendingChange).toHaveBeenLastCalledWith(true);
  view.rerender(<RecipeControl {...props} threadId="thread-two" />);
  await act(async () => pending.resolve(personalDocument));
  expect(onChoiceChange).toHaveBeenLastCalledWith(null);
  expect(onPendingChange).toHaveBeenLastCalledWith(false);
  expect(screen.queryByText(/my_research/)).toBeNull();
});

test("saved recipes can be browsed through an empty catalog page", async () => {
  const get = jest.fn((path: string) => Promise.resolve(path.startsWith("/api/prompt-sets/default") ? document :
    path.includes("cursor=next") ? { items: [{ set_id: "my_research", source: { commit_sha: "c".repeat(40) },
      prompt_sha256: "p".repeat(64), blob_sha: "d".repeat(40) }], next_cursor: null } :
    path.startsWith("/api/prompt-sets/personal?") ? { items: [], next_cursor: "next" } :
    { ...document, source: { scope: "personal", commit_sha: "c".repeat(40) },
      prompt_set: { ...recipe, id: "my_research" }, blob_sha: "d".repeat(40) }));
  const { onChoiceChange } = setup({ get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient);
  expand();
  await screen.findByLabelText("threads.recipeStageId");
  fireEvent.click(await screen.findByRole("button", { name: "threads.loadMore" }));
  fireEvent.change(await screen.findByLabelText("threads.recipeSavedBrowse"), { target: { value: "my_research" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeLoad" }));
  await waitFor(() => expect(onChoiceChange).toHaveBeenLastCalledWith({ owner_id: "owner", set_id: "my_research",
    commit_sha: "c".repeat(40) }));
  expect(get).toHaveBeenCalledWith("/api/prompt-sets/personal?task=datamodel&cursor=next");
});

test("a starter enters the existing draft, preview and save path with its source description", async () => {
  const starterRecipe: RecipeSet = { schema_version: 2, id: "rg_ner_opa_v1",
    based_on: { display_name: "NER & OPA", components: [{ role: "modelling",
      source: { repository: "repo", commit_sha: "a".repeat(40), path: "model.yaml", scope: "default" },
      prompt_sha256: "b".repeat(64) }] },
    stages: [{ id: "plan", parser: "plan", validator: "plan", inputs: {},
      messages: [{ role: "user", template: "Starter plan" }] },
    { id: "model", parser: "model", validator: "model", inputs: { plan: "plan" },
      messages: [{ role: "user", template: "Starter model {input.plan}" }] }] };
  const post = jest.fn().mockResolvedValue({ ...preview, prompt_set: starterRecipe });
  const put = jest.fn().mockResolvedValue({ source: { commit_sha: "c".repeat(40) }, blob_sha: "d".repeat(40) });
  const { onChoiceChange } = setup({ get: jest.fn().mockResolvedValue(document), post, put } as unknown as ApiClient,
    [{ id: "rg_ner_opa_v1", display_name: "NER & OPA", description: "Reviewed annotation and model proposal.",
      last_changed_at: "2025-01-02T00:00:00Z", modified_status: "verified", components: [], prompt_set: starterRecipe }]);
  expand();
  fireEvent.change(await screen.findByLabelText("threads.recipeStarterBrowse"), { target: { value: "rg_ner_opa_v1" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeUseStarter" }));
  expect((screen.getByLabelText("threads.recipeId") as HTMLInputElement).value).toBe("rg_ner_opa_v1_custom");
  fireEvent.click(screen.getByRole("button", { name: "model" }));
  expect((screen.getByLabelText("threads.recipePromptSection") as HTMLTextAreaElement).value)
    .toBe("Starter model {input.plan}");
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeValidate" }));
  await screen.findByText("threads.recipeValid");
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeSave" }));
  await waitFor(() => expect(put).toHaveBeenCalledTimes(1));
  expect(post.mock.calls[0][1].content).toContain("Starter model {input.plan}");
  expect(put.mock.calls[0][1].content).toContain("display_name: NER & OPA");
  expect(onChoiceChange).toHaveBeenLastCalledWith({ owner_id: "owner", set_id: "rg_ner_opa_v1_custom",
    commit_sha: "c".repeat(40) });
});

test("catalogued model stages can grow beyond the former fixed cap", async () => {
  setup({ get: jest.fn().mockResolvedValue(document), post: jest.fn(), put: jest.fn() } as unknown as ApiClient);
  expand();
  await screen.findByLabelText("threads.recipeStageId");
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeCustomize" }));
  for (let index = 0; index < 3; index += 1) {
    fireEvent.change(screen.getByLabelText("threads.recipeAddPalette"), { target: { value: "stage:model" } });
    fireEvent.click(screen.getByRole("button", { name: "threads.recipeAdd" }));
    await screen.findByRole("button", { name: `model_${index + 2}` });
  }
  expect(screen.getByRole("button", { name: "model_4" })).toBeTruthy();
});

test("CQ palette creates a source-grounded step and binds its output through preview and save", async () => {
  const post = jest.fn().mockResolvedValue(preview);
  const put = jest.fn().mockResolvedValue({ source: { commit_sha: "c".repeat(40) }, blob_sha: "d".repeat(40) });
  const { onChoiceChange } = setup({ get: jest.fn().mockResolvedValue(document), post, put } as unknown as ApiClient);
  expand();
  await screen.findByLabelText("threads.recipeStageId");
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeCustomize" }));
  fireEvent.change(screen.getByLabelText("threads.recipeAddPalette"), { target: { value: "stage:cq" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeAdd" }));
  await screen.findByRole("button", { name: "cq_2" });
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeValidate" }));
  await screen.findByText("threads.recipeValid");
  const content = post.mock.calls[0][1].content as string;
  expect(content).toContain("parser: cq");
  expect(content).toContain("{input.cqs}");
  expect(content).toContain("Propose source questions");
  expect(content).toContain("{proposal_schema}");
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeSave" }));
  await waitFor(() => expect(put).toHaveBeenCalledTimes(1));
  expect(put.mock.calls[0][1].content).toBe(content);
  expect(onChoiceChange).toHaveBeenLastCalledWith({ owner_id: "owner", set_id: "model_default_custom",
    commit_sha: "c".repeat(40) });
});

test("composition fetches the installed annotation template, validates and saves one pinned modelling recipe", async () => {
  const get = jest.fn((path: string) => Promise.resolve(path.includes("task=annotation") ? annotationDocument : document));
  const post = jest.fn().mockResolvedValue(preview);
  const put = jest.fn().mockResolvedValue({ source: { commit_sha: "c".repeat(40) }, blob_sha: "d".repeat(40) });
  const { onChoiceChange } = setup({ get, post, put } as unknown as ApiClient);
  expand();
  await screen.findByLabelText("threads.recipeStageId");
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeCustomize" }));
  fireEvent.change(screen.getByLabelText("threads.recipeAddPalette"), { target: { value: "stage:annotation" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeAdd" }));
  await screen.findByRole("button", { name: "annotation_2" });
  expect(get).toHaveBeenCalledWith("/api/prompt-sets/default?task=annotation");
  fireEvent.change(screen.getAllByLabelText("threads.recipeInput")[0], { target: { value: "annotation_2" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeValidate" }));
  await screen.findByText("threads.recipeValid");
  expect(post.mock.calls[0][0]).toBe("/api/prompt-sets/preview");
  expect(post.mock.calls[0][1].content).toContain("schema_version: 2");
  expect(post.mock.calls[0][1].content).toContain("'{input.annotations}'");
  expect(post.mock.calls[0][1].content).toContain("inputs:");
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeSave" }));
  await waitFor(() => expect(put).toHaveBeenCalledTimes(1));
  expect(put.mock.calls[0][1].content).toContain("{input.annotations}");
  expect(onChoiceChange).toHaveBeenLastCalledWith({ owner_id: "owner", set_id: "model_default_custom",
    commit_sha: "c".repeat(40) });
});

test("a failed default read is attempted once and retry is explicit", async () => {
  const get = jest.fn().mockRejectedValue(new Error("unconfigured"));
  setup({ get, post: jest.fn(), put: jest.fn() });
  expand();
  expect((await screen.findByRole("alert")).textContent).toContain("unconfigured");
  expect(get).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeRetryLoad" }));
  await waitFor(() => expect(get).toHaveBeenCalledTimes(2));
});

test("edits invalidate a late preview and a new validated copy saves an exact pinned choice", async () => {
  const first = deferred<RecipePreview>();
  const post = jest.fn().mockReturnValueOnce(first.promise).mockResolvedValue(preview);
  const put = jest.fn().mockResolvedValue({ source: { commit_sha: "c".repeat(40) }, blob_sha: "d".repeat(40) });
  const { onChoiceChange, onPendingChange } = setup({ get: jest.fn().mockResolvedValue(document), post, put });
  expand();
  await screen.findByLabelText("threads.recipeStageId");
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeCustomize" }));
  expect(onPendingChange).toHaveBeenLastCalledWith(true);
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeValidate" }));
  await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
  // Editing while validation is pending makes its late response stale.
  fireEvent.change(screen.getByLabelText("threads.recipeId"), { target: { value: "altered_copy" } });
  await act(async () => first.resolve(preview));
  expect(screen.queryByText("threads.recipeValid")).toBeNull();
  expect((screen.getByRole("button", { name: "threads.recipeSave" }) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeInstalled" }));
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeCustomize" }));
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeValidate" }));
  await screen.findByText(/threads.recipeValid/);
  const id = screen.getByLabelText("threads.recipeId");
  fireEvent.change(id, { target: { value: "my_research" } });
  expect((screen.getByRole("button", { name: "threads.recipeSave" }) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeValidate" }));
  await waitFor(() => expect(post).toHaveBeenCalledTimes(3));
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeSave" }));
  await waitFor(() => expect(put).toHaveBeenCalledTimes(1));
  expect(put.mock.calls[0][0]).toBe("/api/prompt-sets/personal/my_research?task=datamodel");
  expect(put.mock.calls[0][1].content).toContain("id: my_research");
  expect(put.mock.calls[0][1].expected_blob_sha).toBeNull();
  await waitFor(() => expect(onChoiceChange).toHaveBeenLastCalledWith({
    owner_id: "owner", set_id: "my_research", commit_sha: "c".repeat(40),
  }));
  expect(onPendingChange).toHaveBeenLastCalledWith(false);
});

test("loading a saved recipe blocks generation and late load cannot override installed choice", async () => {
  const pending = deferred<RecipeDocument>();
  const get = jest.fn((path: string) => path.includes("/personal/") ? pending.promise : Promise.resolve(document));
  const { onChoiceChange, onPendingChange } = setup({ get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient);
  expand();
  await screen.findByLabelText("threads.recipeStageId");
  fireEvent.change(screen.getByLabelText("threads.recipeSavedId"), { target: { value: "my_research" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeLoad" }));
  expect(onPendingChange).toHaveBeenLastCalledWith(true);
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeInstalled" }));
  await act(async () => pending.resolve({ ...document, source: { scope: "personal", commit_sha: "c".repeat(40) },
    prompt_set: { ...recipe, id: "my_research" }, blob_sha: "d".repeat(40) }));
  expect(onChoiceChange).toHaveBeenLastCalledWith(null);
  expect(onPendingChange).toHaveBeenLastCalledWith(false);
  expect(screen.queryByText(/threads.recipeSelected/)).toBeNull();
});

test("a save response from the previous task cannot select a recipe in the next task", async () => {
  const pending = deferred<{ source: { commit_sha: string }; blob_sha: string }>();
  const api = { get: jest.fn((path: string) => Promise.resolve(path.includes("/stage-types") ? stageTypes :
    path.includes("/starters") ? { items: [] } : document)),
    post: jest.fn().mockResolvedValue(preview),
    put: jest.fn().mockReturnValue(pending.promise) } as unknown as ApiClient;
  const onChoiceChange = jest.fn();
  const onPendingChange = jest.fn();
  const view = render(<RecipeControl api={api} task="datamodel" ownerId="owner" busy={false}
    onChoiceChange={onChoiceChange} onPendingChange={onPendingChange} />);
  expand();
  await screen.findByLabelText("threads.recipeStageId");
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeCustomize" }));
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeValidate" }));
  await screen.findByText(/threads.recipeValid/);
  await waitFor(() => expect((screen.getByRole("button", { name: "threads.recipeSave" }) as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeSave" }));
  expect(api.put).toHaveBeenCalledTimes(1);
  expect((screen.getByRole("button", { name: "threads.recipeInstalled" }) as HTMLButtonElement).disabled).toBe(true);
  view.rerender(<RecipeControl api={api} task="annotation" ownerId="owner" busy={false}
    onChoiceChange={onChoiceChange} onPendingChange={onPendingChange} />);
  await act(async () => pending.resolve({ source: { commit_sha: "c".repeat(40) }, blob_sha: "d".repeat(40) }));
  expect(onChoiceChange).toHaveBeenLastCalledWith(null);
  expect(onPendingChange).toHaveBeenLastCalledWith(false);
});


test("collapsed recipe control exposes exact restored saved input aliases after reload", async () => {
  const scope = { ownerId: "owner", projectId: "project-one", branch: "main", threadId: "thread-one", task: "datamodel" as const };
  setThreadRecipeSelection(scope, { task: "datamodel", owner_id: "owner", set_id: "my_research",
    repository: "team/prompts", branch: "main", commit_sha: "c".repeat(40), path: personalSource.path });
  const pinned: RecipeSet = { schema_version: 2, id: "my_research", external_inputs: { earlier: "plan" },
    stages: [{ id: "model", parser: "model", validator: "model", inputs: { plan: "external.earlier" },
      messages: [{ role: "user", template: "{input.plan}" }] }] };
  const get = jest.fn((path: string) => Promise.resolve(path.includes("/personal/") ?
    { ...personalDocument, prompt_set: pinned } : document));
  const onActiveRecipeChange = jest.fn();
  const props = { ...threadScope, api: { get } as unknown as ApiClient, task: "datamodel" as const, ownerId: "owner",
    busy: false, onChoiceChange: jest.fn(), onPendingChange: jest.fn(), onActiveRecipeChange };
  const view = render(<RecipeControl {...props} />);
  await waitFor(() => expect(onActiveRecipeChange).toHaveBeenLastCalledWith(pinned));
  expect(get).toHaveBeenCalledWith("/api/prompt-sets/personal/owner/my_research?task=datamodel&commit_sha=" + "c".repeat(40));
  view.unmount();
  render(<RecipeControl {...props} />);
  await waitFor(() => expect(onActiveRecipeChange).toHaveBeenLastCalledWith(pinned));
  expect(props.onChoiceChange).toHaveBeenLastCalledWith({ owner_id: "owner", set_id: "my_research", commit_sha: "c".repeat(40) });
});


test("thread disclosure still defers all recipe discovery until it opens", async () => {
  const get = jest.fn().mockResolvedValue(document);
  setup({ get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient);
  expect(get).not.toHaveBeenCalled();
  expand();
  await screen.findByLabelText("threads.recipeStageId");
  expect(get).toHaveBeenCalledWith("/api/prompt-sets/default?task=datamodel");
});

test("a collapsed generation control still reports its installed recipe without opening discovery", async () => {
  const get = jest.fn().mockResolvedValue(document);
  const onActiveRecipeChange = jest.fn();
  render(<RecipeControl api={{ get } as unknown as ApiClient} task="datamodel" ownerId="owner" busy={false}
    onChoiceChange={jest.fn()} onPendingChange={jest.fn()} onActiveRecipeChange={onActiveRecipeChange} />);
  await waitFor(() => expect(onActiveRecipeChange).toHaveBeenLastCalledWith(recipe));
  expect(get.mock.calls.map(([path]) => path)).toEqual(["/api/prompt-sets/default?task=datamodel"]);
  expect(screen.queryByLabelText("threads.recipeStageId")).toBeNull();
});
