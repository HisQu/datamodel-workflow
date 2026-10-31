import fs from "node:fs";
import os from "node:os";
import path from "node:path";

import { removeFolder } from "../../src/storage/folderRemoval.js";

export default function setup(): () => Promise<void> {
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
