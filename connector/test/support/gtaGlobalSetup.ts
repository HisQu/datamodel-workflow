import fs from "node:fs";
import os from "node:os";
import path from "node:path";

import type { TestProject } from "vitest/node";

import type { GtaInstallation } from "../../src/gta/gtaInstallation.js";
import { removeFolder } from "../../src/storage/folderRemoval.js";
import { installTestGta, uvIsInstalled } from "./gtaTestInstallation.js";

declare module "vitest" {
  interface ProvidedContext {
    gtaInstallation: GtaInstallation;
  }
}

/** Installs the pinned GTA once, before any test file needs it (a few seconds when cached). */
export default async function setup(project: TestProject): Promise<() => Promise<void>> {
  if (uvIsInstalled()) {
    const started = performance.now();
    try {
      project.provide("gtaInstallation", await installTestGta());
    } finally {
      process.stdout.write(`Pinned GTA setup: ${(performance.now() - started).toFixed(0)} ms\n`);
    }
  }
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "dmw-connector-test-"));
  process.env["DMW_TEST_TEMP_ROOT"] = root;
  return async () => {
    delete process.env["DMW_TEST_TEMP_ROOT"];
    const leftovers = fs.readdirSync(root);
    const removed = await removeFolder(root);
    if (leftovers.length > 0 || !removed) {
      throw new Error(`Temporary dmw-* entries left by tests: ${root}: ${leftovers.join(", ")}`);
    }
  };
}
