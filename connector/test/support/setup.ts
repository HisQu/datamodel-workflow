import { afterAll } from "vitest";

import { removeTemporaryDirectories } from "./fixtures.js";

afterAll(() => {
  removeTemporaryDirectories();
});
