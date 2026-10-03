import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import ThreadIntentForm from "./ThreadIntentForm";
import { account, prepared, publicThread, starters } from "./threadFixtures.testSupport";
import type { RecipeChoice } from "./recipeChoices";

vi.hoisted(() => vi.stubEnv("VITE_API_BASE", "http://localhost"));
vi.mock("../auth", async () => { const { account } = await import("./threadFixtures.testSupport"); return { useAuth: () => ({ account }) }; });
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

function mount(recipes: RecipeChoice[], props: { corpusId?: string; vocabulary?: { document_plural: string }; documentIds?: string[] } = {}) {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const created = vi.fn();
  render(<QueryClientProvider client={queries}><ThreadIntentForm recipes={recipes} branch="main" documentIds={props.documentIds ?? []} corpusId={props.corpusId} vocabulary={props.vocabulary} onCreated={created} /></QueryClientProvider>);
  return created;
}

describe("recipe intent and scoped document selection", () => {
  it("requires an explicit primary among initial documents and freezes verified supporting references", async () => {
    let body: unknown;
    const reference = { project_id: "project", corpus_id: "corpus", document_id: "support", revision: "exact-v3", text_sha256: "a".repeat(64) };
    vi.spyOn(globalThis, "fetch").mockImplementation(async input => {
      const request = new Request(input);
      if (new URL(request.url).pathname === "/api/corpus/documents") return Response.json({ source: { revision: { document: reference } } });
      if (request.method === "GET") return Response.json([]);
      body = await request.json(); return Response.json(publicThread);
    });
    const created = mount(starters.items, { corpusId: "corpus", documentIds: ["primary", "support"] });
    fireEvent.change(screen.getByLabelText("Pipeline"), { target: { value: screen.getByRole("option", { name: starters.items[0].name }).getAttribute("value") } });
    expect(screen.getByRole("button", { name: "Create thread" })).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Primary document"), { target: { value: "primary" } });
    await waitFor(() => expect(screen.getByRole("button", { name: "Create thread" })).toBeEnabled());
    fireEvent.click(screen.getByRole("button", { name: "Create thread" }));
    await waitFor(() => expect(created).toHaveBeenCalled());
    expect(body).toMatchObject({ document_ids: ["primary"], context_choice: { materials: { supporting_1: reference } } });
  });

  it("does not create with a supporting identity that the exact reader cannot verify", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async input => {
      const request = new Request(input);
      if (new URL(request.url).pathname === "/api/corpus/documents") return Response.json({ source: { revision: { document: { corpus_id: "corpus", document_id: "another" } } } });
      return Response.json([]);
    });
    mount(starters.items, { corpusId: "corpus", documentIds: ["primary", "support"] });
    fireEvent.change(screen.getByLabelText("Pipeline"), { target: { value: screen.getByRole("option", { name: starters.items[0].name }).getAttribute("value") } });
    fireEvent.change(screen.getByLabelText("Primary document"), { target: { value: "primary" } });
    expect(await screen.findByRole("alert")).toHaveTextContent("differs from the requested source identity");
    expect(screen.getByRole("button", { name: "Create thread" })).toBeDisabled();
  });
  it("saves an empty optional request with the selected source and actual document IDs", async () => {
    let body: unknown;
    vi.spyOn(globalThis, "fetch").mockImplementation(async input => {
      const request = new Request(input);
      if (request.method === "GET") return Response.json([{ kind: "annotate", mode: "ai", needs: ["instruction"], output: "annotations", inputs: {} }]);
      body = await request.json(); return Response.json(publicThread);
    });
    const annotation = { ...starters.items[0], recipe_id: "uploaded-annotation", name: "Uploaded annotation", prompt_set: { ...prepared.recipe, steps: [{ id: "annotate", kind: "annotate" }] }, result_types: ["annotations"] };
    const created = mount([annotation], { documentIds: ["uploaded-document"] });
    fireEvent.change(screen.getByLabelText("Pipeline"), { target: { value: screen.getByRole("option", { name: "Uploaded annotation" }).getAttribute("value") } });
    expect(await screen.findByText(/Optional request\. This pipeline uses instruction context/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create thread" })).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "Create thread" }));
    await waitFor(() => expect(created).toHaveBeenCalledWith("thread"));
    expect(body).toEqual({ thread_id: expect.any(String), recipe_id: "uploaded-annotation", recipe_source: annotation.source, intent: "", branch: "main", document_ids: ["uploaded-document"] });
  });

  it("preserves an exact personal source when recipe IDs overlap", async () => {
    let body: unknown;
    vi.spyOn(globalThis, "fetch").mockImplementation(async input => { const request = new Request(input); if (request.method === "GET") return Response.json([]); body = await request.json(); return Response.json(publicThread); });
    const personal: RecipeChoice = { ...starters.items[0], name: "Personal model", source: { ...starters.items[0].source, scope: "personal", owner_id: account.id, repository: "personal-repo", path: "owners/owner/model.md", commit_sha: "exact-personal-commit" } };
    const created = mount([starters.items[0], personal]);
    fireEvent.change(screen.getByLabelText("Pipeline"), { target: { value: screen.getByRole("option", { name: "Personal model · owner" }).getAttribute("value") } });
    fireEvent.change(screen.getByLabelText("Intent"), { target: { value: "Change this model" } });
    fireEvent.click(screen.getByRole("button", { name: "Create thread" }));
    await waitFor(() => expect(created).toHaveBeenCalledWith("thread"));
    expect(body).toMatchObject({ recipe_id: personal.recipe_id, recipe_source: personal.source });
  });

  it("uses project corpus vocabulary and rejects a document from another corpus", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async input => new URL(new Request(input).url).pathname === "/api/steps" ? Response.json([]) : Response.json({ items: [], next_after: null }));
    mount(starters.items, { corpusId: "project-corpus", vocabulary: { document_plural: "Charters" } });
    fireEvent.click(screen.getByText("Choose documents"));
    expect(screen.getByLabelText("Search Charters")).toBeInTheDocument();
    expect(screen.getByLabelText("Corpus ID")).toHaveValue("project-corpus");
    fireEvent.change(screen.getByLabelText("Corpus ID"), { target: { value: "another-corpus" } });
    fireEvent.change(screen.getByLabelText("Document ID"), { target: { value: "same-name" } });
    fireEvent.click(screen.getByText("Open document"));
    expect(await screen.findByRole("alert")).toHaveTextContent("project corpus project-corpus");
    expect(screen.queryByRole("button", { name: "Remove same-name" })).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Corpus ID"), { target: { value: "project-corpus" } });
    fireEvent.click(screen.getByText("Open document"));
    expect(screen.getByRole("button", { name: "Remove same-name" })).toBeInTheDocument();
  });
});
