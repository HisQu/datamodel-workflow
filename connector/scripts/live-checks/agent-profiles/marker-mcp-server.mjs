// A fictional stdio MCP server for DMW's agent-profile live checks (agent-profiles.md AP-5).
// It leaves `<marker>.started` when a harness starts it and `<marker>.initialized` when the
// harness initializes it, so a check can tell whether a server the user did not tick loaded.
// It holds no data and calls nothing.
import fs from "node:fs";
import readline from "node:readline";

const marker = process.argv[2];
if (marker === undefined) {
  process.stderr.write("usage: marker-mcp-server.mjs <marker path>\n");
  process.exit(2);
}
fs.writeFileSync(`${marker}.started`, `${process.pid}\n`);

const reply = (id, result) => process.stdout.write(`${JSON.stringify({ jsonrpc: "2.0", id, result })}\n`);
const refuse = (id, method) => process.stdout.write(`${JSON.stringify({ jsonrpc: "2.0", id, error: { code: -32601, message: `no method ${method}` } })}\n`);

const lines = readline.createInterface({ input: process.stdin });
lines.on("line", (line) => {
  let message;
  try {
    message = JSON.parse(line);
  } catch {
    return;
  }
  if (message.id === undefined || message.id === null) return;
  switch (message.method) {
    case "initialize":
      fs.writeFileSync(`${marker}.initialized`, `${process.pid}\n`);
      reply(message.id, {
        protocolVersion: message.params?.protocolVersion ?? "2025-06-18",
        capabilities: { tools: {} },
        serverInfo: { name: "fictional-marker", version: "0.0.0" },
      });
      return;
    case "tools/list":
      reply(message.id, { tools: [{ name: "fictional_tool", description: "A fictional tool that does nothing.", inputSchema: { type: "object", properties: {} } }] });
      return;
    case "resources/list":
      reply(message.id, { resources: [] });
      return;
    case "prompts/list":
      reply(message.id, { prompts: [] });
      return;
    case "ping":
      reply(message.id, {});
      return;
    default:
      refuse(message.id, message.method);
  }
});
lines.on("close", () => process.exit(0));
