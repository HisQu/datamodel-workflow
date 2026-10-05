import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import ProjectBranchPicker from "./ProjectBranchPicker";
import type { ProjectBranch } from "./useProjectBranches";
import type { components } from "../api/schema.generated";

vi.hoisted(() => vi.stubEnv("VITE_API_BASE", "http://localhost"));
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

const head = "a".repeat(40);
const nextHead = "b".repeat(40);
const main: ProjectBranch = { branch_id: "main", name: "Main", status: "active", head_sha: head, registered_head_sha: head, latest_release: null };
const branchPath = "/api/projects/project/branches";

function mount(selectedBranch: string | null = null, onSelect = vi.fn()) {
  const cache = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const view = render(<QueryClientProvider client={cache}><ProjectBranchPicker projectId="project" accountId="owner" selectedBranch={selectedBranch} onSelect={onSelect} /></QueryClientProvider>);
  return { ...view, onSelect };
}
function mockHttp(handler: (request: Request) => Response | Promise<Response>, grants: components["schemas"]["Permission"][] = ["ontology.publish"]) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const request = new Request(input, init);
    if (new URL(request.url).pathname === "/api/projects/project/permissions") return Response.json({ permissions: ["corpus.read", "ontology.publish"], roles: [], granted_permissions: grants });
    return handler(request);
  });
}
async function openForm(mode: "create" | "import") {
  await screen.findByRole("option", { name: "Main · main" });
  fireEvent.click(screen.getByText("Manage branches"));
  fireEvent.click(await screen.findByRole("button", { name: mode === "create" ? "Create branch" : "Register existing Git branch" }));
  fireEvent.change(screen.getByLabelText("Branch ID"), { target: { value: "research" } });
  fireEvent.change(screen.getByLabelText("Display name"), { target: { value: "Research" } });
}
function registration(body: components["schemas"]["CreateProjectBranch"] | components["schemas"]["ImportProjectBranch"]): components["schemas"]["BranchRegistration"] {
  return { project_id: "project", repository: "HisQu/fictional-demo", branch_id: body.branch_id, name: body.name,
    registered_head_sha: "expected_base_head_sha" in body ? body.expected_base_head_sha : body.expected_head_sha,
    operation_id: body.operation_id, actor_id: "owner", action: "expected_base_head_sha" in body ? "create" : "import", created_at: "2026-10-03T00:00:00Z" };
}

describe("controlled project branch selection and exact-head registration", () => {
  it('labels a branch tag as its latest publication', async () => {
    mockHttp(() => Response.json([{ ...main, latest_release: { version: '1.2.3', tag: 'v1.2.3', commit_sha: head } }]));
    mount('main');
    await screen.findByRole('option', { name: 'Main · main' });
    fireEvent.click(screen.getByText('Manage branches'));
    expect(screen.getByText('Latest publication')).toBeVisible();
    expect(screen.queryByText('Latest release')).not.toBeInTheDocument();
  });
  it("requires explicit selection and keeps an unloaded selection without substituting main", async () => {
    mockHttp(() => Response.json([main]), ["corpus.read"]);
    const view = mount("unloaded");
    await screen.findByRole("option", { name: "Main · main" });
    expect(screen.getByText("Manage branches").parentElement).not.toHaveAttribute("open");
    expect(screen.getByRole("button", { name: "Refresh branches" })).not.toBeVisible();
    expect(screen.getByRole("combobox", { name: "Publication branch" })).toHaveValue("unloaded");
    expect(view.onSelect).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText("Manage branches"));
    expect(screen.queryByRole("button", { name: "Create branch" })).not.toBeInTheDocument();
    fireEvent.change(screen.getByRole("combobox", { name: "Publication branch" }), { target: { value: "main" } });
    expect(view.onSelect).toHaveBeenCalledExactlyOnceWith("main");
    expect(screen.getByRole("combobox", { name: "Publication branch" })).toHaveValue("unloaded");
  });

  it("creates only from an explicitly chosen base and selects the new branch only on request", async () => {
    const commands: components["schemas"]["CreateProjectBranch"][] = [];
    mockHttp(async request => {
      expect(new URL(request.url).pathname).toBe(branchPath);
      if (request.method === "GET") return Response.json([main]);
      const body = await request.json() as components["schemas"]["CreateProjectBranch"];
      commands.push(body);
      return Response.json(registration(body));
    });
    const view = mount("main");
    await openForm("create");
    expect(screen.getByLabelText("Base branch")).toHaveValue("");
    expect(screen.getByRole("button", { name: "Create and register" })).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Base branch"), { target: { value: "main" } });
    expect(screen.getByLabelText("Expected base head")).toHaveValue(head);
    fireEvent.click(screen.getByRole("button", { name: "Create and register" }));
    await screen.findByRole("button", { name: "Select registered branch" });
    expect(commands).toHaveLength(1);
    expect(commands[0]).toEqual({ branch_id: "research", name: "Research", base_branch: "main", expected_base_head_sha: head, operation_id: expect.any(String) });
    expect(view.onSelect).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Select registered branch" }));
    expect(view.onSelect).toHaveBeenCalledExactlyOnceWith("research");
    expect(screen.getByRole("combobox", { name: "Publication branch" })).toHaveValue("main");
  });

  it("registers an existing Git branch without a create command or copied results", async () => {
    const commands: unknown[] = [];
    mockHttp(async request => {
      if (request.method === "GET") return Response.json([main]);
      expect(new URL(request.url).pathname).toBe(`${branchPath}/import`);
      const body = await request.json() as components["schemas"]["ImportProjectBranch"];
      commands.push(body);
      return Response.json(registration(body));
    });
    mount();
    await openForm("import");
    expect(screen.queryByLabelText("Base branch")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Register branch" })).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Expected Git head"), { target: { value: nextHead } });
    fireEvent.click(screen.getByRole("button", { name: "Register branch" }));
    await screen.findByRole("button", { name: "Select registered branch" });
    expect(commands).toEqual([{ branch_id: "research", name: "Research", expected_head_sha: nextHead, operation_id: expect.any(String) }]);
  });

  it("shows conflicts, retains the captured head on refresh, and changes it only explicitly", async () => {
    let current = head;
    const commands: components["schemas"]["CreateProjectBranch"][] = [];
    mockHttp(async request => {
      if (request.method === "GET") return Response.json([{ ...main, head_sha: current }]);
      commands.push(await request.json() as components["schemas"]["CreateProjectBranch"]);
      return Response.json({ detail: { message: "The base head changed", code: "project.branch.head_conflict" } }, { status: 409 });
    });
    const view = mount("main");
    await openForm("create");
    fireEvent.change(screen.getByLabelText("Base branch"), { target: { value: "main" } });
    fireEvent.click(screen.getByRole("button", { name: "Create and register" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("The base head changed (project.branch.head_conflict)");
    fireEvent.click(screen.getByRole("button", { name: "Create and register" }));
    await waitFor(() => expect(commands).toHaveLength(2));
    expect(commands[1].operation_id).toBe(commands[0].operation_id);
    current = nextHead;
    fireEvent.click(screen.getByRole("button", { name: "Refresh branches" }));
    await screen.findByText(nextHead);
    expect(screen.getByLabelText("Expected base head")).toHaveValue(head);
    fireEvent.click(screen.getByRole("button", { name: "Use refreshed base head" }));
    expect(screen.getByLabelText("Expected base head")).toHaveValue(nextHead);
    await waitFor(() => expect(screen.getByRole("button", { name: "Create and register" })).toBeEnabled());
    fireEvent.click(screen.getByRole("button", { name: "Create and register" }));
    await waitFor(() => expect(commands).toHaveLength(3));
    expect(commands[2].expected_base_head_sha).toBe(nextHead);
    expect(commands[2].operation_id).not.toBe(commands[0].operation_id);
    expect(view.onSelect).not.toHaveBeenCalled();
  });

  it("renders server permission denial without retrying or changing selection", async () => {
    mockHttp(request => request.method === "GET" ? Response.json([main]) : Response.json({ detail: "Ontology publication permission is required" }, { status: 403 }));
    const view = mount("main");
    await openForm("import");
    fireEvent.change(screen.getByLabelText("Expected Git head"), { target: { value: head } });
    fireEvent.click(screen.getByRole("button", { name: "Register branch" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Ontology publication permission is required");
    expect(view.onSelect).not.toHaveBeenCalled();
  });

  it("loads catalogue pages by the last literal branch ID without selecting one", async () => {
    const firstPage = Array.from({ length: 100 }, (_, index) => ({ ...main, branch_id: `branch-${String(index).padStart(3, "0")}`, name: `Branch ${index}` }));
    const cursors: string[] = [];
    mockHttp(request => {
      const url = new URL(request.url);
      expect(url.searchParams.get("limit")).toBe("100");
      const after = url.searchParams.get("after") ?? "";
      cursors.push(after);
      return Response.json(after ? [main] : firstPage);
    }, ["corpus.read"]);
    const view = mount();
    fireEvent.click(screen.getByText("Manage branches"));
    fireEvent.click(await screen.findByRole("button", { name: "Load more branches" }));
    await screen.findByRole("option", { name: "Main · main" });
    expect(cursors).toEqual(["", "branch-099"]);
    expect(screen.queryByRole("button", { name: "Load more branches" })).not.toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Publication branch" })).toHaveValue("");
    expect(view.onSelect).not.toHaveBeenCalled();
  });
});
