// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import type { ServedStatement } from "../../../../../vendor/regest-view";
import ConclusionsSection from "../../../../../vendor/regest-view/view/conclusions/ConclusionsSection";

vi.mock("../../../../../api/content/ontologyApi", async (original) => ({
  ...(await original()),
  listOntologyTerms: () => Promise.resolve({ terms: [] }),
}));
vi.mock("../../../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "project" }) }));
vi.mock("../../../../../shell/workspace", () => ({
  WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children),
}));

// A fictional conclusion resting on two factoids; no real person or term.
const MODEL = "http://fictional.example.invalid/factoids#";
const DERIVED_FROM = "http://www.w3.org/ns/prov#wasDerivedFrom";
const statement: ServedStatement = {
  number: 4,
  key: "r#4",
  note: "",
  subjects: [],
  rows: [],
  evidence: [],
  anchors: [],
  triples: [],
};
const individual = (name: string, kind: string) => ({
  iri: `<urn:fictional:${name}>`,
  name: null,
  words: null,
  classes: [`${MODEL}${kind}`],
});
const factoid = individual("factoidAnnates", "Factoid");
const conclusion = {
  line: {
    shown: { key: "r#4", source: "r", modelCommit: "c", view: null, accepted: true, statement },
    layout: {
      said: [
        {
          individual: individual("inference", "Assertion"),
          rows: [
            {
              property: `${MODEL}assertsEvent`,
              values: [{ kind: "individual" as const, individual: individual("annatesFor", "AnnatesFor") }],
            },
            { property: DERIVED_FROM, values: [{ kind: "individual" as const, individual: factoid }] },
          ],
        },
      ],
      evidence: [],
    },
    absorbed: [],
  },
  premises: ["r#2", "r#3"],
};
const labels = new Map([
  ["r#2", "#1 Provision"],
  ["r#3", "#2 Annates"],
]);

async function rendered(
  conclusions: Parameters<typeof ConclusionsSection>[0]["conclusions"],
  onSelect: (keys: readonly string[]) => void,
) {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const container = document.createElement("div");
  const root = createRoot(container);
  await act(async () => {
    root.render(
      createElement(ConclusionsSection, {
        conclusions,
        shape: { premises: DERIVED_FROM },
        labelOf: (key: string) => labels.get(key) ?? key,
        numbers: new Map([["r#4", 3]]),
        cards: new Map(),
        extra: undefined,
        statementShape: null,
        readings: undefined,
        focus: { highlighted: new Set<string>(), selected: new Set<string>(), onPoint: vi.fn(), onSelect },
      }),
    );
    await Promise.resolve();
  });
  return {
    container,
    unmount: () =>
      act(async () => {
        root.unmount();
        await Promise.resolve();
      }),
  };
}

it("names what a conclusion rests on as the statements they are, each followed into the text on its own", async () => {
  // Spec: Daniel's render_statement for an inference: "Beruht auf" with "#n Kind" links, and no row of the premise
  // property besides; C-B7 AB-3 ("inferred from a2, a6" with the chain); the focus contract: a click on an action
  // inside a line does only that (PartStatements).
  const onSelect = vi.fn();
  const { container, unmount } = await rendered([conclusion], onSelect);
  try {
    const refs = [...container.querySelectorAll("dd button")];
    expect(refs.map((ref) => ref.textContent)).toEqual(["#1 Provision", "#2 Annates"]);
    await act(async () => {
      refs[1]?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
      await Promise.resolve();
    });
    expect(onSelect).toHaveBeenCalledExactlyOnceWith(["r#3"]);
    expect(container.textContent).not.toContain("wasDerivedFrom");
    expect(container.querySelector("section")?.id).toBe("regest-conclusions");
  } finally {
    await unmount();
  }
  // draws no section without conclusions, as Daniel's viewer.
  {
    // Spec: regest_viewer.py:496 and :500 emit the Conclusions link and section only when there are any; the
    // orchestrator's decision of 4 Nov 11:09: the section appears only when a result holds a conclusion.
    const { container, unmount } = await rendered([], vi.fn());
    try {
      expect(container.innerHTML).toBe("");
    } finally {
      await unmount();
    }
  }
});
