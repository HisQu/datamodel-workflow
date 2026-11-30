// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import i18n from "../../../i18n";
import ProvenancePanel from "./ProvenancePanel";

// Fictional IDs, people and Run; nothing real.
const THREAD = "01a1a0cb-0000-7000-8000-000000000001";
const STEP = "01a15e6f-0000-7000-8000-000000000002@ad4b1e6c801d1cbdb1882867f449c9fc82ef1775";
const VIEWER = "01a1a0cb-0000-7000-8000-000000000003";
// The viewer is signed in; the project's member list is empty.
vi.mock("../../../session/sessionContext", async (original) => ({ ...await original(), useSession: () => ({ session: { status: "signedIn", session: { account: { userId: VIEWER } } } }) }));
vi.mock("../../../api/access/accessApi", async (original) => ({ ...await original(), listProjectPeople: () => Promise.resolve([]) }));
vi.mock("../../../api/threads/threadsApi", () => ({ readThread: vi.fn(() => Promise.resolve({ title: "Fictional regest run" })) }));
// Items and versions are named by their owners; here by fixed names and labels.
vi.mock("../../items", async (original) => ({ ...await original(), ItemReferenceName: ({ reference }: { reference: string }) => createElement("a", null, reference === STEP ? "Review the extraction" : "Another item") }));
vi.mock("../../versions", async (original) => ({
  ...await original(),
  ContentVersionName: () => createElement("span", null, "Fictional data model 1.0.0"),
  useVersionLabels: () => ({ status: "loaded", value: new Map([[STEP, { itemId: null, version: "1.2.0", reference: STEP, changeLine: "", bump: null, reasons: [], confirmed: true, labelledAt: "2026-11-01T09:00:00Z" }]]) }),
}));

const extraction = {
  source: `${THREAD}#70`, iri: "https://example.invalid/result", provenanceGraph: "https://example.invalid/provenance",
  state: "proposed", recordedAt: "2026-11-03T09:50:00Z", projectId: "project", threadId: THREAD, outputEntry: 70,
  document: "document@version", labelList: null, model: "model@commit",
  generation: { kind: "human_review", stepRequestEntry: 68, stepKey: "review_extraction", step: STEP, reviewer: VIEWER, reviewedOutput: `${THREAD}#66`, placement: null },
  statements: [], instanceStatements: [], decisions: [], mappingVersion: "dmw-provenance@1", assertionDigest: "sha256:a", provenanceDigest: "sha256:b",
  canDecide: true, review: null, lineage: { acceptedHead: null, pending: [] }, workingStateOf: null, superseded: [], skipped: [],
} satisfies Extraction;

/** The panel's rows outside Technical details, each label and value apart as a reader sees them, and the details. */
async function renderedRows(shownExtraction: Extraction, language: "de" | "en", read: (shown: string, technical: HTMLDetailsElement | null) => void) {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage(language);
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => { root.render(withWorkspace(createElement(MemoryRouter, null, createElement(ProvenancePanel, { extraction: shownExtraction })))); await Promise.resolve(); });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    const technical = container.querySelector("details");
    const shown = [...container.querySelectorAll("dl")].filter((list) => technical?.contains(list) !== true).flatMap((list) => [...list.querySelectorAll("dt, dd")].map((cell) => cell.textContent)).join(" ");
    read(shown, technical);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
}

it("names the Run, the step and the review in place of IDs, which only Technical details show", async () => {
  // Spec: F155 (3 Nov, decided 10:58): "Herkunft" lists names and links, not raw IDs: the Run's title and entry,
  // the step's name and version label, "Ihre Prüfung"; the raw IDs under "Technische Details" only.
  await renderedRows(extraction, "en", (shown, technical) => {
    expect(shown).toContain("Fictional regest run · entry 70");
    expect(shown).toContain("Your review");
    expect(shown).toContain("Review the extraction");
    expect(shown).toContain("1.2.0");
    expect(shown).toMatch(/\bentry 66\b/i);
    for (const id of [THREAD, STEP, "review_extraction", "#70", "#66"]) expect(shown).not.toContain(id);
    expect(technical?.open).toBe(false);
    for (const id of [`${THREAD}#70`, STEP, "review_extraction", `${THREAD}#66`]) expect(technical?.textContent).toContain(id);
  });
});

it("says the viewer's own PC and request as German says them, never \"von Sie\"", async () => {
  // Spec: F155 (3 Nov, decided 10:58): "von Ihnen" where the person is the viewer. Tonight's review (28 Nov) read
  // "Lief auf dem PC von Sie"; the PC reads as the Run's hosting line words it ("Läuft auf: Ihrem PC").
  const ranHere = {
    ...extraction,
    generation: {
      kind: "agent_turn", turnId: "turn", requestEntry: 68, resultEntry: 70, stepKey: null, workflow: null, step: null, prompt: null,
      contentVersion: "data-model@version", corpusVersion: null, referencesRead: [], inputDigest: "sha256:c",
      route: { kind: "agent", name: "fictional-agent", requestedModel: null }, ran: null,
      host: VIEWER, connectorId: null, requestedBy: VIEWER, startedAt: null, finishedAt: null, serverVersion: "0.1.0",
    },
  } satisfies Extraction;
  await renderedRows(ranHere, "de", (shown) => {
    expect(shown).toContain("Lief auf Ihrem PC");
    expect(shown).toContain("Angefordert von Ihnen");
    expect(shown).not.toMatch(/\bvon Sie\b/);
  });
});
