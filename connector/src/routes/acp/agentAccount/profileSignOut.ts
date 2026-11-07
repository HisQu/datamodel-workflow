import type { AgentConfiguration } from "../../../config/generated/connectorConfiguration.js";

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
 *   folder removes it.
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
