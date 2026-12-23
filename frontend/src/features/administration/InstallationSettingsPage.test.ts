// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { readAccessList, readStarterGroups } from "../../api/access/accessApi";
import {
  changeInstallationSettings,
  readInstallationCapacity,
  readInstallationSettings,
  type InstallationSettingsRecord,
} from "../../api/settingsApi";
import i18n from "../../i18n";
import InstallationSettingsPage from "./InstallationSettingsPage";

vi.mock("../../api/settingsApi", async (original) => ({
  ...(await original()),
  readInstallationSettings: vi.fn(),
  changeInstallationSettings: vi.fn(),
  readInstallationCapacity: vi.fn(),
}));
vi.mock("../../api/access/accessApi", () => ({ readAccessList: vi.fn(), readStarterGroups: vi.fn() }));
vi.mock("../../api/projectsApi", async (original) => ({
  ...(await original()),
  listProjects: vi.fn(() => Promise.resolve([])),
}));
vi.mock("../../api/connectorsApi", async (original) => ({
  ...(await original()),
  listConnectors: vi.fn(() => Promise.resolve([])),
}));

const RECORD: InstallationSettingsRecord = {
  at: "2026-11-01T08:00:00Z",
  actor: null,
  reason: "",
  changed: [],
  settings: {
    memberProjectLimit: null,
    accountLimit: 200,
    creatorCurates: true,
    deletedProjectRestoreDays: 30,
    newAccountGroups: [],
    accessRequests: true,
    reasoningLevels: { codex: "xhigh" },
    newProjects: {
      mergeRules: {},
      personalSkillsInSharedThreads: false,
      publishToResearchSpace: false,
      pinningProjects: null,
      installationMergesSystemChanges: true,
      newMemberGroup: null,
      largeBatchPilotAbove: null,
    },
  },
};

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.mocked(readInstallationSettings).mockResolvedValue([RECORD]);
  vi.mocked(changeInstallationSettings).mockResolvedValue([RECORD]);
  vi.mocked(readInstallationCapacity).mockResolvedValue({
    accounts: 37,
    accountLimit: 200,
    freeDiskBytes: 3 * 2 ** 30,
    minimumFreeDiskBytes: 4 * 2 ** 30,
    registrationClosedBecause: "storage_low",
  });
  vi.mocked(readAccessList).mockResolvedValue({
    projectId: null,
    revision: 1,
    groups: [],
    people: [],
    includableGroupIds: [],
    givable: new Set(),
    itemKinds: ["artifact"],
    namedGroups: new Map(),
    namedPeople: new Map(),
  });
  vi.mocked(readStarterGroups).mockResolvedValue([
    {
      system: "project_administrators",
      grants: [
        { permission: "view", itemKind: null },
        { permission: "manage_people", itemKind: null },
      ],
    },
    { system: "curators", grants: [{ permission: "curate", itemKind: "artifact" }] },
    {
      system: "contributors",
      grants: [
        { permission: "view", itemKind: null },
        { permission: "propose", itemKind: null },
      ],
    },
    { system: "readers", grants: [{ permission: "view", itemKind: null }] },
  ]);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(InstallationSettingsPage)));
    for (let tick = 0; tick < 4; tick += 1) await Promise.resolve();
  });
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
  vi.clearAllMocks();
});

const labelled = (text: string) =>
  [...container.querySelectorAll("label")].find((label) => label.textContent === text)?.querySelector("input");

// Spec: GS-5 and Sol critique C8 narrowed: what new projects start with is the server's four
// starter groups and what each allows, read-only, with no copy in the web.
it("shows the groups new projects start with and what each allows, as the server says them", () => {
  const starter = [...container.querySelectorAll("ul > li")].map((item) => item.textContent);
  expect(starter).toEqual([
    "AdministratorsViewManage",
    "CuratorsCurate every kind",
    "ContributorsViewPropose",
    "ReadersView",
  ]);
});

// Spec: GS-8 (one installation setting, on by default) and ST-1: switching asking for access off
// is a change with its reason.
it("switches asking for access off as a change with its reason", async () => {
  const asking = labelled(i18n.t("administration.installation.accessRequests"));
  expect(asking?.checked).toBe(true);
  await act(async () => {
    asking?.click();
    await Promise.resolve();
  });
  const reason = container.querySelector("textarea");
  await act(async () => {
    if (reason === null) return;
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(
      reason,
      "Fictional trial without requests",
    );
    reason.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
  await act(async () => {
    container.querySelector("form")?.requestSubmit();
    await Promise.resolve();
    await Promise.resolve();
  });

  expect(changeInstallationSettings).toHaveBeenCalledWith(
    expect.objectContaining({ accessRequests: false }),
    "Fictional trial without requests",
  );
});

// Spec: Johannes, 3 Nov 16:51 (installation defaults as settings an administrator changes): an
// agent already set shows even when no PC of the administrator reports it, and "Default" takes
// it off, so the agent's own level applies.
it("sets an agent's reasoning level back to the agent's own", async () => {
  const codex = [...container.querySelectorAll("select")].find((select) =>
    [...select.options].some((option) => option.value === "xhigh"),
  );
  expect(codex?.value).toBe("xhigh");
  await act(async () => {
    if (codex === undefined) return;
    codex.value = "";
    codex.dispatchEvent(new Event("change", { bubbles: true }));
    await Promise.resolve();
  });
  const reason = container.querySelector("textarea");
  await act(async () => {
    if (reason === null) return;
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(
      reason,
      "Fictional: the agent decides",
    );
    reason.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
  await act(async () => {
    container.querySelector("form")?.requestSubmit();
    await Promise.resolve();
    await Promise.resolve();
  });

  expect(changeInstallationSettings).toHaveBeenCalledWith(
    expect.objectContaining({ reasoningLevels: {} }),
    "Fictional: the agent decides",
  );
});

// Spec: the package contract of open-installation-guards (Johannes, 15 Dec: "if we hit 200 users
// or the file system is low we can have fail safes"): the administrator sees both fail-safes
// where the installation's settings are, and why sign-ups are closed.
it("shows the accounts against their limit, the free disk space, and why sign-ups are closed", () => {
  const text = container.textContent;
  expect(text).toContain("Accounts: 37 of 200");
  expect(text).toContain("Free disk space: 3\u00a0GiB (keeps 4\u00a0GiB free)");
  expect(text).toContain(i18n.t("administration.installation.capacity.closed.storage_low"));
});

// Spec: the same contract: the account limit is an installation setting an administrator
// changes with a reason; empty means no limit.
it("clears the account limit as a change with its reason", async () => {
  const label = [...container.querySelectorAll("label")].find((each) =>
    each.textContent.startsWith(i18n.t("administration.installation.accountLimit")),
  );
  const limit = label === undefined ? null : container.querySelector<HTMLInputElement>(`[id="${label.htmlFor}"]`);
  expect(limit?.value).toBe("200");
  await act(async () => {
    if (limit === null) return;
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(limit, "");
    limit.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
  const reason = container.querySelector("textarea");
  await act(async () => {
    if (reason === null) return;
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(
      reason,
      "Fictional: a larger server",
    );
    reason.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
  await act(async () => {
    container.querySelector("form")?.requestSubmit();
    await Promise.resolve();
    await Promise.resolve();
  });

  expect(changeInstallationSettings).toHaveBeenCalledWith(
    expect.objectContaining({ accountLimit: null }),
    "Fictional: a larger server",
  );
});
