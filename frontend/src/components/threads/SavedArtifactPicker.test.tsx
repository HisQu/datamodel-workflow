import { threadFixture } from "../../threads/testFixtures";
import React from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import SavedArtifactPicker from "./SavedArtifactPicker";
import { ApiClient } from "../../api/client";
import { SavedArtifactCandidate } from "../../threads/types";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { language: "en" } }) }));

const thread = threadFixture({ _id: "current", task: "datamodel", branch: "main", updated_at: "2026-09-29T10:00:00Z" });
const candidate: SavedArtifactCandidate = { kind: "plan", source_type: "stage_checkpoint", summary: "Frozen plan",
  selector: { thread_id: "source", item_id: "saved", stage_id: "research-plan", sha256: "a".repeat(64) } };
function openChoices() {
  fireEvent.click(screen.getByText("threads.savedInputChoose"));
}

test("browses paginated owner threads and saved outputs, retaining the exact choice when reopened", async () => {
  const firstPage = Array.from({ length: 50 }, (_, index) => ({ ...thread, _id: `thread-${index}`, intent_preview: `Research ${index}` }));
  const get = jest.fn((path: string) => Promise.resolve(path.startsWith("/api/threads?") ?
    path.includes("after=") ? [{ ...thread, _id: "source", intent_preview: "Earlier research", documents: [{ document_id: "RG-17" }, { document_id: "RG-22" }] }] : firstPage :
    path.includes("/source/") ? path.includes("after_sequence=12") ?
      { items: [candidate], next_after_sequence: null } : { items: [], next_after_sequence: 12 } :
      { items: [], next_after_sequence: null }));
  const api = { get } as unknown as ApiClient;
  function Harness() {
    const [value, setValue] = React.useState<SavedArtifactCandidate | null>(null);
    return <SavedArtifactPicker api={api} thread={thread} alias="research" kind="plan"
      busy={false} value={value} onChange={setValue} />;
  }
  render(<Harness />);
  openChoices();
  fireEvent.click(await screen.findByRole("button", { name: "threads.loadMore" }));
  await screen.findByRole("option", { name: /Earlier research.*RG-17, RG-22/ });
  fireEvent.change(screen.getByLabelText("threads.savedInputThread"), { target: { value: "source" } });
  fireEvent.click(await screen.findByRole("button", { name: "threads.loadMore" }));
  fireEvent.click(await screen.findByRole("button", { name: /research-plan/ }));
  expect(screen.getByText(JSON.stringify(candidate.selector))).toBeTruthy();
  expect(get).toHaveBeenCalledWith("/api/threads?branch=main&task=datamodel&after=thread-49&limit=50");
  expect(get).toHaveBeenCalledWith("/api/threads/source/saved-artifacts?kind=plan&after_sequence=12&limit=50");
  await act(async () => { openChoices(); });
  await waitFor(() => expect(get.mock.calls.filter(([path]) => path.includes("/current/saved-artifacts?")).length).toBe(2));
  expect(screen.getByText(JSON.stringify(candidate.selector))).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "threads.savedInputClear" }));
  expect(screen.getByText("threads.savedInputRequired")).toBeTruthy();
});

test("switching source conversations ignores a late saved output response", async () => {
  let resolveOld!: (value: { items: SavedArtifactCandidate[]; next_after_sequence: null }) => void;
  const old = new Promise(resolve => { resolveOld = resolve; });
  const get = jest.fn((path: string) => path.startsWith("/api/threads?") ?
    Promise.resolve([{ ...thread, _id: "source", intent_preview: "Earlier research", documents: [{ document_id: "RG-17" }, { document_id: "RG-22" }] }]) :
    path.includes("/current/") ? old : Promise.resolve({ items: [candidate], next_after_sequence: null }));
  const onChange = jest.fn();
  render(<SavedArtifactPicker api={{ get } as unknown as ApiClient} thread={thread} alias="research" kind="plan"
    busy={false} value={null} onChange={onChange} />);
  openChoices();
  await screen.findByRole("option", { name: /Earlier research.*RG-17, RG-22/ });
  fireEvent.change(screen.getByLabelText("threads.savedInputThread"), { target: { value: "source" } });
  await screen.findByRole("button", { name: /research-plan/ });
  await act(async () => resolveOld({ items: [{ ...candidate, selector: { ...candidate.selector, stage_id: "stale-plan" } }], next_after_sequence: null }));
  expect(screen.queryByRole("button", { name: /stale-plan/ })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: /research-plan/ }));
  expect(onChange).toHaveBeenLastCalledWith(candidate);
});

test("candidate and selected labels show stage, source type and recorded revision/date without repeating the kind", async () => {
  const draft: SavedArtifactCandidate = { ...candidate, source_type: "draft", draft_revision: 2,
    created_at: "2026-09-29T10:00:00Z", summary: "plan: research-plan" };
  const api = { get: jest.fn((path: string) => Promise.resolve(path.startsWith("/api/threads?") ? [] :
    { items: [draft], next_after_sequence: null })) } as unknown as ApiClient;
  function Harness() {
    const [value, setValue] = React.useState<SavedArtifactCandidate | null>(null);
    return <SavedArtifactPicker api={api} thread={thread} alias="research" kind="plan" busy={false}
      value={value} onChange={setValue} />;
  }
  render(<Harness />);
  openChoices();
  const choice = await screen.findByRole("button", { name: /research-plan/ });
  const label = choice.textContent!;
  expect(label).toContain("threads.savedInputSourceType.draft");
  expect(label).toContain("threads.revision");
  expect(label).toContain(new Date(draft.created_at!).toLocaleDateString("en"));
  expect(label).not.toContain("threads.recipePort.plan");
  expect(label).not.toContain("plan:");
  fireEvent.click(choice);
  expect(screen.getByText((_, element) => element?.className === "threads-hint" &&
    element.textContent?.startsWith(label) === true)).toBeTruthy();
});

test("browses a saved annotation through the same kind-filtered picker", async () => {
  const annotation: SavedArtifactCandidate = { ...candidate, kind: "annotations", summary: "annotations: source" };
  const get = jest.fn((path: string) => Promise.resolve(path.startsWith("/api/threads?") ? [] :
    { items: [annotation], next_after_sequence: null }));
  render(<SavedArtifactPicker api={{ get } as unknown as ApiClient} thread={thread} alias="annotations"
    kind="annotations" busy={false} value={null} onChange={jest.fn()} />);
  openChoices();
  expect(await screen.findByRole("button", { name: /research-plan/ })).toBeTruthy();
  expect(get).toHaveBeenCalledWith("/api/threads/current/saved-artifacts?kind=annotations&after_sequence=0&limit=50");
});
