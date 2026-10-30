import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { expect, it } from "vitest";

// Spec: ADR-0041 D5: screen and help prose never says Thread, in either language or case.
it.each(["en", "de"])("rejects the old name in %s locales and help, without a baseline", (language) => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "dmw-wd6a-wording-"));
  try {
    const scripts = path.join(root, "scripts");
    fs.mkdirSync(scripts);
    for (const file of ["check-screen-wording.mjs", "localeTexts.mjs"]) {
      fs.copyFileSync(fileURLToPath(new URL(file, import.meta.url)), path.join(scripts, file));
    }
    fs.writeFileSync(path.join(scripts, "screen-wording-baseline.json"), "{}");
    for (const locale of ["en", "de"]) {
      fs.mkdirSync(path.join(root, "src/i18n/locales", locale), { recursive: true });
      fs.mkdirSync(path.join(root, "src/features/help/content", locale), { recursive: true });
    }
    const localeFile = path.join(root, "src/i18n/locales", language, "threads.json");
    const helpFile = path.join(root, "src/features/help/content", language, "threads.md");
    for (const [file, text] of [
      [localeFile, JSON.stringify({ title: "Open a tHrEaD", hint: "THREADS" })],
      [helpFile, "# Thread\n\nFind your threads.\n"],
    ]) {
      fs.writeFileSync(file, text);
      const result = spawnSync(process.execPath, [path.join(scripts, "check-screen-wording.mjs")], { encoding: "utf8" });
      expect(result.status, result.stderr).toBe(1);
      expect(result.stderr).toContain("E-thread-name");
      fs.writeFileSync(file, file === localeFile ? "{}" : "");
    }
    // Identifiers and link targets retain thread; only the displayed prose changes.
    fs.writeFileSync(localeFile, JSON.stringify({ thread: "Run {{thread}}", threads: "Durchläufe", config: "Set threads.connector_hub.public_origin" }));
    fs.writeFileSync(helpFile, "# Runs {#thread}\n[Runs](/help/threads#start)\n`ThreadId`\n```toml\n[threads.server_keys]\n```\n");
    const result = spawnSync(process.execPath, [path.join(scripts, "check-screen-wording.mjs")], { encoding: "utf8" });
    expect(result.status, result.stderr).toBe(0);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});
