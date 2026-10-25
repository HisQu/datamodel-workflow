import type { AccountRole } from "./accountsApi";
import type { ApiSchema } from "./apiSchema";
import { jsonBody, requestJson } from "./http/httpClient";
import { readObject, readString } from "./http/jsonDecoding";
import type { ProjectRole } from "./projectsApi";
import { appPaths } from "../shared/routing/appPaths";

/**
 * Invitations (accounts.md): administrators invite anyone; project administrators invite
 * members into their project. The server checks who may (F-11). DMW sends no mail yet, so
 * the inviter passes the acceptance link on themselves.
 */

export interface InvitationRequest {
  readonly email: string;
  readonly accountRole: AccountRole;
  /** The project the invitee joins on acceptance, if any. */
  readonly membership: { readonly projectId: string; readonly role: ProjectRole } | null;
}

export interface IssuedInvitation {
  readonly invitationId: string;
  readonly email: string;
  readonly expiresAt: string;
  /** Shown once: the server keeps only its digest. */
  readonly acceptanceToken: string;
}

export function invite(request: InvitationRequest): Promise<IssuedInvitation> {
  const body = {
    email: request.email,
    account_role: request.accountRole,
    membership: request.membership === null ? null : { project_id: request.membership.projectId, role: request.membership.role },
  } satisfies ApiSchema<"InvitationBody">;
  return requestJson({
    method: "POST",
    path: "/accounts/invitations",
    body: jsonBody(body),
    decodeResponse: decodeIssuedInvitation,
  });
}

export function decodeIssuedInvitation(response: unknown): IssuedInvitation {
  const issued = readObject(response, "issued invitation");
  const invitation = readObject(issued["invitation"], "invitation");
  return {
    invitationId: readString(invitation, "id"),
    email: readString(invitation, "email"),
    expiresAt: readString(invitation, "expires_at"),
    acceptanceToken: readString(issued, "acceptance_token"),
  };
}

/** The acceptance page's address with the token in the fragment, which browsers never send to a server. */
export function invitationLink(acceptanceToken: string, origin: string): string {
  return `${origin}${appPaths.invitationAcceptance()}#${new URLSearchParams({ token: acceptanceToken }).toString()}`;
}
