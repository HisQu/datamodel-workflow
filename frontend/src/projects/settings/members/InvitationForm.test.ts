// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type * as InvitationsApi from "../../../api/invitationsApi";
import type { ProjectRole } from "../../../api/projectsApi";
import i18n from "../../../i18n";
import InvitationForm from "./InvitationForm";

vi.mock("../../../api/invitationsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof InvitationsApi>()),
  invite: vi.fn(() => Promise.resolve({ invitationId: "invitation", email: "bo@example.org", expiresAt: "2026-11-02T09:00:00Z", acceptanceToken: "fictional-token" })),
}));

let container: HTMLDivElement;
let root: Root;
const render = (role: ProjectRole) =>
  act(async () => {
    await Promise.resolve();
    root.render(createElement(InvitationForm, { projectId: "project", initialProjectRole: role }));
  });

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

describe("InvitationForm", () => {
  it("keeps an issued link when the project's default role changes, and preselects the new role", async () => {
    await render("contributor");
    await act(async () => {
      await Promise.resolve();
      const email = container.querySelector<HTMLInputElement>('input[type="email"]');
      if (email === null) return;
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(email, "bo@example.org");
      email.dispatchEvent(new Event("input", { bubbles: true }));
    });
    await act(async () => { await Promise.resolve(); container.querySelector("form")?.requestSubmit(); });
    await act(async () => { await Promise.resolve(); });
    const link = () => container.querySelector<HTMLInputElement>(`input[aria-label="${i18n.t("projects.invitation.link")}"]`)?.value;
    expect(link()).toContain("fictional-token");

    await render("reader");

    expect(link()).toContain("fictional-token");
    expect(container.querySelector("select")?.value).toBe("reader");
  });
});
