import { act, cleanup, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { useState } from "react";
import { usePaneViews, type PaneViewScope } from "./usePaneViews";
import type { Selection } from "./navigation";

afterEach(cleanup);
const scope: PaneViewScope = { ownerId: "owner", projectId: "fictional-demo", branch: "main" };
const historical: Selection = { view: "pipeline", pinned: true, target: { view: "pipeline", recipe_id: "pilot", thread_id: "journal", run_id: "historic-run" } };
const exactArtifact: Selection = { view: "thread", artifact: { kind: "model", producer_id: "turtle", sha256: "a".repeat(64), origin: {
  thread_id: "journal", attempt_id: "historic-run", item_id: "exact-item", stage_id: "turtle", draft_revision: 2, sha256: "a".repeat(64),
} }, target: { view: "thread", thread_id: "journal" } };
const ontology: Selection = { view: "ontology", target: { view: "ontology", release_sha256: "b".repeat(64), term_iri: "https://example.test/Person", branch: "main" } };

test("each side restores its own historical run, exact artifact and ontology closure", () => {
  const { result } = renderHook(() => usePaneViews(scope));
  act(() => { result.current.remember("left", historical); result.current.remember("right", exactArtifact); });
  let right!: Selection | undefined;
  act(() => { right = result.current.switchView("right", "ontology", exactArtifact); });
  expect(right).toEqual({ view: "ontology" });
  act(() => result.current.remember("right", ontology));
  let restored!: Selection | undefined;
  act(() => { restored = result.current.switchView("right", "thread", ontology); });
  expect(restored).toEqual(exactArtifact);
  expect(restored?.artifact?.origin).toEqual(exactArtifact.artifact?.origin);
  expect(result.current.visited.left.pipeline).toEqual(historical);
  act(() => { restored = result.current.switchView("right", "ontology", exactArtifact); });
  expect(restored).toEqual(ontology);
  expect(result.current.visited.left.ontology).toBeUndefined();
});

test("captures a following view's resolved revision without inventing a pin or consulting latest context", () => {
  const selected: Selection = { view: "document", pinned: false, document: { corpus_id: "letters", document_id: "letter-7", revision: "exact-old-revision" },
    target: { view: "document", corpus_id: "letters", document_id: "letter-7", source_revision: "exact-old-revision" } };
  const { result } = renderHook(() => usePaneViews(scope));
  act(() => { result.current.switchView("left", "ontology", selected); });
  let restored!: Selection | undefined;
  act(() => { restored = result.current.switchView("left", "document", ontology); });
  expect(restored).toEqual(selected);
  expect(restored?.pinned).toBe(false);
  expect(result.current.visited.left.document?.document?.revision).toBe("exact-old-revision");
});

test.each(["ownerId", "projectId", "branch"] as const)("%s changes discard visited state and reject prior-scope callbacks", field => {
  const { result, rerender } = renderHook((props: PaneViewScope) => usePaneViews(props), { initialProps: scope });
  act(() => result.current.remember("left", exactArtifact));
  const oldRemember = result.current.remember;
  const oldSwitch = result.current.switchView;
  const previousKey = result.current.scopeKey;
  rerender({ ...scope, [field]: "different-scope" });
  expect(result.current.scopeKey).not.toBe(previousKey);
  expect(result.current.visited).toEqual({ left: {}, right: {} });
  act(() => { oldRemember("left", exactArtifact); expect(oldSwitch("left", "thread", exactArtifact)).toBeUndefined(); });
  expect(result.current.visited).toEqual({ left: {}, right: {} });
  rerender(scope);
  act(() => oldRemember("left", exactArtifact));
  expect(result.current.visited).toEqual({ left: {}, right: {} });
});

test("thread changes clear followed targets, retain pinned exact views, and reject stale followed callbacks even after returning", () => {
  const initial = { ...scope, contextId: "first-thread" };
  const { result, rerender } = renderHook((props: PaneViewScope) => usePaneViews(props), { initialProps: initial });
  act(() => { result.current.remember("left", historical); result.current.remember("right", exactArtifact); });
  const oldRemember = result.current.remember;
  rerender({ ...initial, contextId: "second-thread" });
  expect(result.current.visited.left.pipeline).toEqual(historical);
  expect(result.current.visited.right.thread).toBeUndefined();
  act(() => { oldRemember("right", exactArtifact); oldRemember("left", { ...historical, target: { ...historical.target!, view: "pipeline", recipe_id: "pilot", run_id: "still-pinned" } }); });
  expect(result.current.visited.right.thread).toBeUndefined();
  expect(result.current.visited.left.pipeline?.target).toMatchObject({ run_id: "still-pinned" });
  rerender(initial);
  act(() => oldRemember("right", exactArtifact));
  expect(result.current.visited.right.thread).toBeUndefined();
});

test("logout clears both sides and cannot retain anonymous private selections", () => {
  const { result, rerender } = renderHook((props: PaneViewScope) => usePaneViews(props), { initialProps: scope });
  act(() => { result.current.remember("left", historical); result.current.remember("right", exactArtifact); });
  rerender({ ...scope, ownerId: undefined });
  act(() => result.current.remember("right", exactArtifact));
  expect(result.current.visited).toEqual({ left: {}, right: {} });
});

test("remembered selection is a captured value and later caller mutation cannot change its origin", () => {
  const selection = structuredClone(exactArtifact);
  const { result } = renderHook(() => usePaneViews(scope));
  act(() => result.current.remember("right", selection));
  selection.artifact!.origin!.item_id = "later-item";
  expect(result.current.visited.right.thread?.artifact?.origin?.item_id).toBe("exact-item");
});

test("callbacks from an unmounted workspace cannot restore private selections", () => {
  const { result, unmount } = renderHook(() => usePaneViews(scope));
  act(() => result.current.remember("left", exactArtifact));
  const restore = result.current.switchView;
  unmount();
  expect(restore("left", "thread")).toBeUndefined();
});

test("mount keys survive pin toggles but follow the real thread and scope lifetime", () => {
  const initial = { ...scope, contextId: "first-thread" };
  const { result, rerender } = renderHook((props: PaneViewScope) => usePaneViews(props), { initialProps: initial });
  const firstKey = result.current.mountKey("left", "thread");
  act(() => result.current.remember("left", exactArtifact));
  expect(result.current.mountKey("left", "thread")).toBe(firstKey);
  act(() => result.current.remember("left", { ...exactArtifact, pinned: true }));
  expect(result.current.mountKey("left", "thread")).toBe(firstKey);
  act(() => result.current.remember("left", { ...exactArtifact, pinned: false }));
  expect(result.current.mountKey("left", "thread")).toBe(firstKey);
  act(() => { result.current.remember("left", { ...exactArtifact, pinned: true }); result.current.remember("right", exactArtifact); });
  const followedKey = result.current.mountKey("right", "thread");
  rerender({ ...initial, contextId: "second-thread" });
  expect(result.current.mountKey("left", "thread")).toBe(firstKey);
  expect(result.current.mountKey("right", "thread")).not.toBe(followedKey);
  act(() => result.current.remember("left", { ...exactArtifact, pinned: false }));
  expect(result.current.mountKey("left", "thread")).not.toBe(firstKey);
  const secondKey = result.current.mountKey("left", "thread");
  rerender({ ...initial, ownerId: "other-owner" });
  expect(result.current.mountKey("left", "thread")).not.toBe(secondKey);
});

test("the integration contract retains local form state in a hidden visited view and remounts it for another scope", () => {
  function Draft() {
    const [value, setValue] = useState("");
    return <label>Review draft<input value={value} onChange={event => setValue(event.target.value)} /></label>;
  }
  function Harness({ identity }: { identity: PaneViewScope }) {
    const memory = usePaneViews(identity);
    const [active, setActive] = useState<Selection>({ ...exactArtifact, pinned: false });
    return <>
      <button onClick={() => { const next = { ...active, pinned: !active.pinned }; memory.remember("left", next); setActive(next); }}>Toggle pin</button>
      <button onClick={() => { const next = memory.switchView("left", "ontology", active); if (next) setActive(next); }}>Ontology</button>
      <button onClick={() => { const next = memory.switchView("left", "thread", active); if (next) setActive(next); }}>Thread</button>
      <div key={memory.scopeKey}>
        {Object.values({ ...memory.visited.left, [active.view]: active }).map(selection => <div key={memory.mountKey("left", selection.view)} hidden={selection.view !== active.view}>
          {selection.view === "thread" ? <Draft /> : <span>Ontology content</span>}
        </div>)}
      </div>
    </>;
  }
  const view = render(<Harness identity={scope} />);
  fireEvent.change(screen.getByLabelText("Review draft"), { target: { value: "Unsubmitted review" } });
  fireEvent.click(screen.getByText("Ontology"));
  expect(screen.getByLabelText("Review draft")).not.toBeVisible();
  fireEvent.click(screen.getByText("Thread"));
  const input = screen.getByLabelText("Review draft");
  expect(input).toHaveValue("Unsubmitted review");
  fireEvent.click(screen.getByText("Toggle pin"));
  expect(screen.getByLabelText("Review draft")).toBe(input);
  expect(input).toHaveValue("Unsubmitted review");
  fireEvent.click(screen.getByText("Toggle pin"));
  expect(screen.getByLabelText("Review draft")).toBe(input);
  fireEvent.click(screen.getByText("Toggle pin"));
  view.rerender(<Harness identity={{ ...scope, contextId: "another-thread" }} />);
  expect(screen.getByLabelText("Review draft")).toHaveValue("Unsubmitted review");
  view.rerender(<Harness identity={{ ...scope, ownerId: "other-owner" }} />);
  expect(screen.getByLabelText("Review draft")).toHaveValue("");
});
