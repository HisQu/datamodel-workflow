import React from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ApiClient } from "../../api/client";
import { RecipeDocument, RecipePreview, RecipeSet } from "../../threads/recipes";
import RecipeControl from "./RecipeControl";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const recipe: RecipeSet = { schema_version: 1, id: "model_default", stages: [
  { id: "plan", parser: "plan", validator: "plan", messages: [{ role: "user", template: "Plan {intent}" }] },
  { id: "model", parser: "model", validator: "model", depends_on: ["plan"],
    messages: [{ role: "user", template: "Model {stage.plan.output}" }] },
] };
const document: RecipeDocument = { source: { scope: "default", commit_sha: "a".repeat(40) },
  content: "unused", prompt_set: recipe, can_write: true };
const preview: RecipePreview = { task: "datamodel", prompt_sha256: "b".repeat(64), prompt_set: recipe };
const annotationDocument: RecipeDocument = { ...document, prompt_set: { schema_version: 1, id: "annotation_default", stages: [
  { id: "annotate", parser: "annotation", validator: "annotation", messages: [
    { role: "user", template: "Use {intent} {allowed_labels} {guidelines} {document.header} {document.subentries}" },
  ] },
] } };
const deferred = <T,>() => {
  let resolve!: (value: T) => void;
  let reject!: (reason: Error) => void;
  const promise = new Promise<T>((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
};
const setup = (api: ApiClient) => {
  const onChoiceChange = jest.fn();
  const onPendingChange = jest.fn();
  const view = render(<RecipeControl api={api} task="datamodel" ownerId="owner" busy={false}
    onChoiceChange={onChoiceChange} onPendingChange={onPendingChange} />);
  return { ...view, onChoiceChange, onPendingChange };
};
const expand = () => fireEvent.click(screen.getByRole("button", { name: "threads.recipeTitle" }));

test("composition fetches the installed annotation template, validates and saves one pinned modelling recipe", async () => {
  const get = jest.fn((path: string) => Promise.resolve(path.includes("task=annotation") ? annotationDocument : document));
  const post = jest.fn().mockResolvedValue(preview);
  const put = jest.fn().mockResolvedValue({ source: { commit_sha: "c".repeat(40) }, blob_sha: "d".repeat(40) });
  const { onChoiceChange } = setup({ get, post, put } as unknown as ApiClient);
  expand();
  await screen.findByText("1. plan");
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeCustomize" }));
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeAddAnnotationStage" }));
  await screen.findByText((_, element) => element?.tagName === "SUMMARY" &&
    Boolean(element.textContent?.startsWith("1. annotate")));
  expect(get).toHaveBeenCalledWith("/api/prompt-sets/default?task=annotation");
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeValidate" }));
  await screen.findByText("threads.recipeValid");
  expect(post.mock.calls[0][0]).toBe("/api/prompt-sets/preview");
  expect(post.mock.calls[0][1].content).toContain("stage.annotate.output");
  expect(post.mock.calls[0][1].content).toContain("depends_on:");
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeSave" }));
  await waitFor(() => expect(put).toHaveBeenCalledTimes(1));
  expect(put.mock.calls[0][1].content).toContain("stage.annotate.output");
  expect(onChoiceChange).toHaveBeenLastCalledWith({ owner_id: "owner", set_id: "model_default_custom",
    commit_sha: "c".repeat(40) });
});

test("a failed default read is attempted once and retry is explicit", async () => {
  const get = jest.fn().mockRejectedValue(new Error("unconfigured"));
  setup({ get, post: jest.fn(), put: jest.fn() });
  expand();
  expect((await screen.findByRole("alert")).textContent).toContain("unconfigured");
  await act(async () => {});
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
  await screen.findByText("1. plan");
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
  await screen.findByText("1. plan");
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
  const api = { get: jest.fn().mockResolvedValue(document), post: jest.fn().mockResolvedValue(preview),
    put: jest.fn().mockReturnValue(pending.promise) } as unknown as ApiClient;
  const onChoiceChange = jest.fn();
  const onPendingChange = jest.fn();
  const view = render(<RecipeControl api={api} task="datamodel" ownerId="owner" busy={false}
    onChoiceChange={onChoiceChange} onPendingChange={onPendingChange} />);
  expand();
  await screen.findByText("1. plan");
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
