import { createHash } from "node:crypto";
import fs from "node:fs";
import http from "node:http";
import type { AddressInfo } from "node:net";
import path from "node:path";

import { afterEach, describe, expect, it } from "vitest";

import { httpOutputUploader } from "../../src/turns/toolOutputUpload.js";
import { temporaryDirectory } from "../support/fixtures.js";

interface Received {
  readonly method: string | undefined;
  readonly url: string | undefined;
  readonly authorization: string | undefined;
  readonly body: Buffer;
}

const servers: http.Server[] = [];
afterEach(() => { for (const server of servers.splice(0)) server.close(); });

/** A fake upload endpoint: answers like the server's, or with `status`. */
async function fakeServer(status = 200): Promise<{ url: string; received: Received[] }> {
  const received: Received[] = [];
  const server = http.createServer((request, response) => {
    const chunks: Buffer[] = [];
    request.on("data", (chunk: Buffer) => chunks.push(chunk));
    request.on("end", () => {
      const body = Buffer.concat(chunks);
      received.push({ method: request.method, url: request.url, authorization: request.headers.authorization, body });
      response.writeHead(status, { "content-type": "application/json" });
      response.end(JSON.stringify({ sha256: `sha256:${createHash("sha256").update(body).digest("hex")}`, size_bytes: body.length }));
    });
  });
  servers.push(server);
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  return { url: `http://127.0.0.1:${String((server.address() as AddressInfo).port)}/api/connector/tool-uploads/turn-1`, received };
}

describe("uploading a tool's large output", () => {
  it("PUTs the file with the turn's token and returns what the server stored", async () => {
    const server = await fakeServer();
    const file = path.join(temporaryDirectory("upload"), "documents.jsonl");
    fs.writeFileSync(file, '{"key": "a", "text": "A fictional text."}\n', "utf8");
    const upload = httpOutputUploader({ url: server.url, token: "dmwt_fictional" }, 5000);
    const stored = await upload("corpus", file, new AbortController().signal);
    const bytes = fs.readFileSync(file);
    expect(stored).toEqual({ sha256: `sha256:${createHash("sha256").update(bytes).digest("hex")}`, size_bytes: bytes.length });
    expect(server.received).toEqual([{ method: "PUT", url: "/api/connector/tool-uploads/turn-1/corpus", authorization: "Bearer dmwt_fictional", body: bytes }]);
  });

  it("fails when the server refuses the upload", async () => {
    const server = await fakeServer(401);
    const file = path.join(temporaryDirectory("upload"), "documents.jsonl");
    fs.writeFileSync(file, "{}\n", "utf8");
    const upload = httpOutputUploader({ url: server.url, token: "dmwt_revoked" }, 5000);
    await expect(upload("corpus", file, new AbortController().signal)).rejects.toThrow(/401/);
  });

  it("does not follow a redirect, so the file and token never reach another URL (security M-5)", async () => {
    const elsewhere = await fakeServer();
    const redirecting = http.createServer((_request, response) => {
      response.writeHead(307, { location: elsewhere.url });
      response.end();
    });
    servers.push(redirecting);
    await new Promise<void>((resolve) => redirecting.listen(0, "127.0.0.1", resolve));
    const file = path.join(temporaryDirectory("upload"), "documents.jsonl");
    fs.writeFileSync(file, "{}\n", "utf8");
    const url = `http://127.0.0.1:${String((redirecting.address() as AddressInfo).port)}/api/connector/tool-uploads/turn-1`;
    const upload = httpOutputUploader({ url, token: "dmwt_fictional" }, 5000);
    await expect(upload("corpus", file, new AbortController().signal)).rejects.toThrow();
    expect(elsewhere.received).toEqual([]);
  });
});
