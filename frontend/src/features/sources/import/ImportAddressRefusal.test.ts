// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Decision } from "../../../api/access/decisions";
import i18n from "../../../i18n";
import { needText } from "../../../ui/feedback/refusalWords";
import ImportAddressRefusal from "./ImportAddressRefusal";

const fixture = vi.hoisted(() => ({ propose: null as unknown as Decision }));
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({ selectedProjectId: "project", selectedProject: { status: "loaded" } }),
  chosenProjectDecision: () => fixture.propose,
}));
vi.mock("./useImportPreparation", () => ({ useImportPreparation: () => null }));

async function shown(): Promise<string> {
  const host = document.createElement("div");
  await act(async () => {
    createRoot(host).render(createElement(MemoryRouter, null, createElement(ImportAddressRefusal)));
    await Promise.resolve();
  });
  return host.textContent;
}

// Spec: audit E4, contract 4: the import address where no import can start says why, as the server does.
describe("the import address where no import can start", () => {
  beforeEach(async () => {
    Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
    await i18n.changeLanguage("en");
  });

  it("tells a reader that importing needs Propose changes", async () => {
    fixture.propose = {
      refusal: "missing_permission",
      concern: "viewer",
      remedy: { needs: "propose", holders: [], deciders: [], canRequest: false },
      projectId: "project",
    };
    expect(await shown()).toContain(i18n.t("refusals.blocked.need", { permission: needText(i18n.t, "propose") }));
  });

  it("says DMW's own project is read-only", async () => {
    fixture.propose = { refusal: "dmw_core", concern: "state", remedy: null, projectId: "project" };
    expect(await shown()).toContain(i18n.t("refusals.dmw_core"));
  });
});
