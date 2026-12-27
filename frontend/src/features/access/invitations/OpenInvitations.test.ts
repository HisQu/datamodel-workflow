// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import OpenInvitations from "./OpenInvitations";

// Spec: accounts.md, "List / revoke invitations | project or installation" and GS-7: whoever manages
// a project's people sees the invitations still open into it and revokes one. What is listed and
// which one the reader may revoke is the server's answer; the page shows it.

const served = (id: string, email: string, revocable: boolean, accountRole = "member") => ({
  id,
  email,
  account_role: accountRole,
  membership: { project_id: "fictional-project", role: null },
  state: "pending",
  invited_by: "fictional-lead",
  invited_at: "2026-12-20T09:00:00Z",
  expires_at: "2026-12-27T09:00:00Z",
  finished_at: null,
  group_ids: ["fictional-readers"],
  invited_by_name: "Hal Fiktiv",
  project_name: "Fictional register",
  group_names: ["Readers"],
  revocable,
});
const NAMER = {
  name: (groupId: string) => (groupId === "fictional-readers" ? "Lesende" : groupId),
  path: (groupIds: readonly string[]) => groupIds.join(" › "),
  recorded: (_: string, then: string) => then,
};

let open: ReturnType<typeof served>[];
let refuses: boolean;
let listFails: boolean;
let requests: string[];
let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  open = [served("ida", "ida@example.org", true), served("sam", "sam@example.org", false)];
  refuses = false;
  listFails = false;
  requests = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      await Promise.resolve();
      const { pathname, search } = new URL(url, "https://dmw.example");
      requests.push(`${init?.method ?? "GET"} ${pathname}${search}`);
      if (!pathname.endsWith("/revoke")) {
        if (listFails) throw new TypeError("Fictional network failure");
        return Response.json(open);
      }
      open = open.filter((invitation) => !pathname.includes(`/${invitation.id}/`));
      if (!refuses) return Response.json({});
      const problem = {
        type: "about:blank",
        title: "Conflict",
        status: 409,
        detail: "Accepted already.",
        instance: pathname,
        code: "illegal_state_transition",
        request_id: "fictional-request",
        details: { state: "accepted" },
      };
      return Response.json(problem, { status: 409, headers: { "Content-Type": "application/problem+json" } });
    }),
  );
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
  vi.unstubAllGlobals();
});

const LIST_REQUEST = "GET /api/accounts/invitations?project_id=fictional-project";
const show = (sent = 0) =>
  act(async () => {
    root.render(createElement(OpenInvitations, { projectId: "fictional-project", namer: NAMER, sent }));
    await Promise.resolve();
  });
const row = (email: string) => [...container.querySelectorAll("li")].find((item) => item.textContent.includes(email));
const press = (label: string, within: ParentNode | undefined) =>
  act(async () => {
    [...(within?.querySelectorAll("button") ?? [])].find((button) => button.textContent === label)?.click();
    await Promise.resolve();
  });
const REVOKE = "Revoke";
const dialog = () => document.querySelector("[role=dialog]") ?? undefined;
/** The first line of what the open dialog says went wrong. */
const refusal = () => dialog()?.querySelector("[role=alert] p")?.textContent;
const REFUSED = "This step is not possible right now";

it("lists who is invited, into which group, by whom, and revokes one after asking", async () => {
  await show();
  expect(requests).toEqual([LIST_REQUEST]);
  expect(row("ida@example.org")?.textContent).toContain("joins Lesende · Invited by Hal Fiktiv · until");

  await press(REVOKE, row("ida@example.org"));
  expect(requests).toHaveLength(1);
  expect(dialog()?.textContent).toContain("ida@example.org");
  await press(REVOKE, dialog());

  expect(requests.slice(1)).toEqual(["POST /api/accounts/invitations/ida/revoke", LIST_REQUEST]);
  expect(dialog()).toBeUndefined();
  expect(row("ida@example.org")).toBeUndefined();
  expect(row("sam@example.org")).toBeDefined();
});

it("says who can revoke one the server says its reader may not", async () => {
  await show();
  const button = row("sam@example.org")?.querySelector("button");
  expect(button?.getAttribute("aria-disabled")).toBe("true");
  expect(row("sam@example.org")?.textContent).toContain("Only someone who manages accounts can revoke this one.");
  await press(REVOKE, row("sam@example.org"));
  expect(dialog()).toBeUndefined();
});

it("keeps the dialog with the refusal when it was accepted meanwhile, and lists what is open now", async () => {
  refuses = true;
  await show();
  await press(REVOKE, row("ida@example.org"));
  await press(REVOKE, dialog());
  expect(refusal()).toBe(REFUSED);
  expect(requests.at(-1)).toBe(LIST_REQUEST);
  expect(row("ida@example.org")).toBeUndefined();
});

it("keeps the refusal readable while the list can't be read again, and asks nothing anew after a retry", async () => {
  refuses = true;
  await show();
  await press(REVOKE, row("ida@example.org"));
  listFails = true;
  await press(REVOKE, dialog());
  expect(refusal()).toBe(REFUSED);
  await press("Cancel", dialog());
  listFails = false;
  await press("Try again", container);
  expect(dialog()).toBeUndefined();
  expect(row("sam@example.org")).toBeDefined();
});

it("names the installation's Administrators in an administrator's invitation", async () => {
  open = [served("ada", "ada@example.org", false, "administrator")];
  await show();
  expect(row("ada@example.org")?.textContent).toContain("joins Administrators, Lesende ·");
});

it("shows nothing while none is open, and reads again once one was sent from the page", async () => {
  open = [];
  await show();
  expect(container.textContent).toBe("");
  open = [served("new", "new@example.org", true)];
  await show(1);
  expect(row("new@example.org")).toBeDefined();
});
