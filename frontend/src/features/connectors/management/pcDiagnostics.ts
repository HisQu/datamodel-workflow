import type { ListedConnector } from "../../../api/connectorsApi";
import type { ReportedAgent, ReportedApiRoute } from "../../../api/connectorStatus";
import { reportedVersion } from "./connectorUpdate";

/** A release version as connectors, GTA and agent programs name them; only its numeric core is copied, since a suffix is free text. */
const releaseVersion = /^([0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6})(?:[-+][0-9A-Za-z.-]{1,40})?$/;
/** Node's names for the systems and architectures a connector runs on. */
const systems = new Set(["win32", "darwin", "linux"]);
const architectures = new Set(["x64", "arm64", "ia32", "arm"]);

const checked = (value: string | null, allowed: (value: string) => boolean): string =>
  value !== null && allowed(value) ? value : "unknown";
const version = (value: string | null): string =>
  (value === null ? null : releaseVersion.exec(value)?.[1]) ?? "unknown";

/**
 * What "Copy diagnostics" puts on the clipboard for an issue (ADR-0046 D-4, #207): versions, the
 * system, programs and reason codes, in one fixed English form. Only closed forms leave: agents
 * and API routes are numbered, since their IDs are names the PC's owner chose; a version keeps only
 * its numeric core, and one or a system in another form is `unknown`. Never a name, path, address, key or what the connector
 * or an agent wrote in words; the raw text stays on the PC's own page.
 */
export function pcDiagnosticsText(connector: ListedConnector): string {
  const { device, status } = connector;
  const system = `${checked(device.platformOs, (os) => systems.has(os))}-${checked(device.platformArch, (arch) => architectures.has(arch))}`;
  const lines = [`DMW connector ${version(reportedVersion(connector))} on ${system}`];
  if (status.reportReceivedAt === null) return [...lines, "no report yet"].join("\n");
  lines.push(`${status.online ? "online" : "offline"}, report ${status.reportReceivedAt}`);
  // The revision is a Git commit's hexadecimal ID by the protocol's own form.
  if (status.gta !== null)
    lines.push(`GTA ${version(status.gta.version)}${status.gta.revision === null ? "" : ` (${status.gta.revision})`}`);
  if (status.agentsAtOnce !== null) lines.push(`agents at once: ${String(status.agentsAtOnce)}`);
  return [...lines, ...status.agents.map(agentLine), ...status.apiRoutes.map(routeLine)].join("\n");
}

function agentLine(agent: ReportedAgent, index: number): string {
  const parts: string[] = [agent.status];
  if (agent.unavailableBecause !== null) parts.push(`unavailable: ${agent.unavailableBecause}`);
  const { program, catalogue } = agent;
  if (program !== null) {
    const tested =
      program.testedVersion === null
        ? "none tested"
        : `tested ${version(program.testedVersion)}${program.testedPresent ? "" : " (not downloaded)"}`;
    parts.push(`program ${program.choice} ${version(program.version)}, ${tested}`);
  }
  if (catalogue !== null)
    parts.push(`catalogue ${catalogue.state}${catalogue.cause === null ? "" : ` (${catalogue.cause})`}`);
  return `agent ${String(index + 1)}: ${[...parts, ...leftOut(agent.omittedFacts)].join("; ")}`;
}

function routeLine(route: ReportedApiRoute, index: number): string {
  const parts: string[] = [route.api ?? "unknown API", route.status, route.keyPresent ? "key present" : "no key"];
  if (route.providerState !== null) parts.push(`provider: ${route.providerState}`);
  if (route.unavailableBecause !== null) parts.push(`unavailable: ${route.unavailableBecause}`);
  return `API route ${String(index + 1)}: ${[...parts, ...leftOut(route.omittedFacts)].join("; ")}`;
}

function leftOut(omittedFacts: number): string[] {
  return omittedFacts === 0 ? [] : [`${String(omittedFacts)} facts left out`];
}
