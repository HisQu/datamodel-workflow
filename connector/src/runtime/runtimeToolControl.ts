import type { ToolRuntimeControl, ToolRuntimePageEntry } from "../approvalPage/toolRuntimeControl.js";
import type { UvProgram } from "../tools/python/uvProgram.js";

/** The running connector's Python tools for the PC's own page (plan CI-4.6); none while they are turned off. */
export function runtimeToolControl(uv: UvProgram | null): ToolRuntimeControl {
  return {
    entries: () => (uv === null ? [] : [pythonEntry(uv)]),
    download: () => uv !== null && uv.download(),
  };
}

function pythonEntry(uv: UvProgram): ToolRuntimePageEntry {
  const readiness = uv.readiness();
  const entry = { runtime: "python" as const, state: readiness.kind, version: null, size_bytes: null, received_bytes: 0, problem: null };
  switch (readiness.kind) {
    case "ready":
      return { ...entry, version: readiness.version };
    case "not_downloaded":
      return { ...entry, version: readiness.version, size_bytes: readiness.sizeBytes };
    case "downloading":
      return { ...entry, version: readiness.version, size_bytes: readiness.totalBytes, received_bytes: readiness.receivedBytes };
    case "failed":
      return { ...entry, version: readiness.version, problem: readiness.problem };
    case "unavailable":
      return entry;
  }
}
