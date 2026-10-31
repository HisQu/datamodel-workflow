import type { TestProject } from "vitest/node";

import type { GtaInstallation } from "../../src/gta/gtaInstallation.js";
import { installTestGta, uvIsInstalled } from "./gtaTestInstallation.js";

declare module "vitest" {
  interface ProvidedContext {
    gtaInstallation: GtaInstallation;
  }
}

/** Installs the pinned GTA once, before any test file needs it (a few seconds when cached). */
export default async function setup(project: TestProject): Promise<void> {
  if (uvIsInstalled()) {
    const started = performance.now();
    try {
      project.provide("gtaInstallation", await installTestGta());
    } finally {
      process.stdout.write(`Pinned GTA setup: ${(performance.now() - started).toFixed(0)} ms\n`);
    }
  }
}
