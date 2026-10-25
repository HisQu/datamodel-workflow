import { afterAll, afterEach, vi } from "vitest";

import { removeTemporaryDirectories } from "./fixtures.js";

afterEach(async () => {
  vi.restoreAllMocks();
  await removeTemporaryDirectories();
});
afterAll(removeTemporaryDirectories);
