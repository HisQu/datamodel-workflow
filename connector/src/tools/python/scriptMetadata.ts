import { parse as parseToml } from "smol-toml";

/**
 * The environment a Python tool declares in its PEP 723 `script` block (processes.md P-2),
 * checked by the same rules as on the server: every dependency pinned to one version, and
 * `[tool.uv] exclude-newer` fixing what the pins pull in. The connector installs exactly
 * this, so it reads the block itself rather than trusting a summary.
 */
export interface PythonScriptMetadata {
  readonly requiresPython: string;
  /** Each `name==version`, in the order written. */
  readonly dependencies: readonly string[];
  /** RFC 3339. */
  readonly excludeNewer: string;
}

export type ScriptMetadataReading =
  | { readonly kind: "valid"; readonly metadata: PythonScriptMetadata }
  /** `problem` is DMW's sentence, which the Run may show; `cause`, a parser's own words, is for the PC's log only. */
  | { readonly kind: "invalid"; readonly problem: string; readonly cause?: string };

const blockStart = "# /// script";
const blockEnd = "# ///";
const pinnedRequirement = /^[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?(?:\[[A-Za-z0-9._,-]+\])?==[A-Za-z0-9.+!_-]+$/;
/** A requirement's package name where a version operator, a marker or its end follows it: a checked field the Run may name. */
const leadingPackageName = /^([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)(?=$|[<>=!~;[])/;

export function readScriptMetadata(toolSource: string): ScriptMetadataReading {
  const invalid = (problem: string, cause?: string): ScriptMetadataReading => (cause === undefined ? { kind: "invalid", problem } : { kind: "invalid", problem, cause });
  const block = scriptBlock(toolSource);
  if (block === null) return invalid("The tool has no '# /// script' block.");
  let metadata: Record<string, unknown>;
  try {
    metadata = parseToml(block);
  } catch (error) {
    return invalid("The script block is not TOML.", (error as Error).message);
  }
  const requiresPython = metadata["requires-python"];
  if (typeof requiresPython !== "string" || requiresPython.trim() === "") return invalid("The script block names no requires-python.");
  const dependencies = metadata["dependencies"] ?? [];
  if (!Array.isArray(dependencies) || !dependencies.every((dependency): dependency is string => typeof dependency === "string")) {
    return invalid("The script block's dependencies are not a list of strings.");
  }
  const compact = dependencies.map((dependency) => dependency.replaceAll(" ", ""));
  const unpinned = compact.find((dependency) => !pinnedRequirement.test(dependency));
  if (unpinned !== undefined) {
    // The Run names the package only, never the rest of the entry (a URL may hold a password); the log keeps it.
    const name = leadingPackageName.exec(unpinned)?.[1];
    return invalid(name === undefined ? "A dependency is not pinned as 'name==version'." : `Dependency '${name}' is not pinned as 'name==version'.`, `The entry is '${unpinned}'.`);
  }
  const excludeNewer = excludeNewerOf(metadata);
  if (excludeNewer === null) return invalid("The script block's [tool.uv] table names no exclude-newer time.");
  return { kind: "valid", metadata: { requiresPython: requiresPython.trim(), dependencies: compact, excludeNewer } };
}

function scriptBlock(source: string): string | null {
  const lines = source.split("\n");
  const start = lines.indexOf(blockStart);
  if (start === -1) return null;
  const content: string[] = [];
  for (const line of lines.slice(start + 1)) {
    if (line === blockEnd) return content.join("\n");
    if (line === "#") content.push("");
    else if (line.startsWith("# ")) content.push(line.slice(2));
    else return null;
  }
  return null;
}

function excludeNewerOf(metadata: Record<string, unknown>): string | null {
  const tool = metadata["tool"];
  const uv = tool !== null && typeof tool === "object" ? (tool as Record<string, unknown>)["uv"] : undefined;
  const value = uv !== null && typeof uv === "object" ? (uv as Record<string, unknown>)["exclude-newer"] : undefined;
  if (value instanceof Date) return value.toISOString();
  if (typeof value !== "string" || Number.isNaN(Date.parse(value))) return null;
  return value;
}
