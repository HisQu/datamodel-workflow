import type { DocumentAddress } from "../api/sourcesApi";

/**
 * Every route of the web app, and the only code that builds or reads their addresses
 * (UX-1). Each item kind has its own route; query parameters hold view state only
 * (display mode, a pane beside, a tab), never what is being looked at.
 *
 * Versioned items use the server's reference form `<id>@<version>` in one path segment.
 * The app splits it structurally only; the server checks the parts (one place for the rules).
 */
export const ROUTE_PATTERNS = {
  landing: "/",
  login: "/login",
  verifyEmail: "/verify",
  forgotPassword: "/forgot",
  resetPassword: "/reset",
  profile: "/profile",
  sources: "/sources",
  sourceDocument: "/sources/:documentAddress",
  ontology: "/ontology",
  ontologyVersion: "/ontology/:ontologyVersion",
  ontologyTerm: "/ontology/:ontologyVersion/terms/:termIri",
  threads: "/threads",
  thread: "/threads/:threadId",
  workflows: "/workflows",
  workflow: "/workflows/:workflowAddress",
  reviews: "/reviews",
  review: "/reviews/:changeSetId",
} as const;

/** Where the app opens after sign-in, and for `/` once signed in. */
export const HOME_PATH = ROUTE_PATTERNS.sources;

const VERSION_SEPARATOR = "@";

export interface OntologyLocation {
  readonly version: string;
  readonly termIri?: string | null;
}

export const appPaths = {
  login: () => ROUTE_PATTERNS.login,
  forgotPassword: () => ROUTE_PATTERNS.forgotPassword,
  profile: () => ROUTE_PATTERNS.profile,
  sources: () => ROUTE_PATTERNS.sources,
  sourceDocument: (address: DocumentAddress) =>
    `${ROUTE_PATTERNS.sources}/${encodePathSegment(formatVersionedAddress(address.documentId, address.version))}`,
  ontology: (location?: OntologyLocation) => {
    if (location === undefined) {
      return ROUTE_PATTERNS.ontology;
    }
    const versionPath = `${ROUTE_PATTERNS.ontology}/${encodePathSegment(location.version)}`;
    return location.termIri ? `${versionPath}/terms/${encodePathSegment(location.termIri)}` : versionPath;
  },
  threads: () => ROUTE_PATTERNS.threads,
  workflows: () => ROUTE_PATTERNS.workflows,
  reviews: () => ROUTE_PATTERNS.reviews,
} as const;

/**
 * Read a `<document id>[@<version>]` path segment, as React Router passes it (decoded).
 * Returns `null` for anything that is not one ID with at most one version.
 */
export function parseDocumentAddress(segment: string | undefined): DocumentAddress | null {
  const parts = parseVersionedAddress(segment);
  return parts === null ? null : { documentId: parts.id, version: parts.version };
}

function parseVersionedAddress(
  segment: string | undefined,
): { readonly id: string; readonly version: string | null } | null {
  if (segment === undefined) {
    return null;
  }
  const text = segment.trim();
  const [id, version, ...rest] = text.split(VERSION_SEPARATOR);
  if (id === undefined || id === "" || rest.length > 0 || /\s/.test(text)) {
    return null;
  }
  if (version === undefined) {
    return { id, version: null };
  }
  return version === "" ? null : { id, version };
}

function formatVersionedAddress(id: string, version: string | null): string {
  return version === null ? id : `${id}${VERSION_SEPARATOR}${version}`;
}

/** Percent-encode one path segment, but keep `@` readable: it is valid in a path segment. */
function encodePathSegment(text: string): string {
  return encodeURIComponent(text).replaceAll("%40", VERSION_SEPARATOR);
}
