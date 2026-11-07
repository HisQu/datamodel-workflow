import type { Logger } from "../logging/logger.js";
import { builtInAgents } from "./agentCatalogue.js";
import { ConfigurationWriter } from "./configurationWriter.js";
import { ConfigurationError } from "./loadConfiguration.js";

/**
 * Moving an installation to the built-in agents' accepted setup (agent-profiles.md AP-1; the C1 lead's
 * decision 1 A, 7 Nov 2026), once, at `run`'s start. New installations and those without a login in DMW's
 * own profile get the person's own setup plus DMW; one with such a login keeps DMW's own profile, so no
 * upgrade signs anyone out. The decided profile is written in both outcomes, so it is decided once: a
 * later sign-in to DMW's own profile, which a DMW-only step asks for, never moves anyone back.
 */

/** Whether DMW's own profile of an agent holds a login, as the agent's own status says (C1-P1's read). */
export type DedicatedLogin = "signed_in" | "signed_out" | "unknown";

/** DMW's own profile of a built-in agent, from the layers above config (`routes/acp`, adapted in the CLI). */
export interface DedicatedProfile {
  /** The folder holds anything: only its listing, never a file in it. */
  used(agentId: string): boolean;
  /** The agent's own status in that profile, read within `deadlineMilliseconds`. */
  login(agentId: string, deadlineMilliseconds: number): Promise<DedicatedLogin>;
}

/** What one built-in agent's migration does next; pure. */
export type SetupMigrationStep =
  | { readonly kind: "keep"; readonly reason: "default_not_extend" | "own_program" | "turned_off" | "profile_written" }
  | { readonly kind: "ask_login" }
  | { readonly kind: "write"; readonly profile: "user" | "dedicated"; readonly reason: "no_dedicated_folder" | "no_dedicated_login" | "dedicated_login" }
  | { readonly kind: "defer"; readonly reason: "login_unknown" };

export interface SetupMigrationFacts {
  /** The built-in agent's own default profile (agentCatalogue). */
  readonly defaultProfile: "user" | "dedicated";
  /** The agent's table as the file writes it, without the built-in's keys. */
  readonly ownTable: Readonly<Record<string, unknown>> | undefined;
  readonly dedicatedProfileUsed: boolean;
  /** `null` until the agent was asked. */
  readonly login: DedicatedLogin | null;
}

export function setupMigrationStep(facts: SetupMigrationFacts): SetupMigrationStep {
  const table = facts.ownTable;
  if (facts.defaultProfile !== "user") return { kind: "keep", reason: "default_not_extend" };
  if (table !== undefined && ("adapter" in table || "command" in table)) return { kind: "keep", reason: "own_program" };
  if (table?.["enabled"] === false) return { kind: "keep", reason: "turned_off" };
  if (table?.["profile"] !== undefined) return { kind: "keep", reason: "profile_written" };
  if (!facts.dedicatedProfileUsed) return { kind: "write", profile: "user", reason: "no_dedicated_folder" };
  switch (facts.login) {
    case null:
      return { kind: "ask_login" };
    case "signed_in":
      return { kind: "write", profile: "dedicated", reason: "dedicated_login" };
    case "signed_out":
      return { kind: "write", profile: "user", reason: "no_dedicated_login" };
    case "unknown":
      return { kind: "defer", reason: "login_unknown" };
  }
}

export interface SetupMigrationOptions {
  readonly configurationFile: string;
  readonly logger: Logger;
  readonly dedicatedProfile: DedicatedProfile;
  /** Each login read's own deadline (C1-P1's read allows at most 60 s). */
  readonly loginDeadlineMilliseconds?: number;
}

const defaultLoginDeadlineMilliseconds = 30_000;

/**
 * Runs the migration for every built-in agent whose default is the person's own setup; `changed` when it
 * wrote the file, so the caller loads it again. Each write goes through the writer's lock and is decided
 * again inside it (`setAgentProfileUnlessWritten`). A file the writer can't change safely is left as it is,
 * and the line to add is logged.
 */
export async function migrateAgentSetups(options: SetupMigrationOptions): Promise<"changed" | "unchanged"> {
  const { configurationFile, logger, dedicatedProfile } = options;
  const writer = new ConfigurationWriter(configurationFile);
  let changed = false;
  for (const [agentId, builtIn] of Object.entries(builtInAgents)) {
    const facts = { defaultProfile: builtIn.profile, dedicatedProfileUsed: dedicatedProfile.used(agentId), login: null };
    let step: SetupMigrationStep;
    try {
      step = setupMigrationStep({ ...facts, ownTable: writer.agentTableAsWritten(agentId) });
      if (step.kind === "ask_login") {
        const login = await dedicatedProfile.login(agentId, options.loginDeadlineMilliseconds ?? defaultLoginDeadlineMilliseconds);
        step = setupMigrationStep({ ...facts, ownTable: writer.agentTableAsWritten(agentId), login });
      }
    } catch (error) {
      if (!(error instanceof ConfigurationError)) throw error;
      logger.log("error", "agent_setup_migration_refused", { agent: agentId, problem: error.problems.join("; ") });
      continue;
    }
    if (step.kind === "defer") logger.log("warn", "agent_setup_migration_deferred", { agent: agentId, reason: step.reason });
    if (step.kind !== "write") continue;
    try {
      if (writer.setAgentProfileUnlessWritten(agentId, step.profile) === "unchanged") continue;
    } catch (error) {
      if (!(error instanceof ConfigurationError)) throw error;
      logger.log("error", "agent_setup_migration_refused", { agent: agentId, profile: step.profile, problem: error.problems.join("; ") });
      continue;
    }
    changed = true;
    logger.log("info", "agent_setup_migrated", { agent: agentId, profile: step.profile, reason: step.reason });
  }
  return changed ? "changed" : "unchanged";
}
