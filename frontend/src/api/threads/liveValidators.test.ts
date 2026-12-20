/// <reference types="node" />
import { fileURLToPath } from "node:url";
import { execFileSync } from "node:child_process";
import { describe, expect, it } from "vitest";

// Two Node processes start here: 0.7 s alone, over vitest's 5 s default when the gate loads the CPU.
const SPAWNS_NODE_TWICE_TIMEOUT_MS = 30_000;

describe("standalone live validators", () => {
  it("is current and validates without runtime code generation", { timeout: SPAWNS_NODE_TWICE_TIMEOUT_MS }, () => {
    const cwd = fileURLToPath(new URL("../../../", import.meta.url));
    execFileSync(process.execPath, ["scripts/generate-live-validators.mjs", "--check"], { cwd });
    const output = execFileSync(
      process.execPath,
      [
        "--disallow-code-generation-from-strings",
        "--input-type=module",
        "-e",
        `
      import { validateEntry, validateSettings, validateBindings, validateListing, validateServerMessage } from "./src/api/generated/threadLive/validators.mjs";
      for (const validate of [validateEntry, validateSettings, validateBindings, validateListing, validateServerMessage]) {
        if (validate(null) || validate({}) || !validate.errors?.length) throw new Error("Invalid data was accepted");
      }
      if (!validateServerMessage({type: "resync_required", thread_id: "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a", last_entry_number: 5})) {
        console.log(JSON.stringify(validateServerMessage.errors));
      } else console.log("valid");
    `,
      ],
      { encoding: "utf8", cwd },
    );
    expect(output.trim()).toBe("valid");
  });
});
