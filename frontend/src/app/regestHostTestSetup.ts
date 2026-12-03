import { beforeAll } from "vitest";

// Every test runs with DMW as the shared regest view's host, as the app does from its start (App.tsx). It is loaded
// after the test file's own modules and mocks: a module this setup loaded itself would escape a test's vi.mock.
beforeAll(async () => {
  await import("./regestHost");
});
