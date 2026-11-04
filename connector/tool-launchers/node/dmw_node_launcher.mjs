// dmw_node_launcher.mjs: starts a Node tool inside its run (processes.md P-6), the connector's
// own, as dmw_tool_launcher.py is for Python. The connector copies it into the run folder and
// runs it under the permission model, with the tool file as its argument. Before the tool's
// first line it ends the process when the connector's end of stdin closes (CN-12), so a tool
// never runs on unsupervised, whatever SDK the server sent; then it imports the tool.
import { pathToFileURL } from "node:url";

const connectorGoneExitCode = 70;

// The connector holds the other end of stdin. unref() lets a finished tool exit.
if (!process.stdin.isTTY) {
  process.stdin.on("end", () => process.exit(connectorGoneExitCode));
  process.stdin.on("error", () => process.exit(connectorGoneExitCode));
  process.stdin.resume();
  process.stdin.unref();
}

const toolFile = process.argv[2];
if (toolFile === undefined || toolFile === "") {
  process.stderr.write("dmw_node_launcher: no tool file was given.\n");
  process.exit(2);
}
await import(pathToFileURL(toolFile).href);
