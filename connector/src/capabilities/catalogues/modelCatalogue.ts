import fs from "node:fs";
import { createRequire } from "node:module";

import type { AgentConfiguration, ModelCatalogue } from "../../config/generated/connectorConfiguration.js";
import { boundedOutput } from "../../childProcess/boundedOutput.js";
import { protocolTimestamp } from "../../protocol/identifiers.js";
import { adapterEnvironment, adapterLaunch, codexAdapter, resolveAdapterPackage } from "../../routes/acp/adapterLaunch.js";
import { environmentValue } from "../../routes/acp/agentEnvironment.js";
import type { FoundFact } from "../facts/capabilityFacts.js";
import { codexModelCatalogue, type CatalogueParse } from "./codexModels.js";

/** What reading an agent's model catalogue gave (capabilities.md CAP-1, `reported`). */
export type ModelCatalogueRead =
  | { readonly kind: "none" }
  | { readonly kind: "failed" }
  /** `rejected`: rows the format's parser refused, counted with the report's own checks (R3-6). */
  | { readonly kind: "read"; readonly facts: readonly FoundFact[]; readonly rejected: number; readonly readAt: string };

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
 * program prints one. codex-acp's sessions run `CODEX_PATH`, or else the `@openai/codex`
 * it depends on with the connector's Node; the catalogue comes from the same program and
 * configuration folder (`CODEX_HOME`), so it lists what those sessions offer.
 */
export function modelCatalogueOf(agent: AgentConfiguration, environment: NodeJS.ProcessEnv): CatalogueCommand | null {
  const configured = (catalogue: ModelCatalogue): CatalogueCommand => ({ catalogue, label: catalogueLabel(catalogue) });
  if (agent.model_catalogue !== undefined) return configured(agent.model_catalogue);
  if (agent.adapter !== codexAdapter) return null;
  const codexPath = environmentValue(environment, "CODEX_PATH");
  if (codexPath !== undefined) return configured({ command: [codexPath, "debug", "models"], format: "codex_models" });
  const bundled = bundledCodexScript();
  if (bundled === null) return null;
  return { catalogue: { command: [process.execPath, bundled, "debug", "models"], format: "codex_models" }, label: "codex_models catalogue of the codex bundled with codex-acp" };
}

function bundledCodexScript(): string | null {
  const adapter = resolveAdapterPackage(codexAdapter);
  if (adapter === null) return null;
  try {
    return createRequire(adapter.binPath).resolve("@openai/codex/bin/codex.js");
  } catch {
    return null;
  }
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
    return { kind: "failed" };
  }
  const found = modelCatalogueOf(agent, environment);
  if (found === null) return { kind: "none" };
  const { catalogue, label } = found;
  let output: string | null;
  try {
    output = await boundedOutput(adapterLaunch(catalogue.command, options.dataDirectory, environment), {
      timeoutMilliseconds: options.timeoutMilliseconds,
      maximumBytes: maximumCatalogueBytes,
    });
  } catch {
    return { kind: "failed" };
  }
  if (output === null) return { kind: "failed" };
  // Output that is not a catalogue at all is a failed read, not an empty catalogue.
  const parsed = formats[catalogue.format](output, label);
  if (parsed.kind === "malformed") return { kind: "failed" };
  return { kind: "read", facts: parsed.facts, rejected: parsed.rejected, readAt: protocolTimestamp() };
}

/**
 * The format and the program's name: arguments may hold a secret and folders a local path,
 * so neither reaches the server (CAP-2 "Report").
 */
function catalogueLabel(catalogue: ModelCatalogue): string {
  const name = (catalogue.command[0].split(/[\\/]/).pop() ?? "").replace(/\.(exe|cmd|bat)$/i, "");
  return `${catalogue.format} catalogue of ${name}`;
}
