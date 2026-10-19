// The one place that knows the MCP TypeScript SDK (NFR-12).
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import type { Transport } from "@modelcontextprotocol/sdk/shared/transport.js";

import type { McpAccess } from "../protocol/messages.js";

export interface DmwToolDescription {
  readonly name: string;
  readonly description: string;
  readonly inputSchema: Record<string, unknown>;
}

export interface DmwToolResult {
  /** The tool's result as text (DMW tools return the same JSON as text and structured). */
  readonly text: string;
  /** A tool error the model should see and can correct (mcp-endpoint.md "Errors"). */
  readonly isError: boolean;
}

/** DMW's tools for one API-key session, with the Thread-scoped token (CN-6, CN-7). */
export interface DmwToolClient {
  listTools(): Promise<DmwToolDescription[]>;
  callTool(name: string, argumentsJson: Record<string, unknown>, signal: AbortSignal): Promise<DmwToolResult>;
  close(): Promise<void>;
}

export type DmwToolClientFactory = (access: McpAccess) => Promise<DmwToolClient>;

export const connectDmwTools: DmwToolClientFactory = async (access) => {
  const transport = new StreamableHTTPClientTransport(new URL(access.url), {
    requestInit: { headers: { Authorization: `Bearer ${access.token}` }, redirect: "error" },
  });
  const client = new Client({ name: "dmw-connector", version: "1" });
  // The SDK's own optional fields predate exactOptionalPropertyTypes.
  await client.connect(transport as Transport);
  return {
    async listTools() {
      const listed = await client.listTools();
      return listed.tools.map((tool) => ({
        name: tool.name,
        description: tool.description ?? "",
        inputSchema: tool.inputSchema,
      }));
    },
    async callTool(name, argumentsJson, signal) {
      const called = await client.callTool({ name, arguments: argumentsJson }, undefined, { signal });
      const content = Array.isArray(called.content) ? (called.content as readonly { type?: unknown; text?: unknown }[]) : [];
      const text = content
        .filter((block) => block.type === "text" && typeof block.text === "string")
        .map((block) => String(block.text))
        .join("\n");
      const structured = (called as { structuredContent?: unknown }).structuredContent;
      return {
        text: text !== "" ? text : JSON.stringify(structured ?? null),
        isError: called.isError === true,
      };
    },
    async close() {
      await client.close();
    },
  };
};
