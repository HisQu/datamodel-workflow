// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listDecidableResults } from "../../../api/knowledgeData/knowledgeDataApi";
import type { ExtractionSummary } from "../../../api/knowledgeData/knowledgeDataDecoders";
import ResultPicker from "./ResultPicker";

/**
 * Spec: A8 (VF0-J1-15): "Accept the knowledge data" takes the result it decides from the
 * results this person may decide now, by name, never as typed text; the value is the result's
 * exact key, a carried revision included. Fictional data only.
 */

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string, values?: { count?: number }) => (values?.count === undefined ? key : `${key}:${String(values.count)}`), i18n: { resolvedLanguage: "en" } }) }));
vi.mock("../../../api/knowledgeData/knowledgeDataApi", () => ({ listDecidableResults: vi.fn() }));
vi.mock("../../sources/document/useSourceDocument", () => ({ useDocumentName: (reference: { documentId: string } | null) => (reference?.documentId === "entry-7" ? "Fictional entry 7" : null) }));

const THREAD = "01a00000-0000-7000-8000-000000000001";
const summary = (source: string, kind: ExtractionSummary["kind"], statements: number): ExtractionSummary => ({
  source, iri: "urn:fictional", state: "proposed", kind, document: `entry-7@${"b".repeat(40)}`, labelList: null, statements, generation: "agent_turn", recordedAt: "2026-10-31T07:00:00Z", review: null,
});

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => { root.unmount(); });
  container.remove();
  vi.unstubAllGlobals();
});

async function render(onPick: (key: string) => void, value?: string): Promise<void> {
  await act(async () => {
    root.render(createElement(ResultPicker, { projectId: "fictional-project", label: "Result to review", value, required: true, onPick }));
    await Promise.resolve();
  });
}

it("lists the results to decide by their document and size, and picks one by its exact key", async () => {
  vi.mocked(listDecidableResults).mockResolvedValue([summary(`${THREAD}#11/r2`, "annotations", 3), summary(`${THREAD}#7`, "instance_data", 1)]);
  const onPick = vi.fn();
  await render(onPick);
  expect(listDecidableResults).toHaveBeenCalledWith("fictional-project", expect.anything());
  expect(container.querySelector('input[type="text"]')).toBeNull();
  const options = [...container.querySelectorAll("label")];
  expect(options.map((option) => option.textContent)).toEqual([expect.stringContaining("Fictional entry 7"), expect.stringContaining("Fictional entry 7")]);
  expect(options[0]?.textContent).toContain("data.index.annotations:3");
  expect(options[1]?.textContent).toContain("data.index.statements:1");
  expect(container.textContent).not.toContain(THREAD);
  act(() => { options[0]?.querySelector("input")?.click(); });
  expect(onPick).toHaveBeenCalledExactlyOnceWith(`${THREAD}#11/r2`);
});

// Spec: the 1a taste round (T2): with nothing to pick, the picker says only that; a required input asks for a pick until one is made.
it("says so when no result waits for this person's decision, and asks for nothing else", async () => {
  vi.mocked(listDecidableResults).mockResolvedValue([]);
  await render(vi.fn());
  expect(container.textContent).toBe("threads.current.inputs.results.none");
});

it("asks for a pick while none is made, and not once one is", async () => {
  vi.mocked(listDecidableResults).mockResolvedValue([summary(`${THREAD}#7`, "instance_data", 1)]);
  await render(vi.fn());
  expect(container.textContent).toContain("threads.current.inputs.results.choose");
  await render(vi.fn(), `${THREAD}#7`);
  expect(container.textContent).not.toContain("threads.current.inputs.results.choose");
});
