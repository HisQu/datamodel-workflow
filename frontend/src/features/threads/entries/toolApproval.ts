/**
 * A tool version runs on a PC only after its owner approves it there (security review H-1,
 * connector.md "Consent to each tool version"). The connector refuses the turn with this
 * code; the step's block then says what to approve and how (web-app.md WA-3). Nothing here
 * approves anything: approval stays a typed answer in a terminal on that PC. Pure.
 */
export const TOOL_CONSENT_REQUIRED = "tool_consent_required";

/** The connector's own configuration, as `just configure-local` writes it. */
const LOCAL_CONNECTOR_CONFIGURATION = ".local/dmw/connector.toml";

export interface ToolApproval {
  readonly toolName: string;
  /** The tool version the owner approves: `<item>@<version>`, as the connector lists it. */
  readonly toolReference: string;
  /** The version's first characters, for reading; the reference is what gets copied. */
  readonly shortVersion: string;
  /** In the DMW checkout on the host's PC (docs/components/connector.md, tool approval). */
  readonly approveCommand: string;
  /** The same without `just`, naming this server and the local connector configuration. */
  readonly connectorCommand: string;
}

/** What the host's PC must approve before the step can run, for a refusal of this kind. */
export function toolApprovalOf(problemCode: string, tool: { readonly reference: string; readonly name: string }, serverOrigin: string): ToolApproval | null {
  if (problemCode !== TOOL_CONSENT_REQUIRED) {
    return null;
  }
  const at = tool.reference.lastIndexOf("@");
  const version = at < 0 ? "" : tool.reference.slice(at + 1);
  return {
    toolName: tool.name,
    toolReference: tool.reference,
    shortVersion: version.slice(0, 7),
    approveCommand: "just connector-approve-tool",
    connectorCommand: `node connector/dist/cli/main.js tools approve --server ${serverOrigin} --config ${LOCAL_CONNECTOR_CONFIGURATION}`,
  };
}
