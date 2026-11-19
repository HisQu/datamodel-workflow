import type { ListedConnector } from "../../../api/connectorsApi";
import type { ReportedAgent, ReportedApiRoute } from "../../../api/connectorStatus";

/**
 * What "Copy diagnostics" puts on the clipboard for an issue (ADR-0046 D-4, #207): versions, the
 * system, programs and reason codes, in one fixed English form. Never a name, path, address, key
 * or what the connector or an agent wrote in words; the raw text stays on the PC's own page.
 */
export function pcDiagnosticsText({ device, status }: ListedConnector): string {
  const lines = [`DMW connector ${status.runningVersion ?? device.connectorVersion} on ${device.platformOs}-${device.platformArch}`];
  if (status.reportReceivedAt === null) return [...lines, "no report yet"].join("\n");
  lines.push(`${status.online ? "online" : "offline"}, report ${status.reportReceivedAt}`);
  if (status.gta !== null) lines.push(`GTA ${status.gta.version ?? "unknown"}${status.gta.revision === null ? "" : ` (${status.gta.revision})`}`);
  if (status.agentsAtOnce !== null) lines.push(`agents at once: ${String(status.agentsAtOnce)}`);
  return [...lines, ...status.agents.map(agentLine), ...status.apiRoutes.map(routeLine)].join("\n");
}

function agentLine(agent: ReportedAgent): string {
  const parts = [agent.status];
  if (agent.unavailableBecause !== null) parts.push(`unavailable: ${agent.unavailableBecause}`);
  const { program, catalogue } = agent;
  if (program !== null) {
    const tested = program.testedVersion === null ? "none tested" : `tested ${program.testedVersion}${program.testedPresent ? "" : " (not downloaded)"}`;
    parts.push(`program ${program.choice} ${program.version ?? "unknown"}, ${tested}`);
  }
  if (catalogue !== null) parts.push(`catalogue ${catalogue.state}${catalogue.cause === null ? "" : ` (${catalogue.cause})`}`);
  return `agent ${agent.agentId}: ${[...parts, ...leftOut(agent.omittedFacts)].join("; ")}`;
}

function routeLine(route: ReportedApiRoute): string {
  const parts = [route.api ?? "unknown API", route.status, route.keyPresent ? "key present" : "no key"];
  if (route.providerState !== null) parts.push(`provider: ${route.providerState}`);
  if (route.unavailableBecause !== null) parts.push(`unavailable: ${route.unavailableBecause}`);
  return `API route ${route.routeId}: ${[...parts, ...leftOut(route.omittedFacts)].join("; ")}`;
}

function leftOut(omittedFacts: number): string[] {
  return omittedFacts === 0 ? [] : [`${String(omittedFacts)} facts left out`];
}
