// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import "../../../../i18n";
import { readAuthoredItem, type AuthoredItem } from "../../../../api/content/authoring/processAuthoringApi";
import type { AnnotationSet } from "../../../../api/threads/liveMessages";
import { allowing } from "../../../../api/access/decisionFixtures";
import { inChosenProject } from "../../../../projects/projectContextFixture";
import { withWorkspace } from "../../../../shell/workspace/workspaceTestFixture";
import { withLabel } from "../../../annotation/annotationEditing";
import type { OwnSaves } from "../../../changeSets";
import type ChangeSetPicker from "../../../changeSets/ChangeSetPicker";
import { DraftGuardContext } from "../../../processAuthoring/draft/draftGuardContext";
import AnnotationSetEdit from "./AnnotationSetEdit";

type PickerProps = Parameters<typeof ChangeSetPicker>[0];
const save = vi.fn();
const onClose = vi.fn();
const requestClose = vi.fn();
vi.mock("../../../threads/prepare/author/editStep", () => ({ useStepBeforeThread: () => ({ save, shownIn: null }) }));
vi.mock("../../../../api/content/authoring/processAuthoringApi", async (original) => ({
  ...(await original()),
  readAuthoredItem: vi.fn(),
}));
// The edited item is the project's own: it is replaced, not copied (`GET /content/items/{ref}/projects`).
vi.mock("../../../../api/content/itemsApi", async (original) => ({
  ...(await original()),
  readItemShowing: vi.fn().mockResolvedValue({ projectIds: ["project"], ownProjectId: "project" }),
}));
vi.mock("../../../changeSets/ChangeSetPicker", () => ({
  default: ({ choice, onChange, disabled }: PickerProps) => {
    const onClick = onChange.bind(null, { kind: "existing", changeSetId: "b" });
    return createElement("button", { title: JSON.stringify(choice), disabled, onClick }, "another change set");
  },
}));
// The span editor's own interaction is the annotation feature's; here one button relabels each span.
vi.mock("../../../annotation/EditableAnnotationSet", () => ({
  default: ({ set, onChange }: { set: AnnotationSet; onChange: (next: AnnotationSet) => void }) =>
    createElement(
      "div",
      null,
      set.annotations.map((annotation, index) =>
        createElement(
          "button",
          {
            key: index,
            type: "button",
            onClick: () => {
              onChange(withLabel(set, index, "place"));
            },
          },
          `label ${String(index)}: ${annotation.label}`,
        ),
      ),
    ),
}));

const ITEM = "01a18493-0000-7000-8000-000000000001";
const BLOB = "a".repeat(40);
const DOCUMENT = `01a18493-0000-7000-8000-000000000002@${"d".repeat(40)}`;
const SET: AnnotationSet = {
  output_kind: "annotations",
  document: DOCUMENT,
  label_list: `01a18493-0000-7000-8000-000000000003@${"b".repeat(40)}`,
  annotations: [
    { segment: `${DOCUMENT}#head`, start: 0, end: 6, quote: "Ortwin", label: "person", note: "" },
    { segment: `${DOCUMENT}#head`, start: 7, end: 16, quote: "Fabelmann", label: "person", note: "" },
  ],
};
const STORED: AuthoredItem = {
  reference: `${ITEM}@${BLOB}`,
  itemId: ITEM,
  kind: "artifact",
  name: "Annotations of a fictional entry",
  madeBy: null,
  content: {
    kind: "artifact",
    definition: {
      kind: "artifact",
      name: "Annotations of a fictional entry",
      media_type: "application/json",
      schema: "dmw-annotation-set/1",
      derived_from: [],
      content: {},
    },
  },
} as unknown as AuthoredItem;

let host: HTMLDivElement;
let root: Root;
// The person may propose changes in the project, so Propose is offered.
const page = (children: ReactNode) =>
  withWorkspace(
    createElement(MemoryRouter, null, inChosenProject(children, "project", allowing(["propose_change"], "project"))),
  );
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  save.mockReset().mockResolvedValue({ kind: "committed", changeSetId: "change-set-1" });
  vi.mocked(readAuthoredItem).mockResolvedValue(STORED);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  host.remove();
});

// Spec: W-15 (F88, F96; ADR-0031 D2): a merged annotation set is edited in place on Documents, and
// one Save proposes the edited set through the "Edit an item" step as a replace of the artifact.
it("saves the edited set through the edit step as the artifact's new content", async () => {
  await act(async () => {
    root.render(
      page(
        createElement(AnnotationSetEdit, {
          projectId: "project",
          reference: `${ITEM}@${BLOB}`,
          name: "Annotations of a fictional entry",
          set: SET,
          onClose,
        }),
      ),
    );
    await Promise.resolve();
  });
  const relabel = async (index: number) => {
    const span = [...host.querySelectorAll("button")].find((button) =>
      button.textContent.startsWith(`label ${String(index)}:`),
    );
    await act(async () => {
      span?.click();
      await Promise.resolve();
    });
  };
  await relabel(0);
  expect(host.textContent).toContain("label 0: place");

  const propose = [...host.querySelectorAll("button")].find((button) => button.textContent === "Propose the changes");
  await act(async () => {
    propose?.click();
    await Promise.resolve();
    await Promise.resolve();
    await Promise.resolve();
  });
  expect(save).toHaveBeenCalledTimes(1);
  const [projectId, , builders] = save.mock.calls[0] as [
    string,
    unknown,
    readonly ((head: string | null) => Promise<readonly unknown[]>)[],
  ];
  expect(projectId).toBe("project");
  const [build] = builders;
  if (build === undefined) throw new Error("The save names one commit.");
  const [edit] = await build(null);
  expect(edit).toMatchObject({
    operation: "replace",
    item_id: ITEM,
    based_on: BLOB,
    content: {
      schema: "dmw-annotation-set/1",
      content: { document: DOCUMENT, annotations: [{ label: "place" }, { label: "person" }] },
    },
  });
  expect((edit as { content: { content: Record<string, unknown> } }).content.content).not.toHaveProperty("output_kind");
});

// Spec: Sol S2: a second save starts from what the first saved, so it never undoes it.
it("keeps a saved edit in the next save", async () => {
  await act(async () => {
    root.render(
      page(
        createElement(AnnotationSetEdit, {
          projectId: "project",
          reference: `${ITEM}@${BLOB}`,
          name: "Annotations of a fictional entry",
          set: SET,
          onClose,
        }),
      ),
    );
    await Promise.resolve();
  });
  const click = async (text: string) => {
    const button = [...host.querySelectorAll("button")].find((each) => each.textContent.startsWith(text));
    await act(async () => {
      button?.click();
      await Promise.resolve();
      await Promise.resolve();
      await Promise.resolve();
    });
  };
  // A refusal belongs to where the save went: none is chosen while it is being sent, the refusal goes once another
  // change set is, and the edits stay.
  let answer = (): void => undefined;
  save.mockReturnValueOnce(new Promise((_resolve, reject) => (answer = reject.bind(null, new Error("Refused")))));
  await click("label 0:");
  await click("Propose the changes");
  const picker = [...host.querySelectorAll("button")].find((each) => each.textContent === "another change set");
  expect(picker?.disabled).toBe(true);
  await act(async () => {
    answer();
    await new Promise((resolve) => setTimeout(resolve));
  });
  expect(host.querySelector('[role="alert"]')).not.toBeNull();
  await click("another change set");
  expect(host.querySelector('[role="alert"]')).toBeNull();
  // The step's own change set takes the save all the same: the picker names the one that refused.
  save.mockImplementationOnce((_project, _choice, _builders, own: OwnSaves) => {
    own.into = "a";
    return Promise.reject(new Error("Refused"));
  });
  await click("Propose the changes");
  expect(picker?.title).toContain('"a"');
  save.mockClear();
  await click("Propose the changes");
  await click("label 1:");
  await click("Propose the changes");
  expect(save).toHaveBeenCalledTimes(2);
  const [, , builders] = save.mock.calls[1] as [
    string,
    unknown,
    readonly ((head: string | null) => Promise<readonly unknown[]>)[],
  ];
  const [build] = builders;
  if (build === undefined) throw new Error("The save names one commit.");
  const [edit] = await build(null);
  expect(
    (edit as { content: { content: { annotations: { label: string }[] } } }).content.content.annotations.map(
      (annotation) => annotation.label,
    ),
  ).toEqual(["place", "place"]);
});

// Spec: W-15 with Sol S1 and S3: closing asks the draft guard about this editor's edits only, never
// about another editor's on the page.
it("closes through the draft guard, about this editor only", async () => {
  await act(async () => {
    root.render(
      page(
        createElement(
          DraftGuardContext.Provider,
          { value: { register: () => () => undefined, requestClose } },
          createElement(AnnotationSetEdit, {
            projectId: "project",
            reference: `${ITEM}@${BLOB}`,
            name: "Annotations of a fictional entry",
            set: SET,
            onClose,
          }),
        ),
      ),
    );
    await Promise.resolve();
  });
  const close = [...host.querySelectorAll("button")].find((button) => button.textContent === "Close the editor");
  await act(async () => {
    close?.click();
    await Promise.resolve();
  });
  expect(requestClose).toHaveBeenCalledTimes(1);
  const [closing, editorId] = requestClose.mock.calls[0] as [() => void, string | undefined];
  expect(editorId).toEqual(expect.any(String));
  closing();
  expect(onClose).toHaveBeenCalledTimes(1);
});

// Spec: Sol S5: the draft guard's Save goes through the session's one submission, so it never
// writes again while "Propose the changes" is still running.
it("never writes from the draft guard while a save is running", async () => {
  const editors: { save: () => Promise<boolean> }[] = [];
  const register = (_id: string, editor: { save: () => Promise<boolean> }) => {
    editors.push(editor);
    return () => undefined;
  };
  save.mockReturnValue(new Promise(() => undefined));
  await act(async () => {
    root.render(
      page(
        createElement(
          DraftGuardContext.Provider,
          { value: { register, requestClose } },
          createElement(AnnotationSetEdit, {
            projectId: "project",
            reference: `${ITEM}@${BLOB}`,
            name: "Annotations of a fictional entry",
            set: SET,
            onClose,
          }),
        ),
      ),
    );
    await Promise.resolve();
  });
  const click = async (text: string) => {
    const button = [...host.querySelectorAll("button")].find((each) => each.textContent.startsWith(text));
    await act(async () => {
      button?.click();
      await Promise.resolve();
      await Promise.resolve();
      await Promise.resolve();
    });
  };
  await click("label 0:");
  await click("Propose the changes");
  expect(save).toHaveBeenCalledTimes(1);
  const guardSave = editors.at(-1)?.save;
  if (guardSave === undefined) throw new Error("The editor registers with the draft guard.");
  await expect(guardSave()).resolves.toBe(false);
  expect(save).toHaveBeenCalledTimes(1);
});
