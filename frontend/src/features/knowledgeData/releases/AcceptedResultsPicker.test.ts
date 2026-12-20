// @vitest-environment happy-dom
import { act, createElement, useState, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { acceptedChoices, includedMembers, type AcceptedChoice } from "../datasets/acceptedResults";
import type { ResultSummary } from "../datasets/resultSummary";
import AcceptedResultsPicker from "./AcceptedResultsPicker";

vi.mock("../../../shell/workspace", () => ({
  WorkspaceLink: ({ route, children }: { route: string; children: ReactNode }) =>
    createElement("a", { href: route }, children),
}));
vi.mock("../../items", async (original) => ({
  ...(await original()),
  ItemReferenceName: ({ reference }: { reference: string }) => createElement("a", null, `Schema ${reference}`),
}));
vi.mock("../../sources", async (original) => ({
  ...(await original()),
  DocumentVersionName: ({ reference }: { reference: string }) => createElement("a", null, `Document ${reference}`),
}));
vi.mock("../../../projects/members/useMemberNames", () => ({
  useMemberNames: () => ({
    members: [],
    currentUserId: "user-you",
    nameOf: (userId: string) => ({ "user-ada": "Ada Fiktiva", "user-you": "you" })[userId] ?? "Unknown person",
  }),
}));

const raw = [
  { source: "old#9", statements: 1, lineage: "new#3", replaces: [] },
  { source: "new#3", statements: 1, lineage: "new#3", replaces: ["old#9"] },
  { source: "independent#1", statements: 1, lineage: null, replaces: [] },
];
const choices: readonly AcceptedChoice[] = acceptedChoices(
  raw.map((choice) => ({
    ...choice,
    iri: "urn:fictional",
    state: "accepted",
    kind: "instance_data",
    document: "fiction@v",
    labelList: null,
    generation: "human_review",
    recordedAt: "2026-10-25T12:00:00Z",
    review: null,
    subject: null,
    processSchema: null,
    madeBy: "fictional-person",
  })),
  raw.map((choice) => ({
    source: choice.source,
    lineage: { acceptedHead: choice.lineage, pending: [] },
    superseded: choice.replaces,
  })),
);

/** Each choice as its record says: made by an agent step Ada started, in Run "run-7", accepted by you. */
const summaries = new Map<string, ResultSummary>(
  choices.map((choice) => [
    choice.source,
    {
      source: choice.source,
      document: choice.document,
      kind: "instance_data",
      statements: choice.statements,
      recordedAt: choice.recordedAt,
      origin: {
        made: { by: "agent", startedBy: "user-ada" },
        accepted: { curator: "user-you", at: "2026-10-25T13:00:00Z" },
      },
      run: "run-7",
      processSchema: "fictional-extract@2",
    },
  ]),
);

/** The picker with its overrides held as the dialog holds them; `seen` gets each selection. */
function Harness({ seen }: { seen: (members: string[]) => void }) {
  const [overrides, setOverrides] = useState<ReadonlyMap<string, boolean>>(new Map());
  seen(includedMembers(choices, overrides));
  return createElement(AcceptedResultsPicker, {
    projectId: "fictional-project",
    choices,
    summaries,
    overrides,
    onChange: setOverrides,
  });
}

async function render(seen: (members: string[]) => void): Promise<{ host: HTMLElement; unmount: () => Promise<void> }> {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  await act(async () => {
    await Promise.resolve();
    root.render(createElement(Harness, { seen }));
  });
  return {
    host,
    unmount: async () => {
      await act(async () => {
        await Promise.resolve();
        root.unmount();
      });
      host.remove();
    },
  };
}

it("selects only the current accepted head by default", async () => {
  // Spec: M3-9-C14: opening the dialog must not publish both old and corrected values.
  let members: string[] = [];
  const { host, unmount } = await render((selected) => {
    members = selected;
  });
  try {
    expect(
      [...host.querySelectorAll<HTMLInputElement>('input[type="checkbox"]')].map((input) => input.checked),
    ).toEqual([false, true, true]);
    expect(host.textContent).toContain("Replaces earlier result: old#9");
    expect(members).toEqual(["new#3", "independent#1"]);
  } finally {
    await unmount();
  }
});

it("chooses an older revision instead of the head and can switch back", async () => {
  // Spec: ADR-0025 §4 permits one revision per lineage; the brief permits choosing an older state.
  let members: string[] = [];
  const { host, unmount } = await render((selected) => {
    members = selected;
  });
  try {
    const inputs = [...host.querySelectorAll<HTMLInputElement>('input[type="checkbox"]')];
    await act(async () => {
      await Promise.resolve();
      inputs[0]?.click();
    });
    expect(inputs.map((input) => input.checked)).toEqual([true, false, true]);
    expect(members).toEqual(["old#9", "independent#1"]);
    await act(async () => {
      await Promise.resolve();
      inputs[1]?.click();
    });
    expect(inputs.map((input) => input.checked)).toEqual([false, true, true]);
    expect(members).toEqual(["new#3", "independent#1"]);
  } finally {
    await unmount();
  }
});

it("says what each result is: its document, its size, who made and accepted it, and the process schema and Run it came from", async () => {
  // Spec: Johannes, 12 Nov 10:50: the release step gave "no overview what actually is released
  // there"; todo 3.1: per result its document with a link, its kind, who made and who accepted it;
  // the orchestrator, 16 Nov: and the process schema and Run that produced it, linked.
  const { host, unmount } = await render(() => undefined);
  try {
    const row = [...host.querySelectorAll("li")].find(
      (item) => item.textContent.includes("Document fiction@v") && item.textContent.includes("Made by"),
    );
    expect(row?.textContent).toContain("1 statement");
    expect(row?.textContent).toContain("Made by an agent step started by Ada Fiktiva");
    expect(row?.textContent).toContain("Accepted by you");
    expect([...(row?.querySelectorAll('a[href^="/"]') ?? [])].map((link) => link.textContent)).toEqual([
      "Open the result",
      "Open the Run",
    ]);
    expect(row?.querySelector('a[href="/threads/run-7"]')).not.toBeNull();
    expect(row?.textContent).toContain("Process schema");
    expect(row?.textContent).toContain("Schema fictional-extract@2");
  } finally {
    await unmount();
  }
});
