import CommandLine from "./CommandLine";
import { useConnectorServerAddress } from "./useConnectorServerAddress";

/** A `dmw-connector` command this page shows: its arguments, and whether it is about this server. */
export interface ConnectorCommand {
  readonly args: string;
  /** A command about one server names it: a PC may be paired with several and, unless told, serves the one paired last (F118). */
  readonly aboutServer: boolean;
}

/** `dmw-connector <args>`, with `--server <address>` for a command about this server. */
export default function ConnectorCommandLine({ command, className }: { command: ConnectorCommand; className?: string }) {
  const server = useConnectorServerAddress();
  if (command.aboutServer && server.kind === "loading") return null;
  const named = command.aboutServer && server.kind === "known" ? ` --server ${server.address}` : "";
  return <CommandLine command={`dmw-connector ${command.args}${named}`} className={className} />;
}
