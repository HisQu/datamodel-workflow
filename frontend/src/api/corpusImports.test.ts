import { corpusImportApi } from "./corpusImports";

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
