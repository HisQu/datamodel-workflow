// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listAnnotationSetChoices, type AnnotationSetChoice } from "../../../api/threads/annotationSetsApi";
import type { ThreadBindings } from "../../../api/threads/liveMessages";
import AnnotationSetPicker from "./AnnotationSetPicker";

/**
 * Spec: #230 (design A, accepted by the orchestrator, 1 Dec): an annotations input is filled by
 * picking a reviewed annotation set, never typed. The sets that fit the Run's documents come
 * first and are picked by their exact version; those that don't stay listed, disabled, with the
 * reason module B gives; with none that fits, the field says why in one line. Every row says which
 * set it is by its label list's version (image check, 1 Dec). Fictional data only.
 */

vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, values?: { count?: number; version?: string }) =>
      [key, values?.count, values?.version].filter((part) => part !== undefined).join(":"),
    i18n: { language: "en" },
  }),
}));
vi.mock("../../../api/threads/annotationSetsApi", () => ({ listAnnotationSetChoices: vi.fn() }));
vi.mock("../../sources", () => ({
  useDocumentName: (reference: { documentId: string } | null) =>
    reference?.documentId === "entry-7" ? "Fictional entry 7" : null,
}));

const LABEL_LIST = `labels@${"a".repeat(40)}`;
const EARLIER_LABEL_LIST = `labels@${"9".repeat(40)}`;
vi.mock("../../versions", () => ({
  useVersionLabels: () => ({
    status: "loaded",
    value: new Map([[LABEL_LIST, { version: "1.2.0", labelledAt: "2026-11-30T09:00:00Z" }]]),
  }),
  labelOf: (labels: { value: Map<string, unknown> }, reference: string) => labels.value.get(reference) ?? null,
}));

const BINDINGS = {
  content_version: `content@${"c".repeat(40)}`,
  corpus_version: `corpus@${"d".repeat(40)}`,
  subject: `entry-7@${"b".repeat(40)}`,
} as ThreadBindings;
const FITTING = `set-1@${"e".repeat(40)}`;
const EARLIER = `set-2@${"f".repeat(40)}`;
const choice = (reference: string, fit: AnnotationSetChoice["fit"], labelList = LABEL_LIST): AnnotationSetChoice => ({
  reference,
  documents: [`entry-7@${"b".repeat(40)}`],
  labelList,
  annotations: 4,
  fit,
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
  act(() => {
    root.unmount();
  });
  container.remove();
  vi.unstubAllGlobals();
});

async function render(onPick: (reference: string) => void, value?: string): Promise<void> {
  await act(async () => {
    root.render(
      createElement(AnnotationSetPicker, {
        source: { projectId: "fictional-project", bindings: BINDINGS },
        label: "Annotated entries",
        value,
        required: false,
        onPick,
      }),
    );
    await Promise.resolve();
  });
}

it("offers the sets on the Run's documents, picks a fitting one by its version, and refuses the rest with their reason", async () => {
  vi.mocked(listAnnotationSetChoices).mockResolvedValue([
    choice(FITTING, "fits"),
    choice(EARLIER, "other_label_list", EARLIER_LABEL_LIST),
  ]);
  const onPick = vi.fn();
  await render(onPick);
  expect(listAnnotationSetChoices).toHaveBeenCalledWith("fictional-project", BINDINGS, expect.anything());
  expect(container.querySelector('input[type="text"], textarea')).toBeNull();
  const [fitting, refused] = [...container.querySelectorAll<HTMLInputElement>('input[type="radio"]')];
  expect(container.textContent).toContain("Fictional entry 7");
  expect(container.textContent).toContain("data.index.annotations:4");
  expect(container.textContent).not.toContain(FITTING);
  expect(fitting?.disabled).toBe(false);
  expect(refused?.disabled).toBe(true);
  expect(container.textContent).toContain("threads.current.inputs.annotationSets.refused.other_label_list");
  // The same documents and count, told apart by the label list each was made with.
  expect(container.textContent).toContain("threads.current.inputs.annotationSets.labelList:1.2.0");
  expect(container.textContent).toContain("threads.current.inputs.annotationSets.labelListUnlabelled");
  act(() => {
    fitting?.click();
  });
  expect(onPick).toHaveBeenCalledExactlyOnceWith(FITTING);
});

it("keeps a picked set checked when the field renders again, as a retry does", async () => {
  vi.mocked(listAnnotationSetChoices).mockResolvedValue([choice(FITTING, "fits")]);
  await render(vi.fn(), FITTING);
  expect(container.querySelector<HTMLInputElement>('input[type="radio"]')?.checked).toBe(true);
});

it("says in one line that none fits when every set is refused", async () => {
  vi.mocked(listAnnotationSetChoices).mockResolvedValue([choice(EARLIER, "not_accepted")]);
  await render(vi.fn());
  expect(container.textContent).toContain("threads.current.inputs.annotationSets.none");
  expect(container.querySelector<HTMLInputElement>('input[type="radio"]')?.disabled).toBe(true);
});
