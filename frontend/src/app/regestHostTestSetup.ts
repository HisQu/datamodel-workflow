import { beforeAll, vi } from "vitest";

// A test file whose modules load the shared regest view runs with DMW as the view's host, as the app does from its start
// (App.tsx). Its host is provided after the file's own modules and mocks: a module this setup loaded itself would escape
// a test's vi.mock. A file that never loads the view's host module doesn't load DMW's host (app/regestHost.tsx) and its
// imports either; most test files don't, and loading it in each of them took a large share of the suite's import time.
const regestView = vi.hoisted(() => ({ loaded: false }));

vi.mock("../vendor/regest-view/host", async (importOriginal) => {
  regestView.loaded = true;
  return await importOriginal<object>();
});

beforeAll(async () => {
  if (regestView.loaded) await import("./regestHost");
});
