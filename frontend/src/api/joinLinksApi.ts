import { SYSTEM_GROUPS, type SystemGroup } from "./access/accessModel";
import { enumMembers, type ApiSchema } from "./apiSchema";
import { addProcessTerms, readProcessTerms, type ProcessTerms } from "./content/processTermWords";
import { jsonBody, requestJson, withQuery } from "./http/httpClient";
import {
  readArray,
  readInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
  type JsonObject,
} from "./http/jsonDecoding";
import { decodeOfferedHolding, type OfferedHolding } from "./invitationsApi";
import { appPaths } from "../shared/routing/appPaths";

/**
 * Join links (#192.2): a shareable link into one of a project's groups, with an expiry and a
 * limit of uses, which whoever manages the project's people lists and revokes at once. Whoever
 * opens it and signs in joins the group, with the maker's authority checked again then. The
 * secret travels only in the link's fragment and in request bodies, never in an address a
 * server sees.
 */

export type JoinLinkState = ApiSchema<"JoinLinkState">;

const JOIN_LINK_STATES = enumMembers<JoinLinkState>({ active: true, revoked: true, expired: true, used_up: true });

export interface JoinLink {
  readonly linkId: string;
  readonly groupId: string;
  /** Empty if the group is gone; the Access page names it as its list does. */
  readonly groupName: string;
  /** Empty if the maker's account is gone. */
  readonly madeBy: string;
  /** ISO 8601. */
  readonly madeAt: string;
  readonly expiresAt: string;
  readonly maximumUses: number;
  readonly uses: number;
  readonly state: JoinLinkState;
}

export interface JoinLinkRequest {
  readonly projectId: string;
  readonly groupId: string;
  readonly lifetimeHours: number;
  readonly maximumUses: number;
}

export interface IssuedJoinLink {
  readonly link: JoinLink;
  /** Shown once: the server keeps only its digest. */
  readonly secret: string;
}

/** What an active link offers its holder: the project, the group, and what joining gives there. */
export interface JoinLinkOffer {
  readonly projectId: string;
  readonly projectName: string;
  readonly groupName: string;
  /** Which of DMW's own groups it is, named in the reader's language; `null` for a group people made. */
  readonly groupSystem: SystemGroup | null;
  readonly madeBy: string;
  readonly expiresAt: string;
  readonly holding: OfferedHolding;
  /** The ontology's words for the kinds joining lets them curate: the holder may not be signed in yet. */
  readonly kindWords: ProcessTerms;
}

export interface JoinLinkPreview {
  readonly state: JoinLinkState;
  /** `null` unless the link is active. */
  readonly offer: JoinLinkOffer | null;
}

export function makeJoinLink(request: JoinLinkRequest): Promise<IssuedJoinLink> {
  const body = {
    project_id: request.projectId,
    group_id: request.groupId,
    lifetime_hours: request.lifetimeHours,
    maximum_uses: request.maximumUses,
  } satisfies ApiSchema<"JoinLinkRequestBody">;
  return requestJson({
    method: "POST",
    path: "/accounts/join-links",
    body: jsonBody(body),
    decodeResponse: (response) => {
      const issued = readObject(response, "issued join link");
      return { link: decodeJoinLink(readObject(issued["link"], "join link")), secret: readString(issued, "secret") };
    },
  });
}

/** The project's links, newest first. */
export function listJoinLinks(projectId: string, signal?: AbortSignal): Promise<readonly JoinLink[]> {
  return requestJson({
    method: "GET",
    path: withQuery("/accounts/join-links", { project_id: projectId }),
    signal,
    decodeResponse: (body) => readArray(body, "join links", (item) => decodeJoinLink(readObject(item, "join link"))),
  });
}

export function revokeJoinLink(linkId: string): Promise<void> {
  return requestJson({
    method: "POST",
    path: `/accounts/join-links/${encodeURIComponent(linkId)}/revoke`,
    decodeResponse: () => undefined,
  });
}

export function previewJoinLink(secret: string, signal?: AbortSignal): Promise<JoinLinkPreview> {
  return requestJson({
    method: "POST",
    path: "/accounts/join-links/preview",
    body: jsonBody({ secret } satisfies ApiSchema<"JoinLinkSecretBody">),
    signal,
    decodeResponse: (response) => {
      const preview = readObject(response, "join link preview");
      const offer = preview["offer"];
      return {
        state: readOneOf(preview, "state", JOIN_LINK_STATES),
        offer: offer === null || offer === undefined ? null : decodeOffer(readObject(offer, "join link offer")),
      };
    },
  }).then((preview) => {
    // Its kinds by the ontology's names, as everywhere else, before the app reads all of them.
    if (preview.offer !== null) addProcessTerms(preview.offer.kindWords);
    return preview;
  });
}

/** Join the link's group with the signed-in account; the project it joined into. */
export function joinThroughLink(secret: string): Promise<{ readonly projectId: string }> {
  return requestJson({
    method: "POST",
    path: "/accounts/join-links/join",
    body: jsonBody({ secret } satisfies ApiSchema<"JoinLinkSecretBody">),
    decodeResponse: (response) => ({ projectId: readString(readObject(response, "joined"), "project_id") }),
  });
}

/** The join page's address with the secret in the fragment, which browsers never send to a
 * server or in a referrer. */
export function joinLinkAddress(secret: string, origin: string): string {
  return `${origin}${appPaths.joinLink()}#${new URLSearchParams({ secret }).toString()}`;
}

/** The secret from a join page's fragment; empty without one. */
export function secretFromFragment(hash: string): string {
  return new URLSearchParams(hash.startsWith("#") ? hash.slice(1) : hash).get("secret") ?? "";
}

function decodeJoinLink(link: JsonObject): JoinLink {
  return {
    linkId: readString(link, "id"),
    groupId: readString(link, "group_id"),
    groupName: readString(link, "group_name"),
    madeBy: readString(link, "made_by_name"),
    madeAt: readString(link, "made_at"),
    expiresAt: readString(link, "expires_at"),
    maximumUses: readInteger(link, "maximum_uses"),
    uses: readInteger(link, "uses"),
    state: readOneOf(link, "state", JOIN_LINK_STATES),
  };
}

function decodeOffer(offer: JsonObject): JoinLinkOffer {
  return {
    projectId: readString(offer, "project_id"),
    projectName: readString(offer, "project_name"),
    groupName: readString(offer, "group_name"),
    groupSystem:
      readNullableString(offer, "group_system") === null ? null : readOneOf(offer, "group_system", SYSTEM_GROUPS),
    madeBy: readString(offer, "made_by_name"),
    expiresAt: readString(offer, "expires_at"),
    holding: decodeOfferedHolding(readObject(offer["holding"], "offered holding")),
    kindWords: readProcessTerms(offer["kind_words"]),
  };
}
