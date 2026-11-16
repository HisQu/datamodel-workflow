// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import type { ResultSummary } from "../datasets/resultSummary";
import ReleaseRequestSummary from "./ReleaseRequestSummary";

const asked = vi.hoisted((): string[][] => []);
vi.mock("../../../shell/workspace", () => ({ WorkspaceLink: ({ route, children }: { route: string; children: ReactNode }) => createElement("a", { href: route }, children) }));
vi.mock("../../items", async (original) => ({ ...await original(), ItemReferenceName: ({ reference }: { reference: string }) => createElement("a", null, `Schema ${reference}`) }));
vi.mock("../../sources", async (original) => ({ ...await original(), DocumentVersionName: ({ reference }: { reference: string }) => createElement("a", null, `Document ${reference}`) }));
vi.mock("../../versions", async (original) => ({ ...await original(), ContentVersionName: ({ reference }: { reference: string }) => createElement("span", null, `Version ${reference}`) }));
vi.mock("../../../projects/members/useMemberNames", () => ({
  useMemberNames: () => ({ members: [], currentUserId: "user-you", nameOf: (userId: string) => ({ "user-ada": "Ada Fiktiva", "user-you": "you" })[userId] ?? "Unknown person" }),
}));
vi.mock("../datasets/acceptedResults", async (original) => ({
  ...await original(),
  loadResultSummaries: (sources: readonly string[]) => {
    asked.push([...sources]);
    return Promise.resolve(sources.map((source): ResultSummary => ({
      source, document: "fiction@v1", kind: "instance_data", statements: 3, recordedAt: "2026-10-25T12:00:00Z",
      origin: { made: { by: "agent", startedBy: "user-ada" }, accepted: { curator: "user-you", at: "2026-10-25T13:00:00Z" } },
      run: "run-7", processSchema: "fictional-extract@2",
    })));
  },
}));

it("shows each chosen result as the chooser did, with the content version, title, licence and destination", async () => {
  // Spec: the orchestrator, 16 Nov (the ui-review's P1): before a person confirms "under your
  // name", they see what the release holds: each result by its document, its size, who made
  // and who accepted it, the process schema and Run that produced it, linked; and the content
  // version, title, licence and destination. The review step showed only "1 result".
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const request = { model_version: "c0ffee1", members: ["run-7#4"], expected_latest_version: 0, metadata: { title: "Fictional register", licence: "CC-BY-4.0", description: "", keywords: [] }, publish_to_researchspace: true };
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    await act(async () => { root.render(createElement(ReleaseRequestSummary, { projectId: "fictional-project", request })); await new Promise((resolve) => setTimeout(resolve, 0)); });
    const text = host.textContent;
    expect(asked).toEqual([["run-7#4"]]);
    expect(text).toContain("Version c0ffee1");
    expect(text).toContain("3 statements");
    expect(text).toContain("Document fiction@v1");
    expect(text).toContain("Made by an agent step started by Ada Fiktiva");
    expect(text).toContain("Accepted by you");
    expect(text).toContain("Schema fictional-extract@2");
    expect(host.querySelector('a[href="/threads/run-7"]')?.textContent).toBe("Open the Run");
    expect(text).toContain("Fictional register");
    expect(text).toContain("CC-BY-4.0");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});
