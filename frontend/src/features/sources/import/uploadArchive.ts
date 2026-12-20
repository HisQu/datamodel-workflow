/**
 * The files of a local upload as one uncompressed POSIX tar (pax), the body the server reads
 * with Python's `tarfile` (`docs/components/content.md` D-18). File contents stay Blobs, so
 * the browser streams them instead of reading them into memory.
 */

export interface UploadFile {
  /** The path inside the upload, `/`-separated, such as `letters/1520.txt`. */
  readonly path: string;
  readonly content: Blob;
}

/**
 * The picked files an upload sends: all but those in Git's own folder. A folder copied from a
 * Git checkout holds `.git`, Git's data and no documents, and a source cannot hold it (the
 * server's rule, `names_git_folder` in `server/src/dmw/content/versioning/ports.py`, which
 * refuses it in any form Git knows: any case, trailing dots or spaces, or `git~1`). `root` is
 * the picked folder's own name, which the paths leave out: a picked `.git` sends nothing.
 */
export function withoutGitFolder<T extends { readonly path: string }>(
  files: readonly T[],
  root: string | null,
): { readonly documents: readonly T[]; readonly leftOut: number } {
  const documents =
    root !== null && namesGitFolder(root) ? [] : files.filter((file) => !file.path.split("/").some(namesGitFolder));
  return { documents, leftOut: files.length - documents.length };
}

/** The server's `names_git_folder`: libgit2's NTFS names, and `.git` past the code points HFS+ ignores. */
function namesGitFolder(segment: string): boolean {
  const name = segment.replace(/[. ]+$/, "").toLowerCase();
  return (
    name === ".git" ||
    name === "git~1" ||
    segment.replace(/[\u200c-\u200f\u202a-\u202e\u206a-\u206f\ufeff]/g, "").toLowerCase() === ".git"
  );
}

const BLOCK = 512;
const USTAR_NAME_BYTES = 100;
const encoder = new TextEncoder();

export function uploadArchive(files: readonly UploadFile[]): Blob {
  const parts: BlobPart[] = [];
  files.forEach((file, index) => {
    const name = encoder.encode(file.path);
    let headerName = file.path;
    if (name.length > USTAR_NAME_BYTES || name.some((byte) => byte > 0x7f)) {
      // A pax record carries the full UTF-8 path; the ustar name is only a placeholder.
      const record = paxRecord("path", file.path);
      parts.push(header(`PaxHeader/${String(index)}`, record.length, "x"), record, padding(record.length));
      headerName = `file-${String(index)}`;
    }
    parts.push(header(headerName, file.content.size, "0"), file.content, padding(file.content.size));
  });
  parts.push(new Uint8Array(2 * BLOCK));
  return new Blob(parts, { type: "application/x-tar" });
}

/** One `"<length> <key>=<value>\n"` record, whose length counts its own digits. */
function paxRecord(key: string, value: string): Uint8Array<ArrayBuffer> {
  const body = encoder.encode(` ${key}=${value}\n`);
  let length = body.length + 1;
  while (String(length).length + body.length !== length) length = String(length).length + body.length;
  return encoder.encode(`${String(length)} ${key}=${value}\n`);
}

function header(name: string, size: number, type: "0" | "x"): Uint8Array<ArrayBuffer> {
  const block = new Uint8Array(BLOCK);
  const write = (offset: number, text: string) => {
    block.set(encoder.encode(text), offset);
  };
  write(0, name);
  write(100, "0000644\0");
  write(108, "0000000\0");
  write(116, "0000000\0");
  write(124, `${size.toString(8).padStart(11, "0")}\0`);
  write(136, "00000000000\0");
  write(148, "        ");
  write(156, type);
  write(257, "ustar\0");
  write(263, "00");
  const checksum = block.reduce((sum, byte) => sum + byte, 0);
  write(148, `${checksum.toString(8).padStart(6, "0")}\0 `);
  return block;
}

function padding(size: number): Uint8Array<ArrayBuffer> {
  return new Uint8Array((BLOCK - (size % BLOCK)) % BLOCK);
}
