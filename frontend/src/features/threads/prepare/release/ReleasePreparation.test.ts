// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import type { ApiSchema } from "../../../../api/apiSchema";
import { processTerm } from "../../../../api/content/processTerms";
import ReleasePreparation from "./ReleasePreparation";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../../projects/projectContext", () => ({ useProjects: () => ({}) }));
vi.mock("../../../knowledgeData/releases/releasePermission", () => ({ mayRelease: () => true }));

const MODULE_RELEASE = "https://example.org/fictional/process#ModuleRelease";
/** A listed Workflow exporting one data type, in the shape `GET …/content/workflows` sends. */
const listed = (reference: string, name: string, gives: string, inputs: readonly unknown[] = []) => ({
  reference, name, description: "", step_count: 2, reads_source_version: false, runs_in_project: true, inputs,
  outputs: [{ name: "release", produces: [{ type: gives }] }], purpose: null, kind_class: processTerm("Workflow"), search_text: name,
});

it("offers the Workflows module B would start that give a release or a kind of one, and no other (SOT-03b)", async () => {
  // Spec: SOT-03, B owns the fit; its `gives` takes a subclass of the wanted type (fitting.py). A project's
  // kind of release is offered as B answers it; a Workflow exporting a release that B wouldn't start from
  // nothing at hand, as it needs a corpus, is not.
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const listing = { version: "content@c0ffee1", workflows: [
    listed("module-release@1", "Release a module", MODULE_RELEASE),
    listed("corpus-release@1", "Release a corpus", processTerm("Release"), [{ label: "Corpus", accepts: [{ type: processTerm("Corpus") }], required: true }]),
  ] };
  const prepared: ApiSchema<"PreparationBody"> = { version: listing.version, workflows: [
    { reference: "module-release@1", name: "Release a module", description: "", library: null, ready: true, disabled_reasons: [], inputs: [], steps: [], asked: [], form_schema: {} },
  ] };
  const asked: unknown[] = [];
  vi.stubGlobal("fetch", vi.fn((url: string, init?: RequestInit) => {
    if (!url.endsWith("/content/prepare")) return Promise.resolve(Response.json(listing));
    asked.push(typeof init?.body === "string" ? JSON.parse(init.body) as unknown : null);
    return Promise.resolve(Response.json(prepared));
  }));
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    const intent = { kind: "release", projectId: "fictional-project", returnTo: null } as const;
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(ReleasePreparation, { intent, requestKey: "request-1", onStarted: () => undefined })));
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(container.textContent).toContain("Release a module");
    expect(container.textContent).not.toContain("Release a corpus");
    expect(asked).toEqual([{ version: "c0ffee1", wanted_output: { type: processTerm("Release") } }]);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    vi.unstubAllGlobals();
  }
});
