import readline from "node:readline";
import type { Readable, Writable } from "node:stream";

/**
 * The stdio form of DMW's MCP server (connector.md CN-7), for agents without HTTP MCP:
 * each JSON-RPC line from the agent is posted to the endpoint with the Thread-scoped
 * token, and each answer is written back as one line. The endpoint is stateless, so no
 * MCP session is kept here.
 */
export interface StdioBridgeOptions {
  readonly endpointUrl: string;
  readonly token: string;
  readonly input: Readable;
  readonly output: Writable;
  readonly fetchFunction?: typeof fetch;
}

const fallbackProtocolVersion = "2025-11-25";

export async function runStdioBridge(options: StdioBridgeOptions): Promise<void> {
  const fetchFunction = options.fetchFunction ?? fetch;
  let protocolVersion: string | null = null;
  const lines = readline.createInterface({ input: options.input, crlfDelay: Infinity });
  const writeLine = (value: unknown): void => {
    options.output.write(`${JSON.stringify(value)}\n`);
  };

  for await (const line of lines) {
    if (line.trim() === "") continue;
    let message: { id?: unknown; method?: unknown };
    try {
      message = JSON.parse(line) as { id?: unknown; method?: unknown };
    } catch {
      writeLine({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "Parse error" } });
      continue;
    }
    const isRequest = message.id !== undefined && typeof message.method === "string";
    try {
      const response = await fetchFunction(options.endpointUrl, {
        method: "POST",
        redirect: "error",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json, text/event-stream",
          Authorization: `Bearer ${options.token}`,
          ...(protocolVersion === null ? {} : { "MCP-Protocol-Version": protocolVersion }),
        },
        body: line,
      });
      if (response.status === 202) continue;
      const answers = await readAnswers(response);
      for (const answer of answers) {
        if (message.method === "initialize") protocolVersion = negotiatedVersion(answer) ?? fallbackProtocolVersion;
        writeLine(answer);
      }
      if (answers.length === 0 && isRequest) {
        writeLine(errorAnswer(message.id, `The DMW endpoint answered ${response.status}.`));
      }
    } catch {
      if (isRequest) writeLine(errorAnswer(message.id, "The DMW endpoint could not be reached."));
    }
  }
}

async function readAnswers(response: Response): Promise<unknown[]> {
  const body = await response.text();
  if (body.trim() === "") return [];
  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.includes("text/event-stream")) {
    return body
      .split(/\r?\n/)
      .filter((line) => line.startsWith("data:"))
      .map((line) => JSON.parse(line.slice("data:".length).trim()) as unknown);
  }
  try {
    return [JSON.parse(body) as unknown];
  } catch {
    return [];
  }
}

function negotiatedVersion(answer: unknown): string | null {
  const version = (answer as { result?: { protocolVersion?: unknown } } | null)?.result?.protocolVersion;
  return typeof version === "string" ? version : null;
}

function errorAnswer(id: unknown, message: string): unknown {
  return { jsonrpc: "2.0", id, error: { code: -32603, message } };
}
