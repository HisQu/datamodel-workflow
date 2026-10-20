import { PassThrough } from "node:stream";

import { expect, it, vi } from "vitest";

import { JsonRpcConnection, JsonRpcError, JsonRpcProtocolError } from "../../src/gta/jsonRpcConnection.js";
import { StructuredLogger } from "../../src/logging/logger.js";

function connection() {
  const input = new PassThrough();
  const output = new PassThrough();
  const logs: string[] = [];
  const rpc = new JsonRpcConnection(output, input, new StructuredLogger({ write: (line) => { logs.push(line); } }));
  return { rpc, input, logs };
}

it.each([
  "null", "[]", "42", '"fictional-secret"', '{"jsonrpc":',
  '{}', '{"jsonrpc":"1.0","id":1,"result":{}}',
  '{"jsonrpc":"2.0","id":1}',
  '{"jsonrpc":"2.0","id":1,"result":{},"error":{}}',
  '{"jsonrpc":"2.0","id":1,"error":null}',
  '{"jsonrpc":"2.0","id":1,"error":{"code":"bad","message":"fictional-secret"}}',
  '{"jsonrpc":"2.0","method":"completion.event","params":null}',
  '{"jsonrpc":"2.0","method":"completion.event","params":{"request_id":1,"event":{"type":"text_delta","text":42}}}',
  '{"jsonrpc":"2.0","id":1,"error":{"code":-32001,"message":"fictional-secret","data":{"gta_code":42}}}',
])("rejects malformed protocol input without throwing or logging its payload: %s", async (line) => {
  const { rpc, input, logs } = connection();
  const pending = expect(rpc.request("echo", {}).result).rejects.toBeInstanceOf(JsonRpcProtocolError);
  expect(() => input.write(`${line}\n`)).not.toThrow();
  await pending;
  expect(logs).toHaveLength(1);
  expect(logs[0]).toContain("gta_protocol_invalid");
  expect(logs[0]).not.toContain("fictional-secret");
  input.end();
});

it("validates method results and never delivers malformed completion events", async () => {
  const { rpc, input } = connection();
  const event = vi.fn();
  rpc.onNotification("completion.event", event);
  const pending = expect(rpc.request("completion.stream", {}).result).rejects.toBeInstanceOf(JsonRpcProtocolError);
  input.write('{"jsonrpc":"2.0","id":1,"result":{"response":null}}\n');
  await pending;
  expect(event).not.toHaveBeenCalled();
  input.end();
});

it("rejects a truncated final line as a typed protocol error", async () => {
  const { rpc, input } = connection();
  const pending = expect(rpc.request("echo", {}).result).rejects.toBeInstanceOf(JsonRpcProtocolError);
  expect(() => input.end('{"jsonrpc":')).not.toThrow();
  await pending;
});

it("accepts valid results, notifications and typed GTA errors", async () => {
  const { rpc, input, logs } = connection();
  const event = vi.fn();
  rpc.onNotification("completion.event", event);
  const result = rpc.request("routes.status", {}).result;
  input.write('{"jsonrpc":"2.0","method":"completion.event","params":{"request_id":1,"event":{"type":"text_delta","text":"fictional"}}}\n');
  input.write('{"jsonrpc":"2.0","id":1,"result":{"routes":[]}}\n');
  await expect(result).resolves.toEqual({ routes: [] });
  expect(event).toHaveBeenCalledOnce();
  const failure = expect(rpc.request("echo", {}).result).rejects.toMatchObject({ gtaCode: "cancelled" });
  input.write('{"jsonrpc":"2.0","id":2,"error":{"code":-32800,"message":"Cancelled","data":{"gta_code":"cancelled"}}}\n');
  await failure;
  expect(logs).toEqual([]);
  expect(new JsonRpcError(1, "error", null).gtaCode).toBeNull();
  input.end();
});
