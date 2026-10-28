// @vitest-environment happy-dom
import { act, createElement, useState } from "react";
import { createRoot } from "react-dom/client";
import { expect, it } from "vitest";
import i18n from "../../../i18n";
import { acceptedChoices, includedMembers, type AcceptedChoice } from "../datasets/acceptedResults";
import AcceptedResultsPicker from "./AcceptedResultsPicker";

const raw = [
  { source: "old#9", statements: 1, lineage: "new#3", replaces: [] },
  { source: "new#3", statements: 1, lineage: "new#3", replaces: ["old#9"] },
  { source: "independent#1", statements: 1, lineage: null, replaces: [] },
];
const choices: readonly AcceptedChoice[] = acceptedChoices(
  raw.map((choice) => ({ ...choice, iri: "urn:fictional", state: "accepted", kind: "instance_data", document: "fiction@v", labelList: null, generation: "human_review", recordedAt: "2026-10-25T12:00:00Z", review: null })),
  raw.map((choice) => ({ source: choice.source, lineage: { acceptedHead: choice.lineage, pending: [] }, superseded: choice.replaces })),
);

/** The picker with its overrides held as the dialog holds them; `seen` gets each selection. */
function Harness({ seen }: { seen: (members: string[]) => void }) {
  const [overrides, setOverrides] = useState<ReadonlyMap<string, boolean>>(new Map());
  seen(includedMembers(choices, overrides));
  return createElement(AcceptedResultsPicker, { choices, overrides, onChange: setOverrides });
}

async function render(seen: (members: string[]) => void): Promise<{ host: HTMLElement; unmount: () => Promise<void> }> {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  await act(async () => { await Promise.resolve(); root.render(createElement(Harness, { seen })); });
  return { host, unmount: async () => { await act(async () => { await Promise.resolve(); root.unmount(); }); host.remove(); } };
}

it("selects only the current accepted head by default", async () => {
  // Spec: M3-9-C14: opening the dialog must not publish both old and corrected values.
  let members: string[] = [];
  const { host, unmount } = await render((selected) => { members = selected; });
  try {
    expect([...host.querySelectorAll<HTMLInputElement>('input[type="checkbox"]')].map((input) => input.checked)).toEqual([false, true, true]);
    expect(host.textContent).toContain("Replaces earlier result: old#9");
    expect(members).toEqual(["new#3", "independent#1"]);
  } finally { await unmount(); }
});

it("chooses an older revision instead of the head and can switch back", async () => {
  // Spec: ADR-0025 §4 permits one revision per lineage; the brief permits choosing an older state.
  let members: string[] = [];
  const { host, unmount } = await render((selected) => { members = selected; });
  try {
    const inputs = [...host.querySelectorAll<HTMLInputElement>('input[type="checkbox"]')];
    await act(async () => { await Promise.resolve(); inputs[0]?.click(); });
    expect(inputs.map((input) => input.checked)).toEqual([true, false, true]);
    expect(members).toEqual(["old#9", "independent#1"]);
    await act(async () => { await Promise.resolve(); inputs[1]?.click(); });
    expect(inputs.map((input) => input.checked)).toEqual([false, true, true]);
    expect(members).toEqual(["new#3", "independent#1"]);
  } finally { await unmount(); }
});
