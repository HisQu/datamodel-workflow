import fs from "node:fs";
import path from "node:path";

import { isBuiltInAgent } from "../../../config/agentCatalogue.js";
import type { AgentConfiguration } from "../../../config/generated/connectorConfiguration.js";
import { parseConfiguration } from "../../../config/loadConfiguration.js";
import { agentProfileDirectory, profileVariableOf } from "../adapterLaunch.js";
import { resolveAgentTarget } from "../agentTarget.js";
import { AccountScopeFolderError, beginScopeChange } from "./accountScopes.js";
import { credentialStoreOf } from "./credentialStore.js";
import { readAuthStatus, signOutTarget } from "./nativeAccount.js";

/**
 * The uninstall's sign-out of one DMW-only profile (P5 erasure), before its folder is removed.
 * Its setup is `dmw_only` by type: an `extend` agent, whose login is the person's own, is never
 * signed out this way. `agent: null` for a folder whose agent is neither configured nor built in.
 */
export interface ProfileSignOutRequest {
  readonly agentId: string;
  readonly agent: AgentConfiguration | null;
  readonly dataDirectory: string;
  readonly setup: "dmw_only";
  readonly connectorVersion: string;
  readonly initializeTimeoutMilliseconds: number;
}

/**
 * What came of it, for the eraser:
 * - `signed_out`: the agent's own status confirms nobody is signed in in that folder.
 * - `files_only`: its sign-out did not run or did not confirm, but the agent keeps that login
 *   only in files inside the folder (the credential store resolution, C1-D1), so removing the
 *   folder removes it; or the agent's program is gone and the folder holds no file at all, so no
 *   login of DMW's setup lives in it (design note E-1).
 * - `not_signed_out`: neither; the eraser keeps the folder for a retry.
 * The first two complete the profile's erasure; the third is a partial one.
 */
export type ProfileSignOutOutcome =
  | { readonly kind: "signed_out" }
  | { readonly kind: "files_only" }
  | { readonly kind: "not_signed_out"; readonly reason: ProfileSignOutProblem };

/**
 * `busy`: a DMW turn or another account operation holds that profile; `unknown_agent`: DMW
 * can't tell which agent the folder belongs to; `no_sign_out`: the agent offers no sign-out
 * DMW can run; `sign_out_failed`, `not_verified`, `still_signed_in`: as the operation's failures;
 * all with a login that may live outside the folder (an OS vault) or of a store DMW can't name.
 */
export type ProfileSignOutProblem = "busy" | "unknown_agent" | "no_sign_out" | "sign_out_failed" | "not_verified" | "still_signed_in";

export type SignOutAgentProfile = (request: ProfileSignOutRequest) => Promise<ProfileSignOutOutcome>;

/** The whole sign-out, its check included, ends by then, its adapters with it. */
const signOutDeadlineMilliseconds = 2 * 60 * 1000;

/**
 * The uninstall's sign-out (`SignOutAgentProfile`): the agent's own sign-out in exactly its
 * DMW-only setup, through the same per-login serialisation as every account operation, then its own
 * status check. A disabled built-in agent is signed out as built in.
 */
export const signOutAgentProfile: SignOutAgentProfile = async (request) => {
  const agent = request.agent ?? builtInAgentOf(request.agentId);
  if (agent === null || profileVariableOf(agent) === undefined) return notSignedOut("unknown_agent");
  const resolved = resolveAgentTarget(request.agentId, agent, request.setup, request.dataDirectory);
  if (resolved.kind === "not_installed") {
    // Its program is gone, so it can't sign itself out; its folder's files may still be all there
    // is, or the folder holds none, judged from what is in it, never from the agent's name (E-1).
    const folder = agentProfileDirectory(request.dataDirectory, request.agentId);
    return credentialStoreOf(agent, folder, folder).kind === "folder_files" || holdsNoFile(folder) ? { kind: "files_only" } : notSignedOut("no_sign_out");
  }
  const { target } = resolved;
  let scope: ReturnType<typeof beginScopeChange>;
  try {
    scope = beginScopeChange(request.dataDirectory, target.scopeKey);
  } catch (error) {
    // Its account scope is reached through a link: it is kept for a retry, as one in use is.
    if (!(error instanceof AccountScopeFolderError)) throw error;
    return notSignedOut("busy");
  }
  if (scope.kind === "busy") return notSignedOut("busy");
  try {
    // Before the agent's own sign-out, as every account operation does (I-2).
    scope.change.changed();
    const options = { connectorVersion: request.connectorVersion, initializeTimeoutMilliseconds: request.initializeTimeoutMilliseconds, signal: AbortSignal.timeout(signOutDeadlineMilliseconds) };
    const step = await signOutTarget(target, options);
    let problem: ProfileSignOutProblem = step.kind === "no_method" ? "no_sign_out" : "sign_out_failed";
    if (step.kind === "signed_out") {
      const status = await readAuthStatus(target, options);
      if (status.kind === "reported" && status.report.kind === "signed_out") return { kind: "signed_out" };
      problem = status.kind === "reported" ? "still_signed_in" : "not_verified";
    }
    return target.credentialStore.kind === "folder_files" ? { kind: "files_only" } : notSignedOut(problem);
  } finally {
    scope.change.release();
  }
};

function notSignedOut(reason: ProfileSignOutProblem): ProfileSignOutOutcome {
  return { kind: "not_signed_out", reason };
}

/**
 * Whether `folder` holds nothing but folders, read without following links. A file, a link (to
 * anywhere), any other entry, or a folder that can't be read counts as something.
 */
function holdsNoFile(folder: string): boolean {
  let entries: fs.Dirent[];
  try {
    entries = fs.readdirSync(folder, { withFileTypes: true });
  } catch {
    return false;
  }
  return entries.every((entry) => entry.isDirectory() && holdsNoFile(path.join(folder, entry.name)));
}

/** A built-in agent as DMW starts it without configuration, also when the PC owner turned it off. */
function builtInAgentOf(agentId: string): AgentConfiguration | null {
  return isBuiltInAgent(agentId) ? (parseConfiguration("", "built-in agents").agents[agentId] ?? null) : null;
}
