/* eslint-disable no-console -- the one place the CLI writes to the terminal */
import readline from "node:readline";

export function printLine(text = ""): void {
  console.log(text);
}

export function printError(text: string): void {
  console.error(text);
}

export class NoTerminalError extends Error {
  constructor() {
    super("Keys are read from a hidden prompt only, never from an argument, a pipe or a file (CN-9).");
  }
}

/** Reads one line without echoing it (CN-9: keys come from a hidden prompt). */
export function promptHidden(question: string): Promise<string> {
  if (!process.stdin.isTTY) return Promise.reject(new NoTerminalError());
  return new Promise((resolve) => {
    const input = process.stdin;
    process.stdout.write(question);
    input.setRawMode(true);
    input.resume();
    let value = "";
    const onData = (chunk: Buffer): void => {
      for (const character of chunk.toString("utf8")) {
        if (character === "\r" || character === "\n" || character === "\u0004") {
          input.setRawMode(false);
          input.pause();
          input.off("data", onData);
          process.stdout.write("\n");
          resolve(value);
          return;
        }
        if (character === "\u0003") {
          input.setRawMode(false);
          process.stdout.write("\n");
          process.exit(130);
        }
        value = character === "\u007f" || character === "\b" ? value.slice(0, -1) : value + character;
      }
    };
    input.on("data", onData);
  });
}

/**
 * The first line the DMW Connector app writes to this command's input, such as a pairing
 * link's ticket: a secret never goes in an argument, which other programs can read.
 */
export function readPipedLine(): Promise<string> {
  const lines = readline.createInterface({ input: process.stdin, terminal: false });
  return new Promise((resolve) => {
    let line = "";
    lines.once("line", (first) => {
      line = first;
      lines.close();
    });
    lines.once("close", () => { resolve(line.trim()); });
  });
}

/** A yes-or-no question; Enter alone gives `byDefault`, shown in capitals. */
export function confirm(question: string, byDefault = false): Promise<boolean> {
  return ask(`${question} ${byDefault ? "[Y/n]" : "[y/N]"} `).then((answer) => (answer === "" ? byDefault : answer === "y" || answer === "yes"));
}

/** One typed line, trimmed and lowercase. */
export function ask(question: string): Promise<string> {
  const lines = readline.createInterface({ input: process.stdin, output: process.stdout });
  return new Promise((resolve) => {
    lines.question(question, (answer) => {
      lines.close();
      resolve(answer.trim().toLowerCase());
    });
  });
}
