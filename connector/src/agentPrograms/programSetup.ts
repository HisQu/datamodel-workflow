import { agentProgramOf, type AgentProgram } from "../config/agentCatalogue.js";
import { ConfigurationWriter } from "../config/configurationWriter.js";
import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import { bundledOfferOf, installedProgramPath, type ProgramChoice } from "./agentPrograms.js";
import { pinnedDownloadSize } from "../packaged/pinnedDownloads.js";
import { bundledProgramOf, pinnedDownloadOf, type BundledProgram } from "./bundledPrograms.js";
import trayTexts from "../locales/tray.json" with { type: "json" };
import { connectorLanguageOf } from "../locales/language.js";

/** The offer as the tray reads it from `dmw-connector agents offer`. */
export const setupOfferFormat = "dmw-connector-agent-offer/1";

/**
 * A bundled program the connector's setup offers to download with the connector (Johannes,
 * 27 Oct: "it should come at the same place as the connector and be an opt out"). It starts
 * ticked; where the person's own install is already on the PC, their own is chosen instead.
 */
export interface SetupOfferAgent {
  readonly agent_id: string;
  readonly name: string;
  readonly version: string;
  /** The download's size as the registry announced it; `null` when it couldn't be asked. */
  readonly size_bytes: number | null;
  /** The person's own install, where the connector found one. */
  readonly own_path: string | null;
  /** What the setup chooses unless the person says otherwise. */
  readonly proposed: ProgramChoice;
  /** The question the setup asks, in the connector's words; `null` where it asks none, because the person's own is chosen. */
  readonly question: string | null;
}

export interface SetupOffer {
  readonly format: typeof setupOfferFormat;
  readonly agents: readonly SetupOfferAgent[];
}

/**
 * Where the setup's questions are asked: by the tray, whose menu can change the answer later,
 * or in a terminal (`agents setup`, which the Linux and macOS install script runs), where the
 * PC's page can.
 */
export type SetupPresentation = "tray" | "terminal";

/** One answer of the setup: the program the person chose for an agent. */
export interface SetupChoice {
  readonly agentId: string;
  readonly program: ProgramChoice;
}

/**
 * What the setup offers: each agent that is on, whose program nobody chose yet, and whose
 * bundled program this packaged connector would download. A run from source has its bundled
 * programs with its packages and offers none.
 */
export async function programSetupOffer(
  configuration: ConnectorConfiguration,
  dataDirectory: string,
  options: {
    readonly fetch?: typeof fetch;
    readonly environment?: NodeJS.ProcessEnv;
    /** The file system's root that install places are under: `/` by default, a fictional one in tests. */
    readonly root?: string;
    /** The bundled program for this PC; the connector's lockfile's by default, a packaged one in tests. */
    readonly bundledProgram?: (program: AgentProgram) => BundledProgram | null;
    /** The tray's words by default. */
    readonly presentation?: SetupPresentation;
  } = {},
): Promise<SetupOffer> {
  const bundledProgramFor = options.bundledProgram ?? ((program: AgentProgram) => bundledProgramOf(program, dataDirectory));
  const offered = await Promise.all(
    Object.entries(configuration.agents).map(async ([agentId, agent]): Promise<SetupOfferAgent | null> => {
      const program = agent === undefined ? null : agentProgramOf(agent);
      if (agent === undefined || program?.bundledPackage == null || agent.program !== undefined) return null;
      const pinned = bundledProgramFor(program);
      const bundled = pinned === null ? null : bundledOfferOf(pinned, dataDirectory);
      if (pinned === null || bundled === null || !bundled.downloadable || bundled.present) return null;
      const ownPath = installedProgramPath(agent, program, options.environment, process.platform, options.root);
      const sizeBytes = await pinnedDownloadSize(pinnedDownloadOf(pinned), options.fetch).catch(() => null);
      return {
        agent_id: agentId,
        name: program.name,
        version: bundled.version,
        size_bytes: sizeBytes,
        own_path: ownPath,
        proposed: ownPath === null ? "bundled" : "own",
        question: ownPath === null ? setupQuestion(program, sizeBytes, options.presentation ?? "tray") : null,
      };
    }),
  );
  return { format: setupOfferFormat, agents: offered.filter((agent) => agent !== null).sort((a, b) => a.agent_id.localeCompare(b.agent_id)) };
}

function setupQuestion(program: AgentProgram, sizeBytes: number | null, presentation: SetupPresentation): string {
  const about = `${program.name} is ${program.about}. DMW runs your turns with it on this PC.`;
  const size = sizeBytes === null ? "" : ` (${String(Math.max(1, Math.round(sizeBytes / 1e6)))} MB)`;
  const download = `Download ${program.name} with the connector${size}?`;
  return presentation === "tray"
    ? trayTexts[connectorLanguageOf(new Intl.DateTimeFormat().resolvedOptions().locale)].downloadAgent.replace("{agent}", program.name).replace("{size}", size)
    : `${about} You can change this later on this PC's page in DMW.\n${download}`;
}

/**
 * The setup's choices from its offer, as the tray makes them (`agent_offer.rs`): the person's
 * answer where a question is asked, Download meaning the bundled program, the connector's
 * proposal elsewhere. Without anyone to ask (`ask` is `null`), an asked agent stays unchosen,
 * so its program waits for Download on the PC's page.
 */
export async function setupChoicesFromOffer(offer: SetupOffer, ask: ((question: string) => Promise<boolean>) | null): Promise<SetupChoice[]> {
  const choices: SetupChoice[] = [];
  for (const agent of offer.agents) {
    if (agent.question === null) choices.push({ agentId: agent.agent_id, program: agent.proposed });
    else if (ask !== null) choices.push({ agentId: agent.agent_id, program: (await ask(agent.question)) ? "bundled" : "own" });
  }
  return choices;
}

/**
 * The setup's answers as `pair --program` takes them (`<agent>=bundled` or `<agent>=own`),
 * each for an agent that is on and has the choice. Checked before pairing, so a wrong one
 * changes nothing.
 */
export function setupChoicesOf(configuration: ConnectorConfiguration, answers: readonly string[]): SetupChoice[] {
  return answers.map((answer) => {
    const match = /^([A-Za-z0-9_-]{1,64})=(bundled|own)$/.exec(answer);
    const agentId = match?.[1];
    const program = match?.[2];
    if (agentId === undefined || (program !== "bundled" && program !== "own")) throw new SetupChoiceError(`--program takes <agent>=bundled or <agent>=own, not ${answer}.`);
    const agent = configuration.agents[agentId];
    if (agent === undefined || agentProgramOf(agent)?.bundledPackage == null) throw new SetupChoiceError(`${agentId} is not an agent with a bundled program on this PC.`);
    return { agentId, program };
  });
}

/**
 * Writes the setup's answers to connector.toml through its one writer, once the PC is paired.
 * A chosen bundled program is then downloaded by the running connector (`downloadsByItself`).
 */
export function applySetupChoices(configurationFile: string, choices: readonly SetupChoice[]): void {
  const writer = new ConfigurationWriter(configurationFile);
  for (const { agentId, program } of choices) writer.setAgentProgram(agentId, program);
}

export class SetupChoiceError extends Error {
  override readonly name = "SetupChoiceError";
}
