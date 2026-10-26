#!/usr/bin/env node
// Prints a model catalogue in the shape of Codex's `codex debug models`, with fictional
// models, for the catalogue tests. Its first argument picks what it does instead.
const mode = process.argv[2] ?? "catalogue";

if (mode === "hang") {
  setInterval(() => {}, 1000);
} else if (mode === "fail") {
  process.stderr.write("not signed in\n");
  process.exit(2);
} else if (mode === "bad_row") {
  // One row the protocol would refuse (a model ID over 200 characters) among good ones.
  process.stdout.write(JSON.stringify({ models: [{ slug: "m".repeat(300), context_window: 1000 }, { slug: "fake-model-a", context_window: 120000 }] }));
} else if (mode === "flood") {
  process.stdout.write("x".repeat(9 * 1024 * 1024));
} else {
  process.stdout.write(
    JSON.stringify({
      models: [
        { slug: "fake-model-a", display_name: "Fake model A", context_window: 120000, max_context_window: 400000, visibility: "list" },
        { slug: "fake-model-b", display_name: "Fake model B", context_window: 64000, visibility: "list" },
        { slug: "fake-model-hidden", context_window: 32000, visibility: "hide" },
        { slug: "fake-model-without-window", visibility: "list" },
        { slug: "fake-model-odd", context_window: "large", visibility: "list" },
      ],
    }),
  );
}
