// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import "../../../../i18n";
import { readAuthoredItem, type AuthoredItem } from "../../../../api/content/authoring/processAuthoringApi";
import type { AnnotationSet } from "../../../../api/threads/liveMessages";
import { withLabel } from "../../../annotation/annotationEditing";
import AnnotationSetEdit from "./AnnotationSetEdit";

const save = vi.fn();
vi.mock("../../../threads/prepare/author/editStep", () => ({ useStepBeforeThread: () => ({ save, shownIn: null }) }));
vi.mock("../../../../api/content/authoring/processAuthoringApi", async (original) => ({ ...await original(), readAuthoredItem: vi.fn() }));
vi.mock("../../../changeSets/ChangeSetPicker", () => ({ default: () => null }));
// The span editor's own interaction is the annotation feature's; here it relabels the first span.
vi.mock("../../../annotation/EditableAnnotationSet", () => ({
  default: ({ set, onChange }: { set: AnnotationSet; onChange: (next: AnnotationSet) => void }) =>
    createElement("button", { type: "button", onClick: () => { onChange(withLabel(set, 0, "place")); } }, `label: ${set.annotations[0]?.label ?? ""}`),
}));

const ITEM = "01a18493-0000-7000-8000-000000000001";
const BLOB = "a".repeat(40);
const DOCUMENT = `01a18493-0000-7000-8000-000000000002@${"d".repeat(40)}`;
const SET: AnnotationSet = {
  output_kind: "annotations",
  document: DOCUMENT,
  label_list: `01a18493-0000-7000-8000-000000000003@${"b".repeat(40)}`,
  annotations: [{ segment: `${DOCUMENT}#head`, start: 0, end: 7, quote: "Ortwin ", label: "person", note: "" }],
};
const STORED: AuthoredItem = {
  reference: `${ITEM}@${BLOB}`, itemId: ITEM, kind: "artifact", name: "Annotations of a fictional entry", madeBy: null,
  content: { kind: "artifact", definition: { kind: "artifact", name: "Annotations of a fictional entry", media_type: "application/json", schema: "dmw-annotation-set/1", derived_from: [], content: {} } },
} as unknown as AuthoredItem;

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  save.mockReset().mockResolvedValue({ kind: "committed", changeSetId: "change-set-1" });
  vi.mocked(readAuthoredItem).mockResolvedValue(STORED);
});
afterEach(() => { act(() => { root.unmount(); }); host.remove(); });

// Spec: W-15 (F88, F96; ADR-0031 D2): a merged annotation set is edited in place on Documents, and
// one Save proposes the edited set through the "Edit an item" step as a replace of the artifact.
it("saves the edited set through the edit step as the artifact's new content", async () => {
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(AnnotationSetEdit, { projectId: "project", reference: `${ITEM}@${BLOB}`, name: "Annotations of a fictional entry", set: SET })));
    await Promise.resolve();
  });
  const editor = [...host.querySelectorAll("button")].find((button) => button.textContent.startsWith("label:"));
  await act(async () => { editor?.click(); await Promise.resolve(); });
  expect(editor?.textContent).toBe("label: place");

  const propose = [...host.querySelectorAll("button")].find((button) => button.textContent === "Propose the changes");
  await act(async () => { propose?.click(); await Promise.resolve(); await Promise.resolve(); await Promise.resolve(); });
  expect(save).toHaveBeenCalledTimes(1);
  const [projectId, , builders] = save.mock.calls[0] as [string, unknown, readonly ((head: string | null) => Promise<readonly unknown[]>)[]];
  expect(projectId).toBe("project");
  const [build] = builders;
  if (build === undefined) throw new Error("The save names one commit.");
  const [edit] = await build(null);
  expect(edit).toMatchObject({ operation: "replace", item_id: ITEM, based_on: BLOB, content: { schema: "dmw-annotation-set/1", content: { document: DOCUMENT, annotations: [{ label: "place" }] } } });
  expect((edit as { content: { content: Record<string, unknown> } }).content.content).not.toHaveProperty("output_kind");
});
