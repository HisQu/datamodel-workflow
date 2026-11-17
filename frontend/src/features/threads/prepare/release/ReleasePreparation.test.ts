// @vitest-environment happy-dom
import { withWorkspace } from "../../../../shell/workspace/workspaceTestFixture";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import type { Decision } from "../../../../api/access/decisions";
import type { ApiSchema } from "../../../../api/apiSchema";
import { processTerm } from "../../../../api/content/processTerms";
import ReleasePreparation from "./ReleasePreparation";

const fixture = vi.hoisted((): { releasing: Decision } => ({ releasing: { refusal: null, concern: null, remedy: null, projectId: "fictional-project" } }));
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }) }));
vi.mock("../../../../projects/projectContext", () => ({ useProjects: () => ({}) }));
vi.mock("../../../knowledgeData/releases/releasePermission", async (original) => ({ ...await original(), releaseDecision: () => fixture.releasing }));

const MODULE_RELEASE = "https://example.org/fictional/process#ModuleRelease";
/** A listed Workflow exporting one data type, in the shape `GET …/content/workflows` sends. */
const listed = (reference: string, name: string, gives: string, inputs: readonly unknown[] = []) => ({
  reference, name, description: "", step_count: 2, reads_source_version: false, runs_in_project: true, abstract: false, inputs,
  outputs: [{ name: "release", produces: [{ type: gives }] }], purpose: null, kind_class: processTerm("Workflow"), search_text: name,
});

it("offers the Workflows module B would start that give a release or a kind of one, and no other (SOT-03b)", async () => {
  // Spec: SOT-03, B owns the fit; its `gives` takes a subclass of the wanted type (fitting.py). A project's
  // kind of release is offered as B answers it; a Workflow exporting a release that B wouldn't start from
  // nothing at hand, as it needs a corpus, is not.
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const listing = { version: "content@c0ffee1", workflows: [
    listed("module-release@1", "Release a module", MODULE_RELEASE),
    listed("corpus-release@1", "Release a corpus", processTerm("Release"), [{ name: "corpus", destination: "release.corpus", label: "Corpus", accepts: [{ type: processTerm("Corpus") }], required: true }]),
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
      root.render(withWorkspace(createElement(MemoryRouter, null, createElement(ReleasePreparation, { intent, requestKey: "request-1", onStarted: () => undefined }))));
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

it("tells someone who may not release what is missing, and asks for no Workflows (GS-8)", async () => {
  // Spec: accounts.md GS-8 and redesign R3-5: a refusal names what is missing and who can add it,
  // with BlockedState, the one component for it; nothing is loaded for a start that can't happen.
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  fixture.releasing = { refusal: "missing_permission", concern: "viewer", remedy: { needs: "release", holders: [{ name: "Administrators", system: "project_administrators" }], deciders: ["Ada Fiktiva"], canRequest: false }, projectId: "fictional-project" };
  const fetched = vi.fn(() => Promise.resolve(Response.json({})));
  vi.stubGlobal("fetch", fetched);
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    const intent = { kind: "release", projectId: "fictional-project", returnTo: null } as const;
    await act(async () => {
      root.render(withWorkspace(createElement(MemoryRouter, null, createElement(ReleasePreparation, { intent, requestKey: "request-1", onStarted: () => undefined }))));
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(container.textContent).toContain("refusals.blocked.need");
    expect(fetched).not.toHaveBeenCalled();
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    vi.unstubAllGlobals();
  }
});

it("says a project without content has nothing to release, in its own words, not as a missing record", async () => {
  // Spec: the release walk of 16 Nov: in a project with no content yet, "New data release…" opened the
  // general "Not found" with a raw reference, as `GET …/content/workflows` answers that the project has
  // no content. The preparation says what is missing instead, and offers no Start.
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  fixture.releasing = { refusal: null, concern: null, remedy: null, projectId: "fictional-project" };
  const noContent = { status: 404, code: "resource_not_found", detail: "The project has no content yet.", details: { resource_kind: "project_content", project_id: "fictional-project" } };
  vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(Response.json(noContent, { status: 404, headers: { "Content-Type": "application/problem+json" } }))));
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    const intent = { kind: "release", projectId: "fictional-project", returnTo: null } as const;
    await act(async () => {
      root.render(withWorkspace(createElement(MemoryRouter, null, createElement(ReleasePreparation, { intent, requestKey: "request-1", onStarted: () => undefined }))));
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(container.textContent).toContain("threads.prepare.release.noContentTitle");
    expect(container.textContent).not.toContain("errors.");
    expect(container.textContent).not.toContain("fictional-project");
    expect(container.textContent).not.toContain("threads.prepare.run.start");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    vi.unstubAllGlobals();
  }
});
