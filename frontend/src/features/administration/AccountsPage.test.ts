// @vitest-environment happy-dom
// Spec: Johannes, 29 Oct: Administration > Accounts lists every existing account below
// invitations and pending accounts, sorted by name, with email, status and account role;
// history authors must not appear able to sign in. 30 Oct (F133): administrators set people's
// groups there, see what each pending account waits for and who invited it, and approve only
// where the approval is theirs; open invitations say what they give and can be revoked.
// Sol critique C9 (slice 2): all of it is one table, with status filters and each row's actions;
// accounts waiting for approval come first.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ApiSchema } from "../../api/apiSchema";
import i18n from "../../i18n";
import { UiErrorException } from "../../errors/uiError";
import type { AccessChanges } from "../access";
import AccountsPage from "./AccountsPage";

// The viewer is Zoe, an administrator (`manage_accounts`, which the page itself needs).
vi.mock("../../session/sessionContext", () => ({
  useSession: () => ({ session: { status: "signedIn", session: { account: { userId: "fictional-z", displayName: "Zoe" } } } }),
}));

// The dialog has its own spec; here it is a button that runs one change through the page, as adding does.
let undoRefused: Promise<void>;
interface StandInProps { person: { name: string }; changes: AccessChanges; open: boolean; onClose: () => void }
vi.mock("./accounts/AddToProject", () => ({
  default: ({ person, changes, open, onClose }: StandInProps) => {
    if (!open) return changes.feedback;
    const plain = { needsReason: false, reasonTitle: "" };
    const inverse = { ...plain, done: "Taken back.", apply: () => undoRefused, inverse: null };
    const apply = () => { onClose(); return Promise.resolve(); };
    const onClick = () => { changes.run({ ...plain, done: `${person.name} added.`, apply, inverse }); };
    const button = createElement("button", { onClick }, `Stand-in for ${person.name}`);
    return createElement("div", null, changes.feedback, button);
  },
}));

type User = ApiSchema<"AccountBody">;
type Pending = ApiSchema<"PendingAccountBody">;
type Offer = ApiSchema<"ListedInvitationBody">;

const at = "2026-10-29T08:00:00Z";
const account = (id: string, display_name: string, state: User["state"], overrides: Partial<User> = {}): User => ({
  id, display_name, email: `${display_name.toLowerCase()}@example.org`, state, account_role: "member", invited: false, created_at: at, waits_for: null, ...overrides,
});
const registration = account("fictional-d", "Dan", "pending_approval", { waits_for: "approval" });
const accounts: User[] = [
  account("fictional-z", "Zoe", "active", { account_role: "administrator" }),
  account("fictional-b", "Ben", "disabled"),
  account("fictional-a", "Ada", "pending_verification", { invited: true }),
  account("fictional-e", "Eva", "pending_verification", { waits_for: "confirm_email" }),
  registration,
  account("fictional-c", "Clara", "rejected"),
];
const historians: ApiSchema<"ListedGroupBody"> = {
  group_id: "fictional-g", name: "Historians", project_id: null, parent_id: null, system: null, grants: [], overrides: [], effective: [], fixed: [],
  member_ids: ["fictional-z"], people_ids: ["fictional-z"], manageable: true, members_manageable: true, removable_member_ids: ["fictional-z"],
};
const installationGroups: ApiSchema<"AccessListBody"> = {
  project_id: null, revision: 1, groups: [historians], people: [], includable_group_ids: [], givable: [], item_kinds: [],
  named_groups: [{ group_id: "fictional-g", name: "Historians", project_id: null, parent_id: null }], named_people: [],
};
const offer = (overrides: Partial<Offer> = {}): Offer => ({
  id: "fictional-i", email: "gus@example.org", account_role: "member", membership: { project_id: "fictional-p", role: "reader" }, state: "pending",
  invited_by: "fictional-l", invited_at: at, expires_at: "2026-11-05T08:00:00Z", finished_at: null, group_ids: [],
  // One made before groups carried them: the server names its role's starter group first (54e48bc01).
  invited_by_name: "Lena Leitung", project_name: "Fictional register", group_names: ["Readers", "Reviewers"], revocable: true, ...overrides,
});

let container: HTMLDivElement;
let root: Root;
let listed: User[];
let pending: Pending[];
let invitations: Offer[];
let failed: boolean;
/** The server refuses state changes: the account's highest group isn't below the viewer's (GS-3). */
let outranked: boolean;
let requests: string[];
let sent: unknown[];

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  listed = [...accounts];
  pending = [];
  invitations = [];
  failed = false;
  outranked = false;
  requests = [];
  sent = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    await Promise.resolve();
    const path = new URL(url, "https://dmw.example").pathname;
    requests.push(`${init?.method ?? "GET"} ${path}`);
    if (path.endsWith("/accounts/users/pending")) return Response.json(pending);
    if (path.endsWith("/accounts/users/fictional-d/approve")) {
      const approved = { ...registration, state: "active" as const, waits_for: null };
      listed = listed.map((account) => account.id === approved.id ? approved : account);
      pending = [];
      return Response.json(approved);
    }
    const stateChange = /\/accounts\/users\/([^/]+)\/(disable|enable)$/.exec(path);
    if (stateChange !== null && init?.method === "POST" && outranked) {
      const problem = { type: "about:blank", title: "Forbidden", status: 403, detail: "Only groups and people below your highest group can be managed.", instance: path, code: "permission_denied", request_id: "fictional-request", details: { action: "manage_members", reason: "rank" } };
      return new Response(JSON.stringify(problem), { status: 403, headers: { "Content-Type": "application/problem+json" } });
    }
    if (stateChange !== null && init?.method === "POST") {
      const state = stateChange[2] === "disable" ? "disabled" as const : "active" as const;
      listed = listed.map((candidate) => candidate.id === stateChange[1] ? { ...candidate, state } : candidate);
      return Response.json(listed.find((candidate) => candidate.id === stateChange[1]));
    }
    if (path.endsWith("/accounts/users")) {
      if (failed) throw new TypeError("Fictional network failure");
      return Response.json(listed);
    }
    if (path.endsWith("/accounts/invitations/fictional-i/revoke")) {
      invitations = [];
      return Response.json(offer({ state: "revoked" }));
    }
    if (path.endsWith("/accounts/access-requests/to-decide")) return Response.json([]);
    if (path.endsWith("/accounts/invitations/groups")) return Response.json([{ group_id: "fictional-g", name: "Historians", project_id: null, parent_id: null }]);
    if (path.endsWith("/accounts/invitations") && init?.method === "POST") {
      const body = JSON.parse(typeof init.body === "string" ? init.body : "{}") as { email: string };
      sent.push(body);
      const invitation = { ...offer({ email: body.email }), membership: null };
      return Response.json({ invitation, acceptance_token: "fictional-token" }, { status: 201 });
    }
    if (path.endsWith("/accounts/invitations")) return Response.json(invitations);
    if (path.endsWith("/accounts/groups/fictional-g/members")) return new Response(null, { status: 204 });
    if (path.endsWith("/accounts/groups")) return Response.json(installationGroups);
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
/** The table's rows: an account's first cell names it in a paragraph; an invitation's is its address. */
const tableRows = () => [...container.querySelectorAll("tbody tr")];
const accountRows = () => tableRows().filter((row) => row.querySelector("td:first-child p") !== null);
const invitationRows = () => tableRows().filter((row) => row.querySelector("td:first-child p") === null);
const button = (name: string, within: ParentNode = container) => [...within.querySelectorAll("button")].find((candidate) => candidate.textContent === name);
const showOnly = (filter: string) => act(async () => { button(filter)?.click(); await Promise.resolve(); });

it.each([
  { language: "en", states: ["Pending approval", "History only", "Disabled", "Rejected", "Email not confirmed", "Active"], administrator: "Administrator" },
  { language: "de", states: ["Ausstehende Freigabe", "Nur Historie", "Deaktiviert", "Abgelehnt", "E-Mail nicht bestätigt", "Aktiv"], administrator: "Administration" },
])("shows all accounts, waiting ones first, then by name, with $language statuses, and no raw IDs", async ({ language, states, administrator }) => {
  await i18n.changeLanguage(language);
  await render();
  const rows = accountRows();
  expect(rows.map((row) => row.querySelector("p")?.textContent)).toEqual(["Dan", "Ada", "Ben", "Clara", "Eva", "Zoe"]);
  for (const [index, name] of ["dan", "ada", "ben", "clara", "eva", "zoe"].entries()) {
    expect(rows[index]?.textContent).toContain(`${name}@example.org`);
    expect(rows[index]?.textContent).toContain(states[index]);
  }
  expect(rows[5]?.textContent).toContain(administrator);
  expect(container.textContent).not.toContain("fictional-");
});

it("filters by status, each filter with its count", async () => {
  invitations = [offer()];
  await render();
  expect(button("All 7")).toBeDefined();
  await showOnly("Waiting for approval 1");
  expect(accountRows().map((row) => row.querySelector("p")?.textContent)).toEqual(["Dan"]);
  expect(invitationRows()).toHaveLength(0);
  await showOnly("Invited 1");
  expect(accountRows()).toHaveLength(0);
  expect(invitationRows().map((row) => row.querySelector("td")?.textContent)).toEqual(["gus@example.org"]);
  await showOnly("Disabled 1");
  expect(accountRows().map((row) => row.querySelector("p")?.textContent)).toEqual(["Ben"]);
});

it("shows each account's groups, and only active accounts can be put into one", async () => {
  listed = listed.map((account) => account.id === "fictional-e" ? { ...account, state: "active" } : account);
  await render();
  const [, ada, ben, , eva, zoe] = accountRows();
  expect(zoe?.textContent).toContain("Historians");
  expect(zoe?.querySelector("select")).toBeNull();
  expect(ada?.querySelector("select, button")).toBeNull();
  // A disabled account's row offers Enable (4 Nov), and still nothing in its groups.
  expect(ben?.querySelector("td:nth-child(3)")?.querySelector("select, button")).toBeNull();
  const select = eva?.querySelector("select");
  expect(select).not.toBeNull();
  await act(async () => {
    if (select) { select.value = "fictional-g"; select.dispatchEvent(new Event("change", { bubbles: true })); }
    await Promise.resolve();
  });
  expect(requests).toContain("POST /api/accounts/groups/fictional-g/members");
});

// Spec: putting someone into Administrators makes them an administrator (GS-1); the server
// changes the account, so the table reads the accounts again, not only the groups (Sol round 4, R6).
it("shows the account as the server has it after a group change", async () => {
  listed = listed.map((account) => account.id === "fictional-e" ? { ...account, state: "active" } : account);
  await render();
  const select = accountRows()[4]?.querySelector("select");
  listed = listed.map((account) => account.id === "fictional-e" ? { ...account, account_role: "administrator" } : account);
  await act(async () => {
    if (select) { select.value = "fictional-g"; select.dispatchEvent(new Event("change", { bubbles: true })); }
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); await Promise.resolve(); });
  expect(accountRows()[4]?.textContent).toContain(i18n.t("profile.accountRoles.administrator"));
});

it("filters the accounts by name or email", async () => {
  await render();
  const filter = container.querySelector("input[type=search]");
  await act(async () => {
    if (filter instanceof HTMLInputElement) {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(filter, "zoe@");
      filter.dispatchEvent(new Event("input", { bubbles: true }));
    }
    await Promise.resolve();
  });
  expect(accountRows().map((row) => row.querySelector("p")?.textContent)).toEqual(["Zoe"]);
});

it("offers retry after a failed load without hiding the invite button", async () => {
  failed = true;
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  await render();
  expect(container.textContent).toContain("Invite people");
  const retry = button(i18n.t("errors.retry"));
  expect(retry).toBeDefined();
  failed = false;
  await act(async () => { retry?.click(); await Promise.resolve(); });
  expect(accountRows()).toHaveLength(6);
});

it("approves in the account's row where the approval is the administrator's", async () => {
  pending = [{ ...registration, waits_for: "approval", invitation: null }];
  await render();
  const dan = () => accountRows().find((row) => row.textContent.includes("dan@example.org"));
  expect(dan()?.textContent).toContain("Pending approval");
  await act(async () => { button("Approve", dan())?.click(); await Promise.resolve(); });
  await act(async () => { await Promise.resolve(); await Promise.resolve(); });
  expect(dan()?.textContent).toContain("Active");
  expect(button("Approve")).toBeUndefined();
});

// Spec: Johannes, 4 Nov, on administering accounts as the platform's head administrator
// (docs/sources, recorded in 96a41cfa4), through DMW's orchestrator: an active account's row
// offers Disable, asked first, naming the person, since their sessions end; a disabled one's
// offers Enable; each calls its route, and the row shows the account as the server answers.
it("disables an account after asking, naming the person, and enables it again", async () => {
  listed = listed.map((candidate) => candidate.id === "fictional-e" ? { ...candidate, state: "active" } : candidate);
  await render();
  const eva = () => accountRows().find((row) => row.textContent.includes("eva@example.org"));
  const settle = () => act(async () => { await Promise.resolve(); await Promise.resolve(); });

  await act(async () => { button(i18n.t("administration.accounts.disable"), eva())?.click(); await Promise.resolve(); });
  expect(requests).not.toContain("POST /api/accounts/users/fictional-e/disable");
  const dialog = document.querySelector("[role=dialog]");
  expect(dialog?.textContent).toContain(i18n.t("administration.accounts.disableTitle", { name: "Eva" }));
  await act(async () => { button(i18n.t("administration.accounts.disable"), dialog ?? document)?.click(); await Promise.resolve(); });
  await settle();
  expect(requests).toContain("POST /api/accounts/users/fictional-e/disable");
  expect(eva()?.textContent).toContain(i18n.t("administration.accounts.states.disabled"));

  await act(async () => { button(i18n.t("administration.accounts.enable"), eva())?.click(); await Promise.resolve(); });
  await settle();
  expect(requests).toContain("POST /api/accounts/users/fictional-e/enable");
  expect(eva()?.textContent).toContain(i18n.t("administration.accounts.states.active"));
});

// Spec: an account manager manages only people below their highest group (GS-3); the server refuses
// the rest with `reason: "rank"`, and the refusal says so instead of a project's advice (Sol r3 B1).
it("says why when the server refuses to disable someone who ranks at or above the viewer", async () => {
  listed = listed.map((candidate) => candidate.id === "fictional-e" ? { ...candidate, state: "active" } : candidate);
  outranked = true;
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  await render();
  const eva = () => accountRows().find((row) => row.textContent.includes("eva@example.org"));

  await act(async () => { button(i18n.t("administration.accounts.disable"), eva())?.click(); await Promise.resolve(); });
  const dialog = document.querySelector("[role=dialog]");
  await act(async () => { button(i18n.t("administration.accounts.disable"), dialog ?? document)?.click(); await Promise.resolve(); });
  await act(async () => { await Promise.resolve(); await Promise.resolve(); });

  expect(document.querySelector("[role=dialog]")?.textContent).toContain(i18n.t("errors.problem.permission_denied.reasons.rank.title"));
  expect(document.body.textContent).not.toContain(i18n.t("errors.problem.permission_denied.message"));
  expect(eva()?.textContent).toContain(i18n.t("administration.accounts.states.active"));
});

it("offers no Disable on the viewer's own account, and Enable only on a disabled one", async () => {
  await render();
  const row = (email: string) => accountRows().find((candidate) => candidate.textContent.includes(email));

  expect(button(i18n.t("administration.accounts.disable"), row("zoe@example.org"))).toBeUndefined();
  expect(button(i18n.t("administration.accounts.enable"), row("ben@example.org"))).toBeDefined();
  expect(button(i18n.t("administration.accounts.enable"), row("eva@example.org"))).toBeUndefined();
});

it("says in a waiting account's row who invited it, without an approval that isn't due", async () => {
  listed = listed.map((candidate) => candidate.id === "fictional-d" ? { ...candidate, state: "pending_verification", waits_for: "confirm_email" } : candidate);
  pending = [{ ...registration, state: "pending_verification", waits_for: "confirm_email", invitation: offer({ email: "dan@example.org", group_names: ["Readers"] }) }];
  await render();
  const row = accountRows().find((candidate) => candidate.textContent.includes("dan@example.org"));
  expect(row?.textContent).toContain("Email not confirmed");
  expect(row?.textContent).toContain("Invited by Lena Leitung · to Fictional register · joins Readers");
  expect([...row?.querySelectorAll("button") ?? []].map((candidate) => candidate.textContent)).toEqual(["Reject"]);
});

it("says in all accounts what a pending account waits for, as its row comes from the server, the pending list aside", async () => {
  listed = listed.map((candidate) => candidate.id === "fictional-e" ? { ...candidate, waits_for: "approval" } : candidate);
  await render();
  const row = accountRows().find((candidate) => candidate.textContent.includes("eva@example.org"));
  expect(row?.textContent).toContain("Pending approval");
  expect(row?.textContent).not.toContain("Email not confirmed");
});

it("lists open invitations with what they give, and revokes one", async () => {
  invitations = [
    offer(),
    offer({ id: "fictional-ina", email: "ina@example.org", account_role: "administrator", membership: null, project_name: null, group_names: [] }),
    offer({ id: "fictional-used", email: "used@example.org", state: "accepted" }),
  ];
  await render();
  const rows = () => invitationRows().map((row) => row.textContent).join("\n");
  const cells = (email: string) => [...invitationRows().find((row) => row.textContent.includes(email))?.querySelectorAll("td") ?? []].map((cell) => cell.textContent);
  // Spec: Sol critique C4 (slice 3): an invitation's row has its state in State and the groups
  // it puts the person into in Groups; one made before groups carried them names its role's
  // starter group too (C10), an administrator's the installation's Administrators.
  const [, gusState, gusGroups] = cells("gus@example.org");
  expect(gusState).toMatch(/^InvitedInvited by Lena Leitung · until /);
  expect(gusGroups).toBe("ReadersReviewersto Fictional register");
  expect(cells("ina@example.org")[2]).toBe("Administrators");
  // Nobody approves an invited account (GS-7).
  expect(rows()).not.toContain("approval");
  expect(rows()).not.toContain("administrator rights");
  expect(rows()).not.toContain("used@example.org");
  const gus = invitationRows().find((row) => row.textContent.includes("gus@example.org"));
  await act(async () => { button("Revoke", gus)?.click(); await Promise.resolve(); });
  await act(async () => { await Promise.resolve(); await Promise.resolve(); });
  expect(requests).toContain("POST /api/accounts/invitations/fictional-i/revoke");
  expect(rows()).not.toContain("gus@example.org");
});

// Spec: F127, adding people to a project is findable by an administrator: on each account that may
// join one, an active one, and on no other.
it("offers adding to a project on active accounts only", async () => {
  await render();
  const offering = accountRows().filter((row) => button("Add to project…", row) !== undefined);
  expect(offering.map((row) => row.querySelector("p")?.textContent)).toEqual(["Zoe"]);
});

// Spec: accounts.md GS-8: a refusal is said. An Undo still being written holds the next opening back, so
// its refusal has its place on the page; opening the dialog again starts without it.
it("shows a refused Undo of adding to a project, and offers no other adding until it is answered", async () => {
  let refuse: (error: Error) => void = () => undefined;
  undoRefused = new Promise((_, reject) => { refuse = reject; });
  const settled = async (work: () => void) => {
    await act(async () => { work(); await Promise.resolve(); await Promise.resolve(); });
  };
  const press = (name: string) => settled(() => { button(name)?.click(); });
  await render();
  await press("Add to project…");
  await press("Stand-in for Zoe");
  expect(container.textContent).toContain("Zoe added.");
  await press("Undo");
  expect(button("Add to project…")?.disabled).toBe(true);
  await settled(() => { refuse(new UiErrorException({ kind: "serverUnreachable" })); });
  expect(container.querySelector("[role=alert]")).not.toBeNull();
  await press("Add to project…");
  expect(button("Stand-in for Zoe")).toBeDefined();
  expect(container.querySelector("[role=alert]")).toBeNull();
});

// Spec: accounts.md, "List / revoke invitations": the list says which its reader may revoke, as
// revoking answers; an open one into a deleted project (F121) is not.
it("offers no Revoke where the server says the invitation can't be revoked, and says why", async () => {
  invitations = [offer({ revocable: false })];
  await render();
  const revoke = button("Revoke", invitationRows()[0]);
  expect(revoke?.getAttribute("aria-disabled")).toBe("true");
  const why = document.getElementById(revoke?.getAttribute("aria-describedby") ?? "");
  expect(why?.textContent).toContain("Fictional register");
  await act(async () => { revoke?.click(); await Promise.resolve(); });
  expect(requests).not.toContain("POST /api/accounts/invitations/fictional-i/revoke");
});

// Spec: R3-4: Administration › Accounts › Invite people is the group screen's dialog, choosing what
// it carries among the groups the server lets the viewer carry, and Administrators (GS-7).
it("invites from Administration into the chosen groups, as an administrator once Administrators is chosen", async () => {
  await render();
  await act(async () => { [...container.querySelectorAll("button")].find((button) => button.textContent === "Invite people")?.click(); await Promise.resolve(); });
  await act(async () => { await new Promise((resolve) => { setTimeout(resolve, 0); }); });
  const option = (name: string) => [...document.querySelectorAll("label")].find((label) => label.textContent === name)?.querySelector("input");
  await act(async () => { option("Historians")?.click(); option("Administrators")?.click(); await Promise.resolve(); });
  const field = document.querySelector<HTMLInputElement>('input[inputmode="email"]');
  await act(async () => {
    if (field === null) return;
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, "olga@example.org");
    field.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
  expect(document.body.textContent).toContain("They join Administrators, Historians when they accept. No approval needed.");
  await act(async () => {
    [...document.querySelectorAll("button")].find((button) => button.textContent === "Send 1 invitation")?.click();
    await new Promise((resolve) => { setTimeout(resolve, 0); });
  });

  expect(sent).toEqual([{ email: "olga@example.org", account_role: "administrator", groups: ["fictional-g"] }]);
  expect(document.querySelector<HTMLInputElement>('input[aria-label="Invitation link"]')?.value).toContain("fictional-token");
});
