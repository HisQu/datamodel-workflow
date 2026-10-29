#!/usr/bin/env node
import manifest from "../../package.json" with { type: "json" };

// Importing commands can itself fail on older Node (for example node:sea exports).
// The manifest import is also embedded by esbuild in the single executable.
const minimumNode = /^>=(\d+\.\d+\.\d+)$/.exec(manifest.engines.node)?.[1];
if (minimumNode === undefined) throw new Error("The connector's Node engine must be a minimum version.");
const currentParts = process.versions.node.split(".").map(Number);
const difference = minimumNode.split(".").map((part, index) => (currentParts[index] ?? 0) - Number(part))
  .find((part) => part !== 0) ?? 0;
if (difference < 0) {
  process.stderr.write(`DMW Connector needs Node ${minimumNode} or newer; this is Node ${process.versions.node}. Install Node ${minimumNode} (for example with nvm) and run the command again.\n`);
  process.exitCode = 1;
} else {
  void import("./dispatch.js");
}
