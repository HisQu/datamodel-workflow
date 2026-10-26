import readline from "node:readline";

let initializes = 0;
// `--reply-delay=<ms>`: answer `routes.status` late, as a GTA on a loaded PC does.
const replyDelayMilliseconds = Number(process.argv.find((argument) => argument.startsWith("--reply-delay="))?.split("=")[1] ?? 0);

readline.createInterface({ input: process.stdin }).on("line", (line) => {
  const message = JSON.parse(line);
  const reply = (result) => process.stdout.write(`${JSON.stringify({ jsonrpc: "2.0", id: message.id, result })}\n`);
  if (message.method === "initialize") {
    initializes += 1;
    if (initializes === 1 || !process.argv.includes("--stall-refresh")) reply({ gta_version: "fake", contract_version: "1.1.0", providers: [], routes: [], reserved: [] });
  }
  if (message.method === "routes.status") setTimeout(() => { reply({ routes: [] }); }, replyDelayMilliseconds);
  if (message.method === "completion.cancel") {
    process.stdout.write(`${JSON.stringify({ jsonrpc: "2.0", method: "cancel.received", params: message.params })}\n`);
    reply({ cancelled: true });
  }
  if (message.method === "shutdown") process.exit(0);
});
