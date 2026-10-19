import fs from "node:fs";
import path from "node:path";

export const outsideWorkspaceLocation = "<outside workspace>";

/**
 * The folder an agent session works in (connector.md CN-8). Locations are compared after
 * resolving symbolic links of their nearest existing ancestor, so a link inside the
 * workspace that points outside it does not count as inside.
 */
export class WorkspaceBoundary {
  private readonly realRoot: string;

  constructor(readonly root: string) {
    this.realRoot = normalizeForComparison(realPathOfNearestAncestor(path.resolve(root)));
  }

  contains(location: string): boolean {
    const resolved = normalizeForComparison(realPathOfNearestAncestor(path.resolve(this.root, location)));
    const relative = path.relative(this.realRoot, resolved);
    return relative === "" || (!relative.startsWith("..") && !path.isAbsolute(relative));
  }

  /** A workspace-relative POSIX path for a result, or `<outside workspace>`. */
  reportableLocation(location: string): string {
    if (!this.contains(location)) return outsideWorkspaceLocation;
    const relative = path.relative(path.resolve(this.root), path.resolve(this.root, location));
    return relative === "" ? "." : relative.split(path.sep).join("/");
  }
}

function normalizeForComparison(filePath: string): string {
  return process.platform === "win32" || process.platform === "darwin" ? filePath.toLowerCase() : filePath;
}

function realPathOfNearestAncestor(filePath: string): string {
  let current = filePath;
  const missingParts: string[] = [];
  for (;;) {
    try {
      return path.join(fs.realpathSync.native(current), ...missingParts.reverse());
    } catch {
      const parent = path.dirname(current);
      if (parent === current) return filePath;
      missingParts.push(path.basename(current));
      current = parent;
    }
  }
}
