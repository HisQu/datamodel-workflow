import { createHash } from "node:crypto";

import { checkedSourceTreeEntry, type SourceTreeEntry } from "./types.js";

function gitObjectId(kind: "blob" | "tree" | "commit", bytes: Buffer, hexDigits: 40 | 64): string {
  return createHash(hexDigits === 40 ? "sha1" : "sha256").update(`${kind} ${String(bytes.length)}\0`, "utf8").update(bytes).digest("hex");
}

/** Git hashes the exact blob bytes, including binary data and original newlines. */
export function gitBlobIdOfBytes(bytes: Buffer, hexDigits: 40 | 64): string {
  return gitObjectId("blob", bytes, hexDigits);
}

interface TreeItem {
  readonly mode: SourceTreeEntry["mode"] | "40000";
  readonly id: string;
}

/** Reconstruct every directory, including unselected symlinks and gitlinks. */
export function gitTreeId(entries: readonly SourceTreeEntry[], hexDigits: 40 | 64): string {
  const directories = new Map<string, Map<string, TreeItem>>([["", new Map()]]);
  for (const raw of entries) {
    const entry = checkedSourceTreeEntry(raw, hexDigits);
    const segments = entry.path.split("/");
    let parent = "";
    for (const [index, name] of segments.entries()) {
      const directory = directories.get(parent);
      if (directory === undefined) throw new Error("Missing source tree directory.");
      const existing = directory.get(name);
      if (index === segments.length - 1) {
        if (existing !== undefined) throw new Error("Conflicting source tree paths.");
        directory.set(name, { mode: entry.mode, id: entry.blob });
      } else {
        if (existing !== undefined && existing.mode !== "40000") throw new Error("Conflicting source tree paths.");
        directory.set(name, { mode: "40000", id: "" });
        parent = parent === "" ? name : `${parent}/${name}`;
        if (!directories.has(parent)) directories.set(parent, new Map());
      }
    }
  }
  let root = "";
  for (const [directoryPath, items] of [...directories].sort(([left], [right]) => right.length - left.length)) {
    const ordered = [...items].sort(([left, a], [right, b]) => Buffer.compare(Buffer.from(left + (a.mode === "40000" ? "/" : "")), Buffer.from(right + (b.mode === "40000" ? "/" : ""))));
    const content = Buffer.concat(ordered.flatMap(([name, item]) => [Buffer.from(`${item.mode} ${name}\0`), Buffer.from(item.id, "hex")]));
    const id = gitObjectId("tree", content, hexDigits);
    if (directoryPath === "") { root = id; continue; }
    const slash = directoryPath.lastIndexOf("/");
    directories.get(slash < 0 ? "" : directoryPath.slice(0, slash))?.set(directoryPath.slice(slash + 1), { mode: "40000", id });
  }
  return root;
}

export function verifyGitCommit(commit: string, tree: string, commitObject: Buffer): void {
  if ((commit.length !== 40 && commit.length !== 64) || !/^[0-9a-f]+$/.test(commit) ||
      !new RegExp(`^[0-9a-f]{${String(commit.length)}}$`).test(tree) ||
      !commitObject.subarray(0, tree.length + 6).equals(Buffer.from(`tree ${tree}\n`)) ||
      gitObjectId("commit", commitObject, commit.length) !== commit) throw new Error("Source commit does not match its frozen ID and tree.");
}
