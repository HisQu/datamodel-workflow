import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { uploadOutputFiles } from "../../src/tools/outputUploads.js";
import type { RunFolder } from "../../src/tools/runFolder.js";
import type { ToolOutputUploader } from "../../src/tools/toolRunTypes.js";
import { temporaryDirectory } from "../support/fixtures.js";

/** A run folder with `out/`, and a fictional note of the user's outside it. */
function setUp(): { folder: RunFolder; note: string; uploaded: string[]; uploader: ToolOutputUploader } {
  const root = temporaryDirectory("upload-run");
  const outputDirectory = path.join(root, "out");
  fs.mkdirSync(outputDirectory);
  const note = path.join(temporaryDirectory("upload-user"), "notes.txt");
  fs.writeFileSync(note, "A fictional private note.", "utf8");
  const folder: RunFolder = { path: root, requestFile: "", runFile: "", toolFile: "", inputDirectory: "", listingDirectory: "", outputDirectory, resultFile: "", temporaryDirectory: "", progressFile: "" };
  const uploaded: string[] = [];
  const uploader: ToolOutputUploader = (_output, file) => {
    const bytes = fs.readFileSync(file);
    uploaded.push(bytes.toString("utf8"));
    return Promise.resolve({ sha256: `sha256:${createHash("sha256").update(bytes).digest("hex")}`, size_bytes: bytes.length });
  };
  return { folder, note, uploaded, uploader };
}

const plan = { corpus: { field: "documents", maximumBytes: 1024 } };
const naming = (file: string) => ({ corpus: { documents: { file }, document_count: 1, segmentation: null } });

function tryLink(create: () => void): boolean {
  try {
    create();
    return true;
  } catch {
    return false; // links need a privilege on some Windows PCs
  }
}

describe("uploading a tool's output file (security review L-6)", () => {
  it("uploads a regular file under out/", async () => {
    const test = setUp();
    fs.writeFileSync(path.join(test.folder.outputDirectory, "documents.jsonl"), "{}\n", "utf8");
    const result = await uploadOutputFiles(test.folder, naming("documents.jsonl"), plan, test.uploader, new AbortController().signal);
    expect(result.kind).toBe("uploaded");
    expect(test.uploaded).toEqual(["{}\n"]);
  });

  it("refuses a hard link, a symbolic link and a linked folder that lead to a file of the user's", async () => {
    const test = setUp();
    const out = test.folder.outputDirectory;
    const made = [
      tryLink(() => { fs.linkSync(test.note, path.join(out, "hard.jsonl")); }) ? "hard.jsonl" : null,
      tryLink(() => { fs.symlinkSync(test.note, path.join(out, "soft.jsonl"), "file"); }) ? "soft.jsonl" : null,
      tryLink(() => { fs.symlinkSync(path.dirname(test.note), path.join(out, "linked"), "junction"); }) ? "linked/notes.txt" : null,
    ].filter((name): name is string => name !== null);
    expect(made).toContain("hard.jsonl");
    for (const name of made) {
      const result = await uploadOutputFiles(test.folder, naming(name), plan, test.uploader, new AbortController().signal);
      expect(result, name).toMatchObject({ kind: "failed", output: "corpus" });
    }
    expect(test.uploaded).toEqual([]);
  });

  // Spec: D-4 of the connector-setup draft (15 Nov 09:41): the Run gets DMW's sentence, the PC's log the exception's own text.
  it("tells the Run DMW's sentence when the upload throws, and keeps the exception's text for the log", async () => {
    const test = setUp();
    fs.writeFileSync(path.join(test.folder.outputDirectory, "documents.jsonl"), "{}\n", "utf8");
    const throwing: ToolOutputUploader = () => Promise.reject(new Error("EACCES: permission denied, open 'C:\\Users\\Faye Vale\\out\\documents.jsonl'"));
    const result = await uploadOutputFiles(test.folder, naming("documents.jsonl"), plan, throwing, new AbortController().signal);
    expect(result).toEqual({ kind: "failed", output: "corpus", detail: "The upload failed; the connector's log says why.", cause: expect.stringContaining("Faye Vale") as string });
  });
});
