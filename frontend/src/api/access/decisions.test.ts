import { describe, expect, it } from "vitest";
import type { ApiSchema } from "../apiSchema";
import { decisionOn, readAccessDecisions, refusalOfProblem } from "./decisions";

// Spec: SOT-02 and accounts.md GS-8: module A serves each action's decision; a refusal names its
// concern and, for a missing permission, the remedy.
describe("module A's decisions", () => {
  const served = [
    { action: "make_release", allowed: true },
    {
      action: "delete_project",
      allowed: false,
      refusal: "missing_permission",
      concern: "viewer",
      remedy: {
        needs: "delete_project",
        holders: ["Administrators"],
        holder_groups: [{ name: "Administrators", system: "project_administrators" }],
        deciders: ["Ada Fiktiva"],
        can_request: true,
      },
    },
    { action: "propose_change", allowed: false, refusal: "dmw_core", concern: "state" },
  ] satisfies ApiSchema<"AccessAction">[];

  it("reads each action's decision with its remedy, asked for in the project it was served for", () => {
    const decisions = readAccessDecisions(served, "fictional-project");
    expect(decisionOn(decisions, "make_release", "fictional-project")).toEqual({
      refusal: null,
      concern: null,
      remedy: null,
      projectId: "fictional-project",
    });
    expect(decisionOn(decisions, "delete_project", "fictional-project")).toEqual({
      refusal: "missing_permission",
      concern: "viewer",
      projectId: "fictional-project",
      remedy: {
        needs: "delete_project",
        holders: [{ name: "Administrators", system: "project_administrators" }],
        deciders: ["Ada Fiktiva"],
        canRequest: true,
      },
    });
    expect(decisionOn(decisions, "propose_change", "fictional-project")).toMatchObject({
      refusal: "dmw_core",
      concern: "state",
      remedy: null,
    });
    // Spec: Sol's round of 17 Nov: `holder_groups` is optional in the schema, so a remedy with only
    // the older `holders` is valid; it decodes, its groups named as recorded, as people's own.
    // reads a remedy that names its holders by the older names alone.
    {
      const older = {
        action: "delete_project",
        allowed: false,
        refusal: "missing_permission",
        concern: "viewer",
        remedy: { needs: "delete_project", holders: ["Seminar"], deciders: [], can_request: false },
      } satisfies ApiSchema<"AccessAction">;
      expect(decisionOn(readAccessDecisions([older], null), "delete_project", null).remedy).toEqual({
        needs: "delete_project",
        holders: [{ name: "Seminar", system: null }],
        deciders: [],
        canRequest: false,
      });
    }
  });

  it("offers nothing for an action the server didn't decide", () => {
    expect(decisionOn(readAccessDecisions(served, null), "manage_accounts", null)).toMatchObject({ concern: "state" });
  });
});

// Spec: GS-8: a refused call's problem says what is missing but not in which project; it may be asked for only by a
// caller that knows the project it asked about, and an installation refusal is asked for at the installation.
describe("a refusal in a refused call's problem", () => {
  const remedy = { needs: "view", holders: [], holder_groups: [], deciders: [], can_request: true };
  const inProject = { refusal: "missing_permission", concern: "viewer", resource_kind: "project", remedy };
  const atInstallation = {
    ...inProject,
    resource_kind: "installation",
    remedy: { ...remedy, needs: "manage_accounts" },
  };

  it("is asked for in the project its caller asked about, and nowhere by a caller that doesn't know it", () => {
    expect(refusalOfProblem(inProject, "fictional-project")).toMatchObject({
      projectId: "fictional-project",
      remedy: { needs: "view", canRequest: true },
    });
    expect(refusalOfProblem(inProject, null)).toMatchObject({ projectId: null, remedy: { canRequest: false } });
  });

  it("is asked for at the installation where it is about the installation, whatever project the caller knows", () => {
    expect(refusalOfProblem(atInstallation, "fictional-project")).toMatchObject({
      projectId: null,
      remedy: { needs: "manage_accounts", canRequest: true },
    });
  });

  it("is none for a problem that isn't a refusal", () => {
    expect(refusalOfProblem({ reason: "project_access_ended" }, "fictional-project")).toBeNull();
  });
});
