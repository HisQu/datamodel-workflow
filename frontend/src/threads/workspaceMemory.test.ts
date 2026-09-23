import { clearThreadWorkspaceMemory, getThreadWorkspace, setThreadWorkspaceOwner, updateThreadWorkspace } from "./workspaceMemory";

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
