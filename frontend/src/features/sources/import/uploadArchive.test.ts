import fs from "node:fs";
import { describe, expect, it } from "vitest";
import { uploadArchive, withoutGitFolder } from "./uploadArchive";

const decoder = new TextDecoder();

async function blocks(archive: Blob): Promise<Uint8Array> {
  return new Uint8Array(await archive.arrayBuffer());
}

function field(block: Uint8Array, offset: number, length: number): string {
  return decoder.decode(block.subarray(offset, offset + length)).replace(/\0.*$/s, "");
}

function checksumHolds(block: Uint8Array): boolean {
  const stored = Number.parseInt(field(block, 148, 8).trim(), 8);
  const sum = block.reduce((total, byte, index) => total + (index >= 148 && index < 156 ? 32 : byte), 0);
  return stored === sum;
}

describe("upload archive", () => {
  // Spec: content.md D-18: a folder goes up as one uncompressed POSIX tar; names with spaces
  // or umlauts are kept, so they travel in a pax record.
  it("writes a plain name in the ustar header, padded to whole blocks, and ends with two empty blocks", async () => {
    const bytes = await blocks(uploadArchive([{ path: "letters/one.txt", content: new Blob(["eins\n"]) }]));

    expect(bytes.length).toBe(512 * 4);
    expect(field(bytes, 0, 100)).toBe("letters/one.txt");
    expect(field(bytes, 124, 12)).toBe("00000000005");
    expect(field(bytes, 257, 6)).toBe("ustar");
    expect(checksumHolds(bytes.subarray(0, 512))).toBe(true);
    expect(decoder.decode(bytes.subarray(512, 517))).toBe("eins\n");
    expect(bytes.subarray(1024).every((byte) => byte === 0)).toBe(true);
  });

  it("carries a non-ASCII or long path in a pax record before the file", async () => {
    const path = "Briefe/Größe 1.txt";
    const bytes = await blocks(uploadArchive([{ path, content: new Blob(["x"]) }]));
    const record = decoder.decode(bytes.subarray(512, 1024)).replace(/\0+$/, "");

    expect(field(bytes, 156, 1)).toBe("x");
    expect(record).toBe(`${String(new TextEncoder().encode(` path=${path}\n`).length + 2)} path=${path}\n`);
    expect(Number.parseInt(record, 10)).toBe(new TextEncoder().encode(record).length);
    expect(field(bytes, 1024 + 156, 1)).toBe("0");
    expect(checksumHolds(bytes.subarray(1024, 1536))).toBe(true);
  });
});

describe("Git's own folder in a picked folder", () => {
  // Spec: content.md D-18 (live, 30 Nov): a folder copied from a Git checkout holds `.git`, Git's
  // data and no documents, which the server refuses; the upload leaves it out and says how many.
  it("leaves out every file under .git, in any case or form Git knows, and keeps the checkout's other files", () => {
    const paths = [
      "brief.md",
      ".git/HEAD",
      ".git/objects/pack/p.pack",
      "sub/.GIT./config",
      "GIT~1/x",
      ".gitignore",
      ".github/notes.md",
      "a.git/b.md",
    ];
    const { documents, leftOut } = withoutGitFolder(
      paths.map((path) => ({ path, file: new File(["x"], "x") })),
      "Plays",
    );

    expect(documents.map((file) => file.path)).toEqual(["brief.md", ".gitignore", ".github/notes.md", "a.git/b.md"]);
    expect(leftOut).toBe(4);
  });

  // Spec: one rule for Git's own folder (Sol round 4): the web app reads every name in
  // schema/git-folder-names/golden.json as the server's test does, refused or a look-alike kept.
  const golden = JSON.parse(
    fs.readFileSync(new URL("../../../../../schema/git-folder-names/golden.json", import.meta.url), "utf8"),
  ) as { readonly refused: readonly string[]; readonly accepted: readonly string[] };
  const read = (name: string) =>
    name.replace(/<U\+([0-9A-F]{4})>/g, (_, hex: string) => String.fromCodePoint(Number.parseInt(hex, 16)));
  const kept = (name: string) => withoutGitFolder([{ path: `${read(name)}/x` }], null).documents.length === 1;
  it.each([
    ...golden.refused.map((name) => [name, false] as const),
    ...golden.accepted.map((name) => [name, true] as const),
  ])("keeps the golden name %s only if it is a look-alike of Git's own folder: %s", (name, isKept) => {
    expect(kept(name)).toBe(isKept);
  });
});
