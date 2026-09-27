import { corpusImportApi } from "./corpusImports";

test("record lookup sends a bounded prefix, cursor and cancellation signal", async () => {
  const fetchJSON = jest.fn().mockResolvedValue({ items: [], next_after: null });
  const signal = new AbortController().signal;
  await corpusImportApi(fetchJSON).records({ q: "a/b.", after: "cursor", limit: 20, signal });
  const [url, init] = fetchJSON.mock.calls[0];
  const parsed = new URL(String(url), "http://localhost");
  expect(parsed.searchParams.get("q")).toBe("a/b.");
  expect(parsed.searchParams.get("after")).toBe("cursor");
  expect(parsed.searchParams.get("limit")).toBe("20");
  expect(init.signal).toBe(signal);
});

test("upload sends reviewed field mapping and rights as multipart data", async () => {
  const fetchJSON = jest.fn().mockResolvedValue({ import_id: "import-1" });
  const api = corpusImportApi(fetchJSON);
  const file = new File(["id,text\na/b,source"], "sample.csv", { type: "text/csv" });
  await api.upload(file, { version: 1, format: "csv", id_field: "id", text_fields: ["text"],
    metadata_fields: ["date"], csv_delimiter: "," }, "operation-1", { license: "CC BY", attribution: "Archive" });
  const [url, init] = fetchJSON.mock.calls[0];
  expect(String(url)).toContain("/api/corpus/imports/upload");
  expect(init.method).toBe("POST");
  expect(init.body).toBeInstanceOf(FormData);
  expect(init.body.get("file")).toBe(file);
  expect(JSON.parse(init.body.get("recipe"))).toMatchObject({ id_field: "id", text_fields: ["text"] });
  expect(JSON.parse(init.body.get("rights"))).toEqual({ license: "CC BY", attribution: "Archive" });
  expect(init.body.get("operation_id")).toBe("operation-1");
});

test("record preview query preserves slashes and opaque IDs", async () => {
  const fetchJSON = jest.fn().mockResolvedValue({ document_id: "a/b_c" });
  await corpusImportApi(fetchJSON).record("stage/1", "a/b_c");
  const [url] = fetchJSON.mock.calls[0];
  expect(String(url)).toContain("/imports/stage%2F1/record?");
  expect(new URL(String(url), "http://localhost").searchParams.get("document_id")).toBe("a/b_c");
});

test("review rows bind the reviewed digest and preserve the document cursor", async () => {
  const fetchJSON = jest.fn().mockResolvedValue({ items: [], next_after: null });
  await corpusImportApi(fetchJSON).rows("generation/1", "a".repeat(64), "a/b_c");
  const [url] = fetchJSON.mock.calls[0];
  const parsed = new URL(String(url), "http://localhost");
  expect(parsed.pathname).toContain("/imports/generation%2F1/rows");
  expect(parsed.searchParams.get("expected_preview_sha256")).toBe("a".repeat(64));
  expect(parsed.searchParams.get("after_id")).toBe("a/b_c");
});

test("scan routes keep exact source, operation, and cursor identities", async () => {
  const fetchJSON = jest.fn().mockResolvedValue({ items: [], next_after: null });
  const api = corpusImportApi(fetchJSON);
  await api.startScan("source/a", "operation-1");
  expect(fetchJSON.mock.calls[0][0]).toContain("/api/corpus/imports/scans");
  expect(JSON.parse(fetchJSON.mock.calls[0][1].body)).toEqual({
    connection_id: "source/a", operation_id: "operation-1",
  });
  await api.scans("scan/a");
  const listUrl = new URL(String(fetchJSON.mock.calls[1][0]), "http://localhost");
  expect(listUrl.searchParams.get("after")).toBe("scan/a");
  expect(listUrl.searchParams.get("limit")).toBe("50");
  await api.stopScan("scan/a");
  expect(String(fetchJSON.mock.calls[2][0])).toContain("/scans/scan%2Fa/stop");
  expect(fetchJSON.mock.calls[2][1].body).toBeUndefined();
  await api.sealScan("scan/a");
  expect(String(fetchJSON.mock.calls[3][0])).toContain("/scans/scan%2Fa/seal");
  expect(fetchJSON.mock.calls[3][1].body).toBeUndefined();
});
