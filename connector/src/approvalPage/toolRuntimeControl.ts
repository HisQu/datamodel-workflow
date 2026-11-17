/**
 * A tool runtime as the PC's own page shows it (plan CI-4.6): whether the tools that need it
 * can run here. Python tools need the uv DMW pins, which the connector downloads when the
 * first tool runs, or when the owner asks here.
 */
export interface ToolRuntimePageEntry {
  readonly runtime: "python";
  readonly state: "ready" | "not_downloaded" | "downloading" | "failed" | "unavailable";
  /** What the runtime runs on, such as `uv 0.9.17`; `null` where it can't run. */
  readonly version: string | null;
  /** The download's size once its host told it. */
  readonly size_bytes: number | null;
  readonly received_bytes: number;
  /** Why the last download failed. */
  readonly problem: string | null;
}

/** What the page may do with the PC's tool runtimes: show them, and set one up before its first tool. */
export interface ToolRuntimeControl {
  entries(): readonly ToolRuntimePageEntry[];
  /** Starts downloading what the runtime needs; whether it started. */
  download(runtime: "python"): boolean;
}

/** Parses a write to the tool runtime part of the page; `null` if it is not one. */
export function toolRuntimeActionOf(path: string, body: unknown): { readonly runtime: "python" } | null {
  if (path !== "/api/tool-runtimes/download" || body === null || typeof body !== "object") return null;
  return (body as Record<string, unknown>)["runtime"] === "python" ? { runtime: "python" } : null;
}
