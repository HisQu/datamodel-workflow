import http from "node:http";
import type { AddressInfo } from "node:net";

import { afterEach, describe, expect, it } from "vitest";

import { httpSourceInputReader } from "../../src/turns/sourceInputRead.js";

const servers: http.Server[] = [];
afterEach(async () => { await Promise.all(servers.map((server) => new Promise<void>((resolve) => { server.closeAllConnections(); server.close(() => { resolve(); }); }))); servers.length = 0; });

async function server(handler: http.RequestListener): Promise<string> {
  const listener = http.createServer(handler);
  servers.push(listener);
  await new Promise<void>((resolve) => listener.listen(0, "127.0.0.1", resolve));
  return `http://127.0.0.1:${String((listener.address() as AddressInfo).port)}/turn/inputs`;
}

describe("turn-scoped source input HTTP reads", () => {
  it("uses the turn credential for bounded manifest and missing-body requests", async () => {
    const requests: { method: string | undefined; url: string | undefined; authorization: string | undefined }[] = [];
    const url = await server((request, response) => {
      requests.push({ method: request.method, url: request.url, authorization: request.headers.authorization });
      response.setHeader("content-type", "application/json");
      response.end(JSON.stringify({ units: [] }));
    });
    const reader = httpSourceInputReader({ url, token: "dmwt_fictional_read" }, 5000);
    await reader.page("corpus", 128, new AbortController().signal);
    await reader.texts("corpus", ["urn:fictional:a"], new AbortController().signal);
    expect(requests).toEqual([
      { method: "GET", url: "/turn/inputs/corpus?offset=128&limit=128", authorization: "Bearer dmwt_fictional_read" },
      { method: "POST", url: "/turn/inputs/corpus", authorization: "Bearer dmwt_fictional_read" },
    ]);
  });

  it("refuses redirects and pages exceeding the byte bound", async () => {
    const elsewhere = await server((_request, response) => response.end("{}"));
    const redirect = await server((_request, response) => { response.writeHead(307, { location: elsewhere }); response.end(); });
    const reader = httpSourceInputReader({ url: redirect, token: "dmwt_fictional_read" }, 5000);
    await expect(reader.page("corpus", 0, new AbortController().signal)).rejects.toThrow();
    const oversized = await server((_request, response) => response.end("a".repeat(4 * 1024 * 1024 + 2048)));
    const bounded = httpSourceInputReader({ url: oversized, token: "dmwt_fictional_read" }, 5000);
    await expect(bounded.page("corpus", 0, new AbortController().signal)).rejects.toThrow(/byte bound/);
  });
});
