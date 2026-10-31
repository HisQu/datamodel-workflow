// @vitest-environment happy-dom
// Spec: Johannes, 29 Oct: Administration > Accounts lists every existing account below
// invitations and pending accounts, sorted by name, with email, status and account role;
// history authors must not appear able to sign in. 30 Oct (F133): administrators set people's
// groups there, see what each pending account waits for and who invited it, and approve only
// where the approval is theirs; open invitations say what they give and can be revoked.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ApiSchema } from "../../api/apiSchema";
import i18n from "../../i18n";
import AccountsPage from "./AccountsPage";

type User = ApiSchema<"UserBody">;
type Pending = ApiSchema<"PendingAccountBody">;
type Offer = ApiSchema<"InvitationOfferBody">;

const at = "2026-10-29T08:00:00Z";
const registration: User = { id: "fictional-d", display_name: "Dan", email: "dan@example.org", state: "pending_approval", account_role: "member", invited: false, created_at: at };
const accounts: User[] = [
  { id: "fictional-z", display_name: "Zoe", email: "zoe@example.org", state: "active", account_role: "administrator", invited: false, created_at: at },
  { id: "fictional-b", display_name: "Ben", email: "ben@example.org", state: "disabled", account_role: "member", invited: false, created_at: at },
  { id: "fictional-a", display_name: "Ada", email: "ada@example.org", state: "pending_verification", account_role: "member", invited: true, created_at: at },
  { id: "fictional-e", display_name: "Eva", email: "eva@example.org", state: "pending_verification", account_role: "member", invited: false, created_at: at },
  registration,
  { id: "fictional-c", display_name: "Clara", email: "clara@example.org", state: "rejected", account_role: "member", invited: false, created_at: at },
];
const historians = { group_id: "fictional-g", name: "Historians", project_id: null, parent_id: null, members: [{ user_id: "fictional-z", display_name: "Zoe" }] };
const offer = (overrides: Partial<Offer> = {}): Offer => ({
  id: "fictional-i", email: "gus@example.org", account_role: "member", membership: { project_id: "fictional-p", role: "reader" }, state: "pending",
  invited_by: "fictional-l", invited_at: at, expires_at: "2026-11-05T08:00:00Z", finished_at: null, group_ids: [], approves_account: false,
  invited_by_name: "Lena Leitung", project_name: "Fictional register", group_names: ["Reviewers"], needs_approval: true, ...overrides,
});

let container: HTMLDivElement;
let root: Root;
let listed: User[];
let pending: Pending[];
let invitations: Offer[];
let failed: boolean;
let requests: string[];

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  listed = [...accounts];
  pending = [];
  invitations = [];
  failed = false;
  requests = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    await Promise.resolve();
    const path = new URL(url, "https://dmw.example").pathname;
    requests.push(`${init?.method ?? "GET"} ${path}`);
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
    if (path.endsWith("/accounts/invitations/fictional-i/revoke")) {
      invitations = [];
      return Response.json(offer({ state: "revoked" }));
    }
    if (path.endsWith("/accounts/invitations")) return Response.json(invitations);
    if (path.endsWith("/accounts/groups/fictional-g/members")) return new Response(null, { status: 204 });
    if (path.endsWith("/accounts/groups")) return Response.json([historians]);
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
const sectionTitled = (title: string) => [...container.querySelectorAll("section")].find((section) => section.querySelector("h3")?.textContent === title);
const accountSection = () => {
  const section = sectionTitled(i18n.t("administration.accounts.title"));
  if (!section) throw new Error("All accounts section missing");
  return section;
};
const accountRows = () => [...accountSection().querySelectorAll("tbody tr")];

it.each([
  { language: "en", states: ["History only", "Disabled", "Rejected", "Pending approval", "Email not confirmed", "Active"], administrator: "Administrator" },
  { language: "de", states: ["Nur Historie", "Deaktiviert", "Abgelehnt", "Ausstehende Freigabe", "E-Mail nicht bestätigt", "Aktiv"], administrator: "Administration" },
])("shows all accounts in name order, with $language statuses, and no raw IDs", async ({ language, states, administrator }) => {
  await i18n.changeLanguage(language);
  await render();
  const rows = accountRows();
  expect(rows.map((row) => row.querySelector("p")?.textContent)).toEqual(["Ada", "Ben", "Clara", "Dan", "Eva", "Zoe"]);
  for (const [index, name] of ["ada", "ben", "clara", "dan", "eva", "zoe"].entries()) {
    expect(rows[index]?.textContent).toContain(`${name}@example.org`);
    expect(rows[index]?.textContent).toContain(states[index]);
  }
  expect(rows[5]?.textContent).toContain(administrator);
  expect(container.textContent).not.toContain("fictional-");
});

it("shows each account's groups, and only active accounts can be put into one", async () => {
  listed = listed.map((account) => account.id === "fictional-e" ? { ...account, state: "active" } : account);
  await render();
  const [ada, ben, , , eva, zoe] = accountRows();
  expect(zoe?.textContent).toContain("Historians");
  expect(zoe?.querySelector("select")).toBeNull();
  expect(ada?.querySelector("select, button")).toBeNull();
  expect(ben?.querySelector("select, button")).toBeNull();
  const select = eva?.querySelector("select");
  expect(select).not.toBeNull();
  await act(async () => {
    if (select) { select.value = "fictional-g"; select.dispatchEvent(new Event("change", { bubbles: true })); }
    await Promise.resolve();
  });
  expect(requests).toContain("POST /api/accounts/groups/fictional-g/members");
});

it("filters the accounts by name or email", async () => {
  await render();
  const filter = accountSection().querySelector("input[type=search]");
  await act(async () => {
    if (filter instanceof HTMLInputElement) {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(filter, "zoe@");
      filter.dispatchEvent(new Event("input", { bubbles: true }));
    }
    await Promise.resolve();
  });
  expect(accountRows().map((row) => row.querySelector("p")?.textContent)).toEqual(["Zoe"]);
});

it("offers retry after a failed load without hiding the invite button or pending accounts", async () => {
  failed = true;
  pending = [{ ...registration, waits_for: "approval", invitation: null }];
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  await render();
  expect(container.textContent).toContain("Invite someone to DMW");
  expect(container.textContent).toContain("Pending accounts");
  const retry = [...container.querySelectorAll("button")].find((button) => button.textContent === i18n.t("errors.retry"));
  expect(retry).toBeDefined();
  failed = false;
  await act(async () => { retry?.click(); await Promise.resolve(); });
  expect(accountRows()).toHaveLength(6);
});

it("approves where the approval is the administrator's, then the pending list goes", async () => {
  pending = [{ ...registration, waits_for: "approval", invitation: null }];
  await render();
  expect(sectionTitled("Pending accounts")?.textContent).toContain("Waits for your approval.");
  const approve = [...container.querySelectorAll("button")].find((button) => button.textContent === "Approve");
  await act(async () => { approve?.click(); await Promise.resolve(); });
  expect(accountRows().find((row) => row.textContent.includes("dan@example.org"))?.textContent).toContain("Active");
  expect(sectionTitled("Pending accounts")).toBeUndefined();
});

it("says what a pending account waits for and who invited it, without an approval that isn't due", async () => {
  pending = [{ ...registration, state: "pending_verification", waits_for: "confirm_email", invitation: offer({ email: "dan@example.org", approves_account: true, needs_approval: false, group_names: [] }) }];
  await render();
  const row = sectionTitled("Pending accounts")?.querySelector("li");
  expect(row?.textContent).toContain("Waits to confirm their email; then the account is active.");
  expect(row?.textContent).toContain("Invited by Lena Leitung · to Fictional register as reader");
  expect([...row?.querySelectorAll("button") ?? []].map((button) => button.textContent)).toEqual(["Reject"]);
});

it("says in all accounts what a pending account waits for, as the pending list does", async () => {
  const eva = accounts.find((account) => account.id === "fictional-e");
  if (eva === undefined) throw new Error("Eva missing");
  pending = [{ ...eva, waits_for: "approval", invitation: null }];
  await render();
  const row = accountRows().find((candidate) => candidate.textContent.includes("eva@example.org"));
  expect(row?.textContent).toContain("Pending approval");
  expect(row?.textContent).not.toContain("Email not confirmed");
});

it("lists open invitations with what they give, and revokes one", async () => {
  invitations = [
    offer(),
    offer({ id: "fictional-ina", email: "ina@example.org", account_role: "administrator", membership: null, group_names: [], needs_approval: false }),
    offer({ id: "fictional-used", email: "used@example.org", state: "accepted" }),
  ];
  await render();
  const section = sectionTitled("Open invitations");
  expect(section?.textContent).toContain("gus@example.org");
  expect(section?.textContent).toContain("Invited by Lena Leitung · to Fictional register as reader · joins Reviewers");
  expect(section?.textContent).toContain("needs an administrator's approval");
  expect(section?.textContent).toContain("Invited by Lena Leitung · with administrator rights");
  expect(section?.textContent).not.toContain("used@example.org");
  const revoke = [...(section?.querySelectorAll("button") ?? [])].find((button) => button.textContent === "Revoke");
  await act(async () => { revoke?.click(); await Promise.resolve(); });
  expect(requests).toContain("POST /api/accounts/invitations/fictional-i/revoke");
  expect(sectionTitled("Open invitations")).toBeUndefined();
});
