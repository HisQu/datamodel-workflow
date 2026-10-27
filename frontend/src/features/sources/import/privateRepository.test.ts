import { describe, expect, it } from "vitest";
import type { RepositoryCheck, RepositoryCheckOutcome } from "../../../api/externalConnectionsApi";
import { importConnection, repositoryBlocker } from "./privateRepository";

const check = (outcome: RepositoryCheckOutcome): RepositoryCheck => ({
  outcome,
  provider: "github",
  providerName: "GitHub",
  connectionId: outcome === "ready" ? "connection" : null,
  repository: "hisqu-fictional/letters",
  installationUrl: null,
});

// ADR-0035: a private repository is copied for the project's members only with the person's consent.
describe("a Cloud import of a private repository", () => {
  it("waits for the connection, the App and the consent, in that order of need", () => {
    expect(repositoryBlocker(check("connect"), true)).toBe("connectRepository");
    expect(repositoryBlocker(check("reconnect"), true)).toBe("connectRepository");
    expect(repositoryBlocker(check("not_visible"), true)).toBe("installApp");
    expect(repositoryBlocker(check("ready"), false)).toBe("consentPrivate");
    expect(repositoryBlocker(check("ready"), true)).toBeNull();
  });

  it("names a connection only for a private repository the person may read", () => {
    expect(importConnection(check("ready"))).toBe("connection");
    for (const outcome of ["public", "not_configured", "connect", "not_visible"] as const) {
      expect(importConnection(check(outcome))).toBeNull();
    }
    expect(repositoryBlocker(check("public"), false)).toBeNull();
    expect(repositoryBlocker(null, false)).toBeNull();
  });
});
