import { chosenProgramPath, downloadsByItself, offersInstallPage, programMissingOf, type AgentProgramCheck } from "../agentPrograms/agentPrograms.js";
import { bundledProgramOf, pinnedDownloadOf } from "../agentPrograms/bundledPrograms.js";
import type { AgentControl, AgentPageEntry, AgentProgramChoiceEntry, AgentsAtOnce } from "../approvalPage/agentControl.js";
import type { AgentCompatibility } from "../capabilities/agentCompatibility.js";
import { takeInSystemPath } from "../childProcess/systemPath.js";
import type { CapabilityReporter } from "../capabilities/capabilityReporter.js";
import { agentProgramOf, builtInAgents, isBuiltInAgent, neverAskingModeOf } from "../config/agentCatalogue.js";
import { ConfigurationWriter } from "../config/configurationWriter.js";
import type { AgentConfiguration } from "../config/generated/connectorConfiguration.js";
import { ConfigurationError, type ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { Logger } from "../logging/logger.js";
import { lacksItsProgram, pinnedProgramPath, type PinnedDownload, type PinnedDownloads } from "../packaged/pinnedDownloads.js";
import type { AccountChangeFailure, AgentProgramChoice, AgentReport, AgentSignInStart, AgentSignOutRequest, AgentSignOutStart } from "../protocol/messages.js";
import { effectiveAgentSetup } from "../routes/acp/adapterLaunch.js";
import { signInAgent, type SignInOptions, type SignInOutcome } from "../routes/acp/agentSignIn.js";
import { signOutAgent, type SignOutOutcome } from "../routes/acp/agentSignOut.js";
import { AccountChangeFailures } from "./accountChangeFailures.js";

const loginTimeoutMilliseconds = 10 * 60 * 1000;
/** The agent's own sign-out asks nobody anything; a minute is ample. */
const signOutTimeoutMilliseconds = 60 * 1000;

/** A sign-in or sign-out of one agent while it runs: how to end it early, and when it has ended. */
interface AccountChange {
  readonly cancel: AbortController;
  readonly ended: Promise<void>;
}

export interface RuntimeAgentControlInput {
  readonly configuration: ConnectorConfiguration;
  readonly configurationFile: string;
  /** This connector's folder for its server, which keeps why a sign-in or sign-out failed across restarts. */
  readonly serverDirectory: string;
  readonly signIn: Omit<SignInOptions, "presentation" | "loginTimeoutMilliseconds">;
  /** The running connector's one owner of pinned downloads, which the runtime stops. */
  readonly downloads: PinnedDownloads;
  readonly logger: Logger;
  /** Takes in the PATH Windows now gives a new program (`takeInSystemPath`); a fake one in tests. */
  readonly takeInSystemPath?: () => Promise<readonly string[]>;
}

/**
 * The running connector's agents for the PC's own page (F49): what the reporter knows of
 * each, signing one in without a window, turning one on or off and choosing its program
 * through the one writer of connector.toml, and downloading the bundled program the owner
 * chose. The page starts before discovery, so the reporter is attached later.
 *
 * A change applies at once: the running connector's configuration holds the agent as the
 * file now says, which every part reads at use (a turn's admission, the report). A session
 * already open with an agent turned off ends with its Thread; no new turn starts on it.
 */
export class RuntimeAgentControl implements AgentControl {
  private reporter: CapabilityReporter | null = null;
  /** Each login open in the browser, until it ends, the agent is turned off or the connector stops. */
  private readonly signingIn = new Map<string, AccountChange>();
  /** Each sign-out while it runs; one agent has at most one sign-in or sign-out at a time. */
  private readonly signingOut = new Map<string, AccountChange>();
  /** Why each agent's last sign-in or sign-out failed, until its next one starts, also after a restart. */
  private readonly accountFailures: AccountChangeFailures;
  /** Per failure recorded in this run, the reporter's observation clock when it was. */
  private readonly failedAt = new Map<string, number>();
  private stopping = false;

  constructor(private readonly input: RuntimeAgentControlInput) {
    this.accountFailures = new AccountChangeFailures(input.serverDirectory, input.logger);
  }

  /**
   * Once attached, every change the reporter finds can start a chosen program's download, and
   * ends a failed sign-in or sign-out its check now finds resolved.
   */
  attach(reporter: CapabilityReporter): void {
    this.reporter = reporter;
    reporter.onChange(() => {
      this.downloadChosenPrograms();
      this.forgetResolvedFailures(reporter);
    });
  }

  /**
   * A failure ends once a check started after it finds what the failed operation meant to reach,
   * also when the person reached it some other way, such as a login in a terminal. Kept, it would
   * come back with the next outage or outside sign-out, and after a restart (Sol round 3). A
   * status found before the failure says nothing about it (Sol round 4): one restored at start
   * counts from 0, before every check of this run.
   */
  private forgetResolvedFailures(reporter: CapabilityReporter): void {
    for (const agentId of Object.keys(this.input.configuration.agents)) {
      const failure = this.accountFailures.of(agentId);
      if (failure === null || reporter.agentStatusObservedFrom(agentId) <= (this.failedAt.get(agentId) ?? 0)) continue;
      if (reporter.agentStatus(agentId).status === intendedStatusOf(failure)) this.recordAccountChange(agentId, null);
    }
  }

  /**
   * Starts downloading each bundled program the PC owner chose that isn't here yet (Johannes,
   * 27 Oct: ticked at setup, it comes with the connector). A failed one waits for Download.
   * Agents that share a program share its one download (BA10-04).
   */
  downloadChosenPrograms(): void {
    for (const [agentId, agent] of Object.entries(this.input.configuration.agents)) {
      const pinned = agent === undefined ? null : this.pinnedFor(agentId);
      if (agent === undefined || pinned === null || this.input.downloads.status(pinned).state !== "idle") continue;
      if (downloadsByItself(agent, this.reporter?.agentProgram(agentId) ?? null)) this.downloadProgram(agentId);
    }
  }

  entries(): AgentPageEntry[] {
    const { agents } = this.input.configuration;
    const ids = [...new Set([...Object.keys(builtInAgents), ...Object.keys(agents), ...this.configuredAgentIds()])].sort();
    return ids.map((agentId): AgentPageEntry => {
      const agent = agents[agentId];
      if (agent === undefined) {
        return {
          agent_id: agentId, title: null, state: "off", detail: null, signing_in: false, hint: null, version: null, program_missing: null, install_url: null,
          compatibility: null, compatibility_detail: null, program_path: null, ownership: null, adapter: null, program: null, permission: null,
        };
      }
      const status = this.reporter?.agentStatus(agentId) ?? { status: "failed" as const, detail: "Still starting.", title: null };
      const program = this.reporter?.agentProgram(agentId) ?? null;
      const programMissing = programMissingOf(program);
      return {
        agent_id: agentId,
        title: status.title ?? program?.program.name ?? null,
        state: status.status,
        // The state, or the missing program (O-3), says what is wrong; only a failure, or an
        // agent DMW knows no program for, needs the connector's own words (F122).
        detail: status.status === "failed" || (status.status === "not_installed" && programMissing === null) ? status.detail : null,
        signing_in: this.signingIn.has(agentId),
        hint: (status.status === "not_installed" ? agent.install_hint : agent.login_hint) ?? null,
        version: program?.kind === "found" ? program.version : null,
        program_missing: programMissing,
        install_url: offersInstallPage(program) ? (program?.program.installUrl ?? null) : null,
        ...compatibilityOf(this.reporter?.agentCompatibility(agentId) ?? null),
        program_path: program?.kind === "found" ? (program.identity?.realPath ?? program.path) : null,
        ownership: program?.kind === "found" ? program.ownership : null,
        adapter: this.reporter?.agentAdapter(agentId) ?? null,
        program: this.programEntry(agentId, program),
        permission: this.permissionEntry(agentId),
      };
    });
  }

  /** The agent's own permission modes and the one chosen here, once a session offered them (TA-3). */
  private permissionEntry(agentId: string): AgentPageEntry["permission"] {
    const modes = this.reporter?.agentPermissionModes(agentId) ?? [];
    const agent = this.input.configuration.agents[agentId];
    return modes.length === 0 || agent === undefined ? null : { chosen: agent.permission_mode ?? null, modes, never_asks: neverAskingModeOf(agent) };
  }

  /** Only a mode the agent itself offered is written: the choice is always one of its own levels. */
  setPermissionMode(agentId: string, mode: string): boolean {
    if (this.input.configuration.agents[agentId] === undefined || !(this.reporter?.agentPermissionModes(agentId) ?? []).some((offered) => offered.value === mode)) return false;
    try {
      // Also when the file says so already: a connector run for another server may have written it.
      this.apply(agentId, new ConfigurationWriter(this.input.configurationFile).setAgentPermissionMode(agentId, mode).agent);
      return true;
    } catch (error) {
      if (!(error instanceof ConfigurationError)) throw error;
      this.input.logger.log("warn", "agent_permission_mode_refused", { agent_id: agentId, problem: error.message });
      return false;
    }
  }

  agentsAtOnce(): AgentsAtOnce {
    return this.input.configuration.limits.agents_at_once;
  }

  /** The running limits object is the one the slot registry reads at each check, so it applies at once (CN-14). */
  setAgentsAtOnce(value: AgentsAtOnce): boolean {
    try {
      if (new ConfigurationWriter(this.input.configurationFile).setAgentsAtOnce(value) === "unchanged" && this.agentsAtOnce() === value) return true;
      this.input.configuration.limits.agents_at_once = value;
      this.input.logger.log("info", "agents_at_once_set", { agents_at_once: value });
      this.reporter?.reportedStateChanged();
      return true;
    } catch (error) {
      if (!(error instanceof ConfigurationError)) throw error;
      this.input.logger.log("warn", "agents_at_once_refused", { problem: error.message });
      return false;
    }
  }

  /** Both programs side by side, for an agent that has the choice. */
  private programEntry(agentId: string, check: AgentProgramCheck | null): AgentProgramChoiceEntry | null {
    if (check?.program.bundledPackage == null) return null;
    const pinned = check.bundled === null ? null : this.pinnedFor(agentId);
    const download = pinned === null ? null : this.input.downloads.status(pinned);
    return {
      choice: check.choice,
      bundled: check.bundled === null || pinned === null ? null : {
        ...check.bundled,
        // The registry is asked only for a program this connector would download.
        size_bytes: check.bundled.downloadable && !check.bundled.present ? this.input.downloads.sizeOf(pinned) : null,
        download: download?.state ?? "idle",
        received_bytes: download?.receivedBytes ?? 0,
        problem: download?.problem ?? null,
      },
      own: check.installed,
    };
  }

  setProgram(agentId: string, program: "bundled" | "own"): boolean {
    const agent = this.input.configuration.agents[agentId];
    if (agent === undefined || agentProgramOf(agent)?.bundledPackage == null) return false;
    try {
      // As the same read of the file says: an agent another connector on this PC turned off is not switched.
      const switchable = (current: AgentConfiguration | undefined): current is AgentConfiguration => current !== undefined && agentProgramOf(current)?.bundledPackage != null;
      const saved = new ConfigurationWriter(this.input.configurationFile).setAgentProgram(agentId, program, switchable);
      if (!switchable(saved.agent)) return false;
      // Unchanged in the file but not here: another connector on this PC saved it; this one runs it now too.
      if (saved.change === "changed" || agent.program !== program) this.apply(agentId, saved.agent);
      return true;
    } catch (error) {
      if (!(error instanceof ConfigurationError)) throw error;
      this.input.logger.log("warn", "agent_program_refused", { agent_id: agentId, problem: error.message });
      return false;
    }
  }

  /**
   * The PC owner's "Use the tested program" from the app (ADR-0046 D-5): the agent runs the
   * program this release pins, through the page's own switch, and it is fetched if it isn't
   * here. Never another version, and the person's own install is never touched (27 Oct).
   * A refusal changes nothing.
   */
  useTestedProgram(agentId: string): AgentProgramChoice {
    // The report says only whether the pinned program is here or can be fetched; the choice is
    // the saved one, which the switch reads and this connector then runs.
    const bundled = this.stopping ? null : (this.reporter?.agentProgram(agentId)?.bundled ?? null);
    const pinned = this.pinnedFor(agentId);
    if (bundled === null || pinned === null) return "not_available";
    // Not here and not to be fetched: refused before anything is switched.
    if (!bundled.present && (!bundled.downloadable || lacksItsProgram(pinned))) return "not_available";
    if (!this.setProgram(agentId, "bundled")) return "not_available";
    // Saved from here on: the answer says the state now, never "nothing changed".
    const fetching = this.pinnedFor(agentId);
    const here = (): boolean => fetching !== null && pinnedProgramPath(fetching) !== null;
    if (bundled.present || here()) return "switched";
    // Not here: this press fetches it, again after a failed download.
    if (this.startDownload(agentId)) return "downloading";
    // None started: one runs, or one finished meanwhile. A chosen bundled program the connector
    // fetches by itself in any case (`downloadsByItself`).
    return here() ? "switched" : "downloading";
  }

  /**
   * Points the agent at the program the PC owner chose ("Choose the program…", 4 Nov), which
   * then runs as their own install; `null` lets the connector find it again. Only a file named
   * as the program is written (`chosenProgramPath`), under the variable its adapter reads.
   */
  setProgramPath(agentId: string, given: string | null): boolean {
    const agent = this.input.configuration.agents[agentId];
    const program = agent === undefined ? null : agentProgramOf(agent);
    if (program === null || program.pathVariable === null) return false;
    const chosen = given === null ? null : chosenProgramPath(program, given);
    if (given !== null && chosen === null) return false;
    try {
      const saved = new ConfigurationWriter(this.input.configurationFile).setAgentProgramPath(agentId, program.pathVariable, chosen);
      if (saved.change === "changed") this.apply(agentId, saved.agent);
      return true;
    } catch (error) {
      if (!(error instanceof ConfigurationError)) throw error;
      this.input.logger.log("warn", "agent_program_path_refused", { agent_id: agentId, problem: error.message });
      return false;
    }
  }

  downloadProgram(agentId: string): boolean {
    const agent = this.input.configuration.agents[agentId];
    const check = this.reporter?.agentProgram(agentId) ?? null;
    const reporter = this.reporter;
    if (this.stopping || agent === undefined || reporter === null || check?.choice !== "bundled" || check.bundled?.downloadable !== true || check.bundled.present) return false;
    return this.startDownload(agentId);
  }

  /** The agent's pinned program through the one download owner, which never runs one destination twice. */
  private startDownload(agentId: string): boolean {
    const reporter = this.reporter;
    const pinned = this.pinnedFor(agentId);
    if (reporter === null || pinned === null) return false;
    return this.input.downloads.start(pinned, () => {
      // Every agent that runs this program sees it arrive, not only the one that asked.
      for (const sharing of Object.keys(this.input.configuration.agents)) {
        if (this.pinnedFor(sharing)?.folder !== pinned.folder) continue;
        void reporter.recheckAgent(sharing).catch(() => { this.input.logger.log("error", "agent_recheck_failed", { agent_id: sharing }); });
      }
    });
  }

  /** The download of the running agent's bundled program, as a packaged connector installs it; `null` when it has none. */
  private pinnedFor(agentId: string): PinnedDownload | null {
    const agent = this.input.configuration.agents[agentId];
    const program = agent === undefined ? null : agentProgramOf(agent);
    const bundled = program === null ? null : bundledProgramOf(program, this.input.signIn.dataDirectory);
    return bundled === null ? null : pinnedDownloadOf(bundled);
  }

  signIn(agentId: string): AgentSignInStart {
    const agent = this.input.configuration.agents[agentId];
    const reporter = this.reporter;
    if (this.stopping || agent === undefined || reporter === null) return "not_available";
    if (this.signingIn.has(agentId) || this.signingOut.has(agentId)) return "already_open";
    this.recordAccountChange(agentId, null);
    const cancel = new AbortController();
    const logger = this.input.logger;
    logger.log("info", "agent_sign_in_started", { agent_id: agentId });
    const ended = signInAgent(agentId, agent, { ...this.input.signIn, presentation: "background", loginTimeoutMilliseconds, signal: cancel.signal })
      .then(async (outcome) => {
        logger.log(outcome.kind === "finished" ? "info" : "warn", "agent_sign_in_ended", { agent_id: agentId, outcome: outcome.kind });
        this.recordAccountChange(agentId, signInFailureOf(outcome));
        // A connector that stops probes nothing more.
        if (!this.stopping) await reporter.recheckAgent(agentId);
      })
      .catch(() => {
        // Its adapter did not start.
        logger.log("error", "agent_sign_in_failed", { agent_id: agentId });
        this.recordAccountChange(agentId, "sign_in_failed");
      })
      .finally(() => { this.signingIn.delete(agentId); });
    this.signingIn.set(agentId, { cancel, ended });
    return "started";
  }

  /**
   * Signs the agent out of the login its turns use, in the background, as the person asked in
   * the web app (IM-CONNECTORS): its own sign-out (`signOutAgent`), then a fresh check, which
   * reports it signed out. `change_account` then starts its own login for the other account,
   * the one `signIn` starts, only once it signed out. An agent on the person's own login shares
   * it with everything else on this PC, so it is signed out only when the request says the
   * person was told that (`own_login`).
   */
  signOut(request: AgentSignOutRequest): AgentSignOutStart {
    const agentId = request.agent_id;
    const agent = this.input.configuration.agents[agentId];
    const reporter = this.reporter;
    if (this.stopping || agent === undefined || reporter === null) return "not_available";
    if (this.signingIn.has(agentId) || this.signingOut.has(agentId)) return "busy";
    if (effectiveAgentSetup(agent) === "extend" && request.own_login !== true) return "own_login";
    this.recordAccountChange(agentId, null);
    const cancel = new AbortController();
    const logger = this.input.logger;
    logger.log("info", "agent_sign_out_started", { agent_id: agentId, action: request.action });
    const { dataDirectory, connectorVersion, initializeTimeoutMilliseconds } = this.input.signIn;
    const ended = signOutAgent(agentId, agent, { dataDirectory, connectorVersion, initializeTimeoutMilliseconds, signOutTimeoutMilliseconds, signal: cancel.signal })
      .then(async (outcome) => {
        logger.log(outcome.kind === "signed_out" ? "info" : "warn", "agent_sign_out_ended", { agent_id: agentId, outcome: outcome.kind });
        // A connector that stops probes nothing more, and an agent turned off signs in no further.
        if (this.stopping || cancel.signal.aborted) return;
        this.recordAccountChange(agentId, signOutFailureOf(outcome));
        await reporter.recheckAgent(agentId);
        if (request.action !== "change_account" || outcome.kind !== "signed_out") return;
        // Its login for the other account; `signIn` starts none once the connector stops or the agent is off.
        this.signingOut.delete(agentId);
        this.signIn(agentId);
      })
      .catch(() => {
        logger.log("error", "agent_sign_out_failed", { agent_id: agentId });
        this.recordAccountChange(agentId, "sign_out_failed");
      })
      .finally(() => { if (this.signingOut.get(agentId)?.cancel === cancel) this.signingOut.delete(agentId); });
    this.signingOut.set(agentId, { cancel, ended });
    return "started";
  }

  /** Why the agent's last sign-in or sign-out failed, for the report (IM-CONNECTORS); `null` when none did or the next one started. */
  accountChangeFailed(agentId: string): AccountChangeFailure | null {
    return this.accountFailures.of(agentId);
  }

  /** Keeps why the agent's sign-in or sign-out failed, or that none did, and has the report follow. */
  private recordAccountChange(agentId: string, failure: AccountChangeFailure | null): void {
    if (failure !== null) this.failedAt.set(agentId, this.reporter?.observationMark() ?? 0);
    if (this.accountFailures.record(agentId, failure)) this.reporter?.reportedStateChanged();
  }

  setEnabled(agentId: string, enabled: boolean): boolean {
    if (!isBuiltInAgent(agentId) && !this.configuredAgentIds().includes(agentId)) return false;
    // An agent turned off signs in no further.
    if (!enabled) {
      this.signingIn.get(agentId)?.cancel.abort();
      this.signingOut.get(agentId)?.cancel.abort();
    }
    try {
      const saved = new ConfigurationWriter(this.input.configurationFile).setAgentEnabled(agentId, enabled);
      if (saved.change === "changed") this.apply(agentId, saved.agent);
      return true;
    } catch (error) {
      if (!(error instanceof ConfigurationError)) throw error;
      this.input.logger.log("warn", "agent_enable_refused", { agent_id: agentId, problem: error.message });
      return false;
    }
  }

  /**
   * "Check again" (O-3): first takes in the PATH Windows now gives a new program, so a program
   * installed while the connector ran is found (4 Nov), then looks for every agent's program
   * again. A PATH that can't be read leaves the connector's as it was; a connector that stopped
   * meanwhile looks for nothing more.
   */
  checkAgain(): void {
    const reporter = this.reporter;
    if (this.stopping || reporter === null) return;
    const logger = this.input.logger;
    logger.log("info", "agents_check_again");
    void (this.input.takeInSystemPath ?? takeInSystemPath)()
      .then((added) => { if (added.length > 0) logger.log("info", "path_taken_in", { folders_added: added.length }); }, () => { logger.log("warn", "path_not_taken_in"); })
      .then(() => (this.stopping ? undefined : reporter.recheckAgents()))
      .catch(() => { logger.log("error", "agents_check_again_failed"); });
  }

  /** Ends every login still open and waits until they are gone; the connector stops. The runtime stops the downloads. */
  async stop(): Promise<void> {
    this.stopping = true;
    const open = [...this.signingIn.values(), ...this.signingOut.values()];
    for (const login of open) login.cancel.abort();
    await Promise.all(open.map((login) => login.ended));
  }

  /** Every agent connector.toml names, turned off ones too, so the owner can turn them on again. */
  private configuredAgentIds(): string[] {
    try {
      return new ConfigurationWriter(this.input.configurationFile).configuredAgentIds();
    } catch (error) {
      if (!(error instanceof ConfigurationError)) throw error;
      return [];
    }
  }

  /** Takes the agent as the writer saved it into the running configuration, and checks it again; the file is not read again. */
  private apply(agentId: string, agent: AgentConfiguration | undefined): void {
    const { agents } = this.input.configuration;
    if (agent === undefined) Reflect.deleteProperty(agents, agentId);
    else agents[agentId] = agent;
    this.input.logger.log("info", "agent_turned", { agent_id: agentId, on: agent !== undefined });
    void this.reporter?.recheckAgent(agentId).catch(() => { this.input.logger.log("error", "agent_recheck_failed", { agent_id: agentId }); });
  }
}

function compatibilityOf(compatibility: AgentCompatibility | null): Pick<AgentPageEntry, "compatibility" | "compatibility_detail"> {
  if (compatibility === null) return { compatibility: null, compatibility_detail: null };
  return { compatibility: compatibility.state, compatibility_detail: compatibility.state === "compatible" ? null : compatibility.reason };
}

/** What the failed operation meant to reach: signed out after a sign-out, signed in after a sign-in. */
function intendedStatusOf(failure: AccountChangeFailure): AgentReport["status"] {
  return failure === "sign_out_unsupported" || failure === "sign_out_failed" ? "not_logged_in" : "ready";
}

/** Why a sign-in failed, in the report's words; `null` when it finished or was ended early on purpose. */
function signInFailureOf(outcome: SignInOutcome): AccountChangeFailure | null {
  if (outcome.kind === "finished") return null;
  if (outcome.kind === "no_method") return "sign_in_unsupported";
  return outcome.cause === "cancelled" ? null : outcome.cause === "timed_out" ? "sign_in_timed_out" : "sign_in_failed";
}

/** Why a sign-out failed, in the report's words; `null` when it signed out. */
function signOutFailureOf(outcome: SignOutOutcome): AccountChangeFailure | null {
  return outcome.kind === "signed_out" ? null : outcome.kind === "no_method" ? "sign_out_unsupported" : "sign_out_failed";
}
