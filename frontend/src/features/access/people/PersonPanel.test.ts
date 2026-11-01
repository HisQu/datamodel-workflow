// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { readPersonPanel } from "../../../api/access/accessApi";
import type { AccessList, PersonPanel as Panel } from "../../../api/access/accessModel";
import i18n from "../../../i18n";
import PersonPanel from "./PersonPanel";

vi.mock("../../../api/access/accessApi", () => ({ readPersonPanel: vi.fn() }));
vi.mock("../../../ui/avatars/avatarVersions", () => ({ useAvatarVersion: () => null }));

const LIST: AccessList = {
  projectId: "fictional-project", revision: 1, groups: [], people: [], includableGroupIds: [], givable: new Set(), itemKinds: [],
  namedGroups: new Map(), namedPeople: new Map(),
};
const panel = (managers: Panel["managers"]): Panel => ({
  person: { userId: "fictional-clara", displayName: "Clara Muster", email: "clara.muster@example.org", active: true },
  lines: [], managers, namedGroups: new Map(),
});

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
});

const show = (managers: Panel["managers"]) =>
  act(async () => {
    vi.mocked(readPersonPanel).mockResolvedValue(panel(managers));
    root.render(createElement(PersonPanel, { key: managers.length, projectId: "fictional-project", userId: "fictional-clara", list: LIST, onClose: vi.fn() }));
    await Promise.resolve();
    await Promise.resolve();
  });

// Spec: Sol critique C12 (21923ae51, PersonPanelBody.managers): the panel names the people who may
// change this person's access, not their groups; Administrators where it names nobody.
it("names the people who may change this person's access", async () => {
  await show(["Ada Fiktiva", "Bruno Beispiel"]);
  expect(container.textContent).toContain("Ada Fiktiva and Bruno Beispiel can change this access.");

  await show([]);
  expect(container.textContent).toContain(i18n.t("access.panel.managedByAdministrators"));
});
