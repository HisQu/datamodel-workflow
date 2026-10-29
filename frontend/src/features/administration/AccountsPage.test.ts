// @vitest-environment happy-dom
// Spec: Johannes, 29 Oct: Administration > Accounts lists every existing account below
// invitations and pending accounts, sorted by name, with email, status and account role.
// History authors must not appear able to sign in; the list offers no account actions.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ApiSchema } from "../../api/apiSchema";
import i18n from "../../i18n";
import AccountsPage from "./AccountsPage";

const registration: ApiSchema<"UserBody"> = { id: "fictional-d", display_name: "Dan", email: "dan@example.org", state: "pending_approval", account_role: "member", invited: false, created_at: "2026-10-29T08:00:00Z" };
const accounts: ApiSchema<"UserBody">[] = [
  { id: "fictional-z", display_name: "Zoe", email: "zoe@example.org", state: "active", account_role: "administrator", invited: false, created_at: "2026-10-29T08:00:00Z" },
  { id: "fictional-b", display_name: "Ben", email: "ben@example.org", state: "disabled", account_role: "member", invited: false, created_at: "2026-10-29T08:00:00Z" },
  { id: "fictional-a", display_name: "Ada", email: "ada@example.org", state: "pending_verification", account_role: "member", invited: true, created_at: "2026-10-29T08:00:00Z" },
  { id: "fictional-e", display_name: "Eva", email: "eva@example.org", state: "pending_verification", account_role: "member", invited: false, created_at: "2026-10-29T08:00:00Z" },
  registration,
  { id: "fictional-c", display_name: "Clara", email: "clara@example.org", state: "rejected", account_role: "member", invited: false, created_at: "2026-10-29T08:00:00Z" },
];

let container: HTMLDivElement;
let root: Root;
let listed: ApiSchema<"UserBody">[];
let pending: ApiSchema<"UserBody">[];
let failed: boolean;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  listed = [...accounts];
  pending = [];
  failed = false;
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    await Promise.resolve();
    const path = new URL(url, "https://dmw.example").pathname;
    if (path.endsWith("/accounts/registration")) return Response.json({ self_registration: "with_approval", email_delivery: false });
    if (path.endsWith("/accounts/users/pending")) return Response.json(pending);
    if (path.endsWith("/accounts/users/fictional-d/approve")) {
      const approved = { ...registration, state: "active" as const };
      listed = listed.map((account) => account.id === approved.id ? approved : account);
      pending = [];
      return Response.json(approved);
    }
    if (path.endsWith("/accounts/users")) {
      if (failed) throw new TypeError("Fictional network failure");
      return Response.json(listed);
    }
    throw new Error(`Unexpected test request: ${path}`);
  }));
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  container.remove();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const render = async () => { await act(async () => { root.render(createElement(AccountsPage)); await Promise.resolve(); }); };
const accountSection = () => {
  const section = [...container.querySelectorAll("section")].find((section) =>
    section.querySelector("h3")?.textContent === i18n.t("administration.accounts.title"),
  );
  if (!section) throw new Error("All accounts section missing");
  return section;
};

it.each([
  { language: "en", states: ["History only", "Disabled", "Rejected", "Pending approval", "Email not confirmed", "Active"], roles: ["Member", "Administrator"] },
  { language: "de", states: ["Nur Historie", "Deaktiviert", "Abgelehnt", "Ausstehende Freigabe", "E-Mail nicht bestätigt", "Aktiv"], roles: ["Mitglied", "Administration"] },
])("shows all accounts read-only in name order, with $language statuses and roles", async ({ language, states, roles }) => {
  await i18n.changeLanguage(language);
  await render();
  const section = accountSection();
  expect(section).toBeDefined();
  const rows = [...section.querySelectorAll("li")];
  expect(rows.map((row) => row.querySelector("p")?.textContent)).toEqual(["Ada", "Ben", "Clara", "Dan", "Eva", "Zoe"]);
  for (const [index, name] of ["ada", "ben", "clara", "dan", "eva", "zoe"].entries()) {
    expect(rows[index]?.textContent).toContain(`${name}@example.org`);
    expect(rows[index]?.textContent).toContain(states[index]);
    expect(rows[index]?.textContent).toContain(index === 5 ? roles[1] : roles[0]);
  }
  expect(section.querySelectorAll("button, input, select, a")).toHaveLength(0);
  expect(container.textContent).not.toContain("fictional-");
  expect(container.lastElementChild?.lastElementChild).toBe(section);
});

it("says when no accounts exist", async () => {
  listed = [];
  await render();
  expect(accountSection().textContent).toContain("No accounts.");
  expect(accountSection().querySelector("ul")).toBeNull();
});

it("offers retry after a failed load without hiding invitations or pending accounts", async () => {
  failed = true;
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  await render();
  expect(container.querySelector("form")).not.toBeNull();
  expect(container.textContent).toContain("Pending accounts");
  const retry = accountSection().querySelector("button");
  expect(retry).not.toBeNull();
  failed = false;
  await act(async () => { retry?.click(); await Promise.resolve(); });
  expect(accountSection().querySelectorAll("li")).toHaveLength(6);
});

it("updates the account status after approving a pending registration", async () => {
  pending = [registration];
  await render();
  const approve = [...container.querySelectorAll("button")].find((button) => button.textContent === "Approve");
  expect(approve).toBeDefined();
  await act(async () => { approve?.click(); await Promise.resolve(); });
  const dan = [...accountSection().querySelectorAll("li")].find((row) => row.textContent.includes("dan@example.org"));
  expect(dan?.textContent).toContain("Active");
  expect(container.textContent).toContain("No registration is waiting.");
});

// Spec: S1, round 1: both sections share account identity and status; registration
// details and Approve/Reject belong only to the pending-registration caller.
it("shows consistent identity in both lists and keeps registration decisions with pending accounts", async () => {
  pending = [registration];
  await render();
  const pendingRow = container.querySelector("ul > li");
  const directoryRow = [...accountSection().querySelectorAll("li")].find((row) => row.textContent.includes("dan@example.org"));
  for (const row of [pendingRow, directoryRow]) {
    expect(row?.textContent).toContain("Dan");
    expect(row?.textContent).toContain("dan@example.org");
    expect(row?.textContent).toContain("Pending approval");
    expect(row?.textContent).toContain("Member");
  }
  expect(pendingRow?.textContent).toContain("registered");
  expect([...pendingRow?.querySelectorAll("button") ?? []].map((button) => button.textContent)).toEqual(["Approve", "Reject"]);
  expect(directoryRow?.textContent).not.toContain("registered");
  expect(directoryRow?.querySelectorAll("button")).toHaveLength(0);
});
