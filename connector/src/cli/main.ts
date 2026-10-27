#!/usr/bin/env node
import { isInternalCommand, runInternalCommand } from "../packaged/internalCommands.js";

/**
 * The connector's entry. An internal command (the connector starting itself as an adapter or
 * a Node tool, plan CI-2.2) is dispatched before the command line loads; everything else is
 * the command line.
 */
const [command, ...rest] = process.argv.slice(2);
if (isInternalCommand(command)) {
  runInternalCommand(command, rest).then(
    (exitCode) => { if (exitCode !== null) process.exitCode = exitCode; },
    (error: unknown) => {
      process.stderr.write(`${error instanceof Error ? error.message : "the internal command failed"}\n`);
      process.exitCode = 70;
    },
  );
} else {
  void import("./commandLine.js").then((commandLine) => commandLine.runCommandLine(process.argv.slice(2)));
}
