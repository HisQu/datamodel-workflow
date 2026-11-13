import fs from "node:fs";

import type { AgentConfiguration, ModelCatalogue } from "../../config/generated/connectorConfiguration.js";
import { boundedRun, type BoundedRun } from "../../childProcess/boundedOutput.js";
import { protocolTimestamp } from "../../protocol/identifiers.js";
import type { ModelCatalogueReport, OfferedModel } from "../../protocol/messages.js";
import { adapterEnvironment, adapterLaunch, codexAdapter } from "../../routes/acp/adapterLaunch.js";
import { environmentValue } from "../../childProcess/environment.js";
import type { FoundFact } from "../facts/capabilityFacts.js";
import { codexModelCatalogue, type CatalogueParse } from "./codexModels.js";

/** Why a catalogue was not read, in the protocol's safe words: never its output, stderr or a path. */
export type CatalogueFailureCause = NonNullable<ModelCatalogueReport["cause"]>;

/** The English line for the connector's log and console: the cause, then what to do (#203). */
export const catalogueFailureLines: Readonly<Record<CatalogueFailureCause, string>> = {
  not_started: "Its program did not start. Check the agent's program on the PC's page.",
  timed_out: "Its program did not answer in time. Its LLMs are listed once a session opens.",
  no_catalogue: "Its program printed no catalogue. Its LLMs are listed once a session opens.",
};

/** What reading an agent's model catalogue gave (capabilities.md CAP-1, `reported`). */
export type ModelCatalogueRead =
  | { readonly kind: "none" }
  | { readonly kind: "failed"; readonly cause: CatalogueFailureCause }
  /** `rejected`: rows the format's parser refused, counted with the report's own checks (R3-6). */
  | { readonly kind: "read"; readonly facts: readonly FoundFact[]; readonly models: readonly OfferedModel[]; readonly rejected: number; readonly readAt: string };

export interface ModelCatalogueOptions {
  readonly dataDirectory: string;
  readonly timeoutMilliseconds: number;
}

/** A catalogue is a list of models; more than this is not one. */
const maximumCatalogueBytes = 8 * 1024 * 1024;

const formats: Readonly<Record<ModelCatalogue["format"], (output: string, evidence: string) => CatalogueParse>> = {
  codex_models: codexModelCatalogue,
};

export interface CatalogueCommand {
  readonly catalogue: ModelCatalogue;
  /** What the evidence names: the format and the program's name, never an argument or a folder. */
  readonly label: string;
}

/**
 * The catalogue to read: the configured one, else the pinned adapter's own where its
 * program prints one. codex-acp's sessions run `CODEX_PATH`, the person's Codex (O-3); the
 * catalogue comes from the same program and configuration folder (`CODEX_HOME`), so it lists
 * what those sessions offer.
 */
export function modelCatalogueOf(agent: AgentConfiguration, environment: NodeJS.ProcessEnv): CatalogueCommand | null {
  const configured = (catalogue: ModelCatalogue): CatalogueCommand => ({ catalogue, label: catalogueLabel(catalogue) });
  if (agent.model_catalogue !== undefined) return configured(agent.model_catalogue);
  if (agent.adapter !== codexAdapter) return null;
  const codexPath = environmentValue(environment, "CODEX_PATH");
  return codexPath === undefined ? null : configured({ command: [codexPath, "debug", "models"], format: "codex_models" });
}

/**
 * Runs the agent's catalogue command once, read only, with the agent's own environment and
 * within the agent's start time limit. It sends no prompt and opens no session (CN-4).
 */
export async function readModelCatalogue(agentId: string, agent: AgentConfiguration, options: ModelCatalogueOptions): Promise<ModelCatalogueRead> {
  let environment: NodeJS.ProcessEnv;
  try {
    fs.mkdirSync(options.dataDirectory, { recursive: true });
    environment = adapterEnvironment(agentId, agent, options.dataDirectory);
  } catch {
    return { kind: "failed", cause: "not_started" };
  }
  const found = modelCatalogueOf(agent, environment);
  if (found === null) return { kind: "none" };
  const { catalogue, label } = found;
  let run: BoundedRun;
  try {
    run = await boundedRun(adapterLaunch(catalogue.command, options.dataDirectory, environment), {
      timeoutMilliseconds: options.timeoutMilliseconds,
      maximumBytes: maximumCatalogueBytes,
    });
  } catch {
    // `adapterLaunch` found no such program.
    return { kind: "failed", cause: "not_started" };
  }
  if (run.kind !== "printed") return { kind: "failed", cause: run.kind === "not_started" || run.kind === "timed_out" ? run.kind : "no_catalogue" };
  // Output that is not a catalogue at all is a failed read, not an empty catalogue.
  const parsed = formats[catalogue.format](run.output, label);
  if (parsed.kind === "malformed") return { kind: "failed", cause: "no_catalogue" };
  return { kind: "read", facts: parsed.facts, models: parsed.models, rejected: parsed.rejected, readAt: protocolTimestamp() };
}

/**
 * The format and the program's name: arguments may hold a secret and folders a local path,
 * so neither reaches the server (CAP-2 "Report").
 */
function catalogueLabel(catalogue: ModelCatalogue): string {
  const name = (catalogue.command[0].split(/[\\/]/).pop() ?? "").replace(/\.(exe|cmd|bat)$/i, "");
  return `${catalogue.format} catalogue of ${name}`;
}
