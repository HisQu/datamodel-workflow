import { describe, expect, it, vi } from "vitest";
import { itemKindText } from "../features/workflows/inputCards/typeWords";
import i18n from "../i18n";
import type { ApiSchema } from "./apiSchema";
import { decodeInvitationLink, decodeInvitationOffer, decodeIssuedInvitation, invitationLink, previewInvitation } from "./invitationsApi";

/** The ontology's words for no kind: a preview whose holder curates nothing. */
const NO_WORDS = { core: "dmw-process 1.0.0", terms: [], item_kinds: {}, step_kinds: {}, step_kind_axes: {} };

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
    group_ids: [],
  },
  acceptance_token: "fictional-token+/=",
} satisfies ApiSchema<"IssuedInvitationBody">;

/** An invitation as the administrators' list and its holder's preview show it (F133). */
const OFFER = {
  ...ISSUED.invitation,
  state: "pending",
  group_ids: ["01a15d00-0000-7000-8000-000000000004"],
  invited_by_name: "Lena Leitung",
  project_name: "Fictional register",
  group_names: ["Reviewers"],
} satisfies ApiSchema<"InvitationOfferBody">;

describe("an invitation (F-11)", () => {
  it("keeps the acceptance token the server shows once", () => {
    expect(decodeIssuedInvitation(ISSUED)).toEqual({
      invitationId: ISSUED.invitation.id,
      email: "ben.contributor@example.org",
      expiresAt: "2026-10-28T10:00:00Z",
      acceptanceToken: "fictional-token+/=",
    });
  });

  it("reads what an invitation gives in names, never the IDs behind them", () => {
    expect(decodeInvitationOffer(OFFER)).toEqual({
      invitationId: OFFER.id,
      email: "ben.contributor@example.org",
      accountRole: "member",
      state: "pending",
      expiresAt: "2026-10-28T10:00:00Z",
      invitedBy: "Lena Leitung",
      projectName: "Fictional register",
      projectRole: "contributor",
      groupNames: ["Reviewers"],
    });
    // Only an invitation made before groups carried them names a role (GS-7).
    expect(decodeInvitationOffer({ ...OFFER, membership: { project_id: "01a15d00-0000-7000-8000-000000000002", role: null } }).projectRole).toBeNull();
  });

  it("reads what a pending link gets, its permissions with Curate apart, and nothing for a finished one", () => {
    const pending = {
      state: "pending",
      preview: {
        ...OFFER,
        holding: {
          grants: [
            { permission: "propose", item_kind: null },
            { permission: "view", item_kind: null },
            { permission: "curate", item_kind: "step" },
            { permission: "curate", item_kind: "tool" },
          ],
          curated_kinds: ["step", "tool"],
          groups: ["Contributors", "Historians"],
        },
        joins: ["Everyone", "Historians"],
        kind_words: NO_WORDS,
      },
    } satisfies ApiSchema<"InvitationLinkBody">;
    const decoded = decodeInvitationLink(pending);
    expect(decoded.preview?.holding).toEqual({ permissions: ["view", "propose"], curatedKinds: ["step", "tool"], groups: ["Contributors", "Historians"] });
    expect(decoded.preview?.joins).toEqual(["Everyone", "Historians"]);
    expect(decodeInvitationLink({ state: "revoked", preview: null } satisfies ApiSchema<"InvitationLinkBody">)).toEqual({ state: "revoked", preview: null });
  });

  it("names the kinds an invitation offers by the ontology's words in the holder's language, before they sign in", async () => {
    const tool = "https://w3id.org/hisqu/dmw/process#Tool";
    const kindWords = {
      ...NO_WORDS,
      terms: [{ iri: tool, labels: [{ text: "tool", language: "en" }, { text: "Werkzeug", language: "de" }], definitions: [] }],
      item_kinds: { tool },
    };
    const link = { state: "pending", preview: { ...OFFER, holding: null, joins: [], kind_words: kindWords } } satisfies ApiSchema<"InvitationLinkBody">;
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(Response.json(link))));
    try {
      await previewInvitation("fictional-token");
    } finally {
      vi.unstubAllGlobals();
    }
    expect(itemKindText("tool", i18n.getFixedT("de"))).toBe("Werkzeug");
  });

  it("puts the token in the acceptance page's fragment, where the page reads it back unchanged", () => {
    const link = new URL(invitationLink("fictional-token+/=", "https://dmw.example"));
    expect(`${link.origin}${link.pathname}`).toBe("https://dmw.example/invitation");
    expect(new URLSearchParams(link.hash.slice(1)).get("token")).toBe("fictional-token+/=");
  });
});
