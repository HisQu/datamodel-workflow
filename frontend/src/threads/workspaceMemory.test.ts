import { clearThreadWorkspaceMemory, getThreadRecipeSelection, getThreadWorkspace, setThreadRecipeSelection,
  setThreadWorkspaceOwner, ThreadRecipeScope, updateThreadWorkspace } from "./workspaceMemory";

beforeEach(clearThreadWorkspaceMemory);

test("unsent text remains separate by owner, branch and thread and clears on account change", () => {
  setThreadWorkspaceOwner("person-a");
  updateThreadWorkspace("person-a", "main", "thread-a", { draft: "Question about source A" });
  expect(getThreadWorkspace("person-a", "main", "thread-a").draft).toBe("Question about source A");
  expect(getThreadWorkspace("person-a", "main", "thread-b").draft).toBe("");
  expect(getThreadWorkspace("person-a", "review", "thread-a").draft).toBe("");
  expect(getThreadWorkspace("person-b", "main", "thread-a").draft).toBe("");
  setThreadWorkspaceOwner("person-b");
  expect(getThreadWorkspace("person-a", "main", "thread-a").draft).toBe("");
});

test("exact recipe choice survives page state loss only in its owner, project, branch, thread and task", () => {
  const scope: ThreadRecipeScope = { ownerId: "person-a", projectId: "project-1", branch: "main",
    threadId: "thread-a", task: "datamodel" };
  const selection = { task: "datamodel" as const, owner_id: "person-a", set_id: "research",
    repository: "team/prompts", branch: "main", commit_sha: "a".repeat(40),
    path: "prompts/personal/person-a/research.yaml" };
  setThreadWorkspaceOwner("person-a");
  setThreadRecipeSelection(scope, selection);
  setThreadWorkspaceOwner(null);
  expect(getThreadRecipeSelection(scope)).toBeNull();
  setThreadRecipeSelection(scope, selection);
  setThreadWorkspaceOwner(null); // Initial account load has not identified an owner yet.
  expect(getThreadRecipeSelection(scope)).toEqual(selection);
  setThreadWorkspaceOwner("person-a");
  expect(getThreadRecipeSelection(scope)).toEqual(selection);
  expect(getThreadRecipeSelection({ ...scope, projectId: "project-2" })).toBeNull();
  expect(getThreadRecipeSelection({ ...scope, branch: "review" })).toBeNull();
  expect(getThreadRecipeSelection({ ...scope, threadId: "thread-b" })).toBeNull();
  expect(getThreadRecipeSelection({ ...scope, task: "annotation" })).toBeNull();
  expect(getThreadRecipeSelection({ ...scope, ownerId: "person-b" })).toBeNull();
  setThreadWorkspaceOwner("person-b");
  expect(getThreadRecipeSelection(scope)).toBeNull();
});

test("logout clears persisted recipe choice", () => {
  const scope: ThreadRecipeScope = { ownerId: "person-a", projectId: "project-1", branch: "main",
    threadId: "thread-a", task: "datamodel" };
  setThreadRecipeSelection(scope, { task: "datamodel", owner_id: "person-a", set_id: "research",
    repository: "team/prompts", branch: "main", commit_sha: "a".repeat(40),
    path: "prompts/personal/person-a/research.yaml" });
  clearThreadWorkspaceMemory();
  expect(getThreadRecipeSelection(scope)).toBeNull();
});
