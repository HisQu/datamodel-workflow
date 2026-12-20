import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { expect, it } from "vitest";

// Spec: screen and help prose never says a retired name, in either language or case:
// Thread (ADR-0041 D5) and Workflow (Johannes, 3 Nov 2026: Prozessschema / process schema).
const RETIRED = [
  {
    rule: "E-thread-name",
    file: "threads",
    // Each probe alone: any case, and inside a German compound.
    shown: {
      locale: ["Open a tHrEaD", "THREADS", "Den Threadverlauf öffnen"],
      help: ["# Thread\n\nFind your threads.\n"],
    },
    kept: [
      { thread: "Run {{thread}}", threads: "Durchläufe", config: "Set threads.connector_hub.public_origin" },
      "# Runs {#thread}\n[Runs](/help/threads#start)\n`ThreadId`\n```toml\n[threads.server_keys]\n```\n",
    ],
  },
  {
    rule: "E-workflow-name",
    file: "workflows",
    // The product name "Datamodel Workflow" is a name and stays, exactly as written (Johannes,
    // 4 Nov 2026); any other workflow beside it, or the name in another case, is still refused.
    shown: {
      locale: [
        "Open a wOrKfLoW",
        "Unter-Workflow öffnen",
        "Workflowgraph",
        "datamodel workflow",
        "Datamodel Workflows",
      ],
      help: ["# Workflow graph\n\nOpen a workflow.\n", "# Datamodel Workflow\n\nStart a workflow.\n"],
    },
    kept: [
      {
        workflow: "Process schema {{workflow}}",
        list: "Prozessschemata",
        item: "Format `dmw-workflow/2`",
        name: "Datamodel Workflow",
      },
      "# Willkommen beim Datamodel Workflow (DMW) {#workflow}\n[Process schemas](/help/workflows#start)\n`WorkflowId`\n```toml\n[workflows.library]\n```\n",
    ],
  },
];

for (const { rule, file, shown, kept } of RETIRED) {
  it.each(["en", "de"])(`${rule}: rejects the old name in %s locales and help, without a baseline`, (language) => {
    // The repository's shape: the web app with no components, and the connector's empty catalogues.
    const repository = fs.mkdtempSync(path.join(os.tmpdir(), "dmw-screen-wording-"));
    const root = path.join(repository, "frontend");
    try {
      const scripts = path.join(root, "scripts");
      fs.mkdirSync(scripts, { recursive: true });
      for (const name of ["check-screen-wording.mjs", "copyRules.mjs", "localeTexts.mjs"]) {
        fs.copyFileSync(fileURLToPath(new URL(name, import.meta.url)), path.join(scripts, name));
      }
      fs.writeFileSync(path.join(scripts, "screen-wording-baseline.json"), "{}");
      fs.mkdirSync(path.join(repository, "connector/src/locales"), { recursive: true });
      for (const catalogue of ["page.json", "tray.json"])
        fs.writeFileSync(path.join(repository, "connector/src/locales", catalogue), '{"de":{},"en":{}}');
      for (const locale of ["en", "de"]) {
        fs.mkdirSync(path.join(root, "src/i18n/locales", locale), { recursive: true });
        fs.mkdirSync(path.join(root, "src/features/help/content", locale), { recursive: true });
      }
      const localeFile = path.join(root, "src/i18n/locales", language, `${file}.json`);
      const helpFile = path.join(root, "src/features/help/content", language, `${file}.md`);
      const check = () =>
        spawnSync(process.execPath, [path.join(scripts, "check-screen-wording.mjs")], { encoding: "utf8" });
      const probes = [
        ...shown.locale.map((text) => [localeFile, JSON.stringify({ title: text })]),
        ...shown.help.map((text) => [helpFile, text]),
      ];
      for (const [target, text] of probes) {
        fs.writeFileSync(target, text);
        const result = check();
        expect(result.status, result.stderr).toBe(1);
        expect(result.stderr).toContain(rule);
        fs.writeFileSync(target, target === localeFile ? "{}" : "");
      }
      // Identifiers, item formats and link targets keep the old word; only the displayed prose changes. The bare
      // fixture breaks other rules (the copy rules), so the check must finish and say nothing of this one.
      fs.writeFileSync(localeFile, JSON.stringify(kept[0]));
      fs.writeFileSync(helpFile, kept[1]);
      const result = check();
      expect(result.stderr).not.toMatch(/^\s+at /m);
      expect(result.stderr).not.toContain(rule);
    } finally {
      fs.rmSync(repository, { recursive: true, force: true });
    }
  });
}
