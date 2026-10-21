import { describe, expect, it } from "vitest";
import type { ApiSchema } from "./apiSchema";
import { decodeIssuedInvitation, invitationLink } from "./invitationsApi";

/** An issued invitation in the server's contract (fictional); the compiler checks it. */
const ISSUED = {
  invitation: {
    id: "01a15d00-0000-7000-8000-000000000001",
    email: "ben.contributor@example.org",
    account_role: "member",
    membership: { project_id: "01a15d00-0000-7000-8000-000000000002", role: "contributor" },
    state: "pending",
    invited_by: "01a15d00-0000-7000-8000-000000000003",
    invited_at: "2026-10-21T10:00:00Z",
    expires_at: "2026-10-28T10:00:00Z",
    finished_at: null,
  },
  acceptance_token: "fictional-token+/=",
} satisfies ApiSchema<"IssuedInvitationBody">;

describe("an invitation (F-11)", () => {
  it("keeps the acceptance token the server shows once", () => {
    expect(decodeIssuedInvitation(ISSUED)).toEqual({
      invitationId: ISSUED.invitation.id,
      email: "ben.contributor@example.org",
      expiresAt: "2026-10-28T10:00:00Z",
      acceptanceToken: "fictional-token+/=",
    });
  });

  it("puts the token in the acceptance page's fragment, where the page reads it back unchanged", () => {
    const link = new URL(invitationLink("fictional-token+/=", "https://dmw.example"));
    expect(`${link.origin}${link.pathname}`).toBe("https://dmw.example/invitation");
    expect(new URLSearchParams(link.hash.slice(1)).get("token")).toBe("fictional-token+/=");
  });
});
