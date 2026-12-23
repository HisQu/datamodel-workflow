// The reader fixture: DMW's real document reader on a recorded worked example, built into self-contained HTML pages
// that a headless renderer turns into pictures in seconds (T3's html_preview, or any browser), with no server, no
// database and no fleet walk. Every change to the reader can be looked at beside the reference this way; the fleet
// walk stays for the final pictures with the real server.
//
//   node scripts/reader-fixture/render.mjs --out <dir> [--example rg-iii-01482-johannes-zadelman]
//        [--view ../server/seed/rg/items/artifacts/abox-view.json] [--python <server python>] [--refresh]
//
// Writes <dir>/example.json once (the example's recorded statements and the ontology's terms, from the server's seed;
// --refresh writes it again) and one page per variant: <dir>/<language>-<theme>[-entities].html, and
// <dir>/generic-<theme>.html for a project without a view item.
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { build } from "vite";

const FRONTEND = path.resolve(import.meta.dirname, "../..");
const SERVER = path.resolve(FRONTEND, "../server");
const { values } = parseArgs({
  options: {
    out: { type: "string" },
    example: { type: "string", default: "rg-iii-01482-johannes-zadelman" },
    view: { type: "string", default: path.join(SERVER, "seed/rg/items/artifacts/abox-view.json") },
    python: { type: "string" },
    refresh: { type: "boolean", default: false },
    // Names kept, so a profile of the page reads (measure.mjs --profile).
    unminified: { type: "boolean", default: false },
  },
});
if (values.out === undefined) throw new Error("--out <dir> is required: where the pages go.");
const out = path.resolve(values.out);
mkdirSync(out, { recursive: true });

const examplePath = path.join(out, "example.json");
if (values.refresh || !existsSync(examplePath)) {
  const exporter = path.join(import.meta.dirname, "export_example.py");
  const [command, ...prefix] = values.python === undefined ? ["uv", "run", "--no-sync", "python"] : [values.python];
  const exported = spawnSync(command, [...prefix, exporter, values.example, examplePath], {
    cwd: SERVER,
    stdio: "inherit",
    env: { ...process.env, PYTHONPATH: [path.join(SERVER, "src"), SERVER].join(path.delimiter) },
  });
  if (exported.status !== 0)
    throw new Error(`The export of ${values.example} failed (exit ${String(exported.status)}).`);
}

const buildDir = path.join(out, "build");
await build({
  configFile: path.join(FRONTEND, "vite.config.ts"),
  root: FRONTEND,
  logLevel: "warn",
  resolve: { alias: { "reader-fixture-example": examplePath, "reader-fixture-view": path.resolve(values.view) } },
  build: {
    outDir: buildDir,
    emptyOutDir: true,
    sourcemap: false,
    ...(values.unminified ? { minify: false } : {}),
    assetsInlineLimit: Number.MAX_SAFE_INTEGER,
    cssCodeSplit: false,
    modulePreload: false,
    chunkSizeWarningLimit: Number.MAX_SAFE_INTEGER,
    rollupOptions: { input: path.join(import.meta.dirname, "index.html"), output: { codeSplitting: false } },
  },
});

// One file per page: the built script and style inlined, so the renderer needs nothing beside it.
const built = path.join(buildDir, "scripts/reader-fixture/index.html");
const asset = (reference) => readFileSync(path.join(buildDir, reference.replace(/^\//, "")), "utf-8");
const page = readFileSync(built, "utf-8")
  .replace(
    /<script type="module" crossorigin src="([^"]+)"><\/script>/,
    (_, src) => `<script type="module">${asset(src).replaceAll("</script", "<\\/script")}</script>`,
  )
  .replace(/<link rel="stylesheet" crossorigin href="([^"]+)">/, (_, href) => `<style>${asset(href)}</style>`);
if (page.includes(' src="/') || page.includes(' href="/'))
  throw new Error("A built asset was not inlined; the pages would not stand alone.");
rmSync(buildDir, { recursive: true, force: true });

const variants = ["light", "dark"].flatMap((theme) => [
  ...[false, true].map((entities) => ({
    name: `de-${theme}${entities ? "-entities" : ""}`,
    options: { language: "de", theme, entities, view: true },
  })),
  { name: `en-${theme}`, options: { language: "en", theme, entities: false, view: true } },
  { name: `generic-${theme}`, options: { language: "de", theme, entities: false, view: false } },
]);
for (const { name, options } of variants) {
  writeFileSync(
    path.join(out, `${name}.html`),
    page.replace("<head>", `<head><script>window.READER_FIXTURE = ${JSON.stringify(options)};</script>`),
  );
}
console.log(`${String(variants.length)} pages in ${out}: ${variants.map((variant) => variant.name).join(", ")}`);
