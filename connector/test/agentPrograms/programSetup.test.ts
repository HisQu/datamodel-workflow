import fs from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import { downloadsByItself, type AgentProgramCheck, type BundledOffer } from "../../src/agentPrograms/agentPrograms.js";
import type { BundledProgram } from "../../src/agentPrograms/bundledPrograms.js";
import { applySetupChoices, programSetupOffer, SetupChoiceError, setupChoicesFromOffer, setupChoicesOf } from "../../src/agentPrograms/programSetup.js";
import { agentProgramOf, claudeAdapter, type AgentProgram } from "../../src/config/agentCatalogue.js";
import { loadConfiguration } from "../../src/config/loadConfiguration.js";
import { temporaryDirectory } from "../support/fixtures.js";

/** A packaged connector's bundled programs: in its own data folder, not downloaded yet. */
function packagedIn(dataDirectory: string): (program: AgentProgram) => BundledProgram {
  return (program) => ({
    program,
    packageName: `fictional-${program.command}`,
    // As Codex's platform packages name theirs: the offer says the program's own version.
    version: "1.0.0-linux-x64",
    releaseVersion: "1.0.0",
    tarballUrl: `https://registry.example/${program.command}.tgz`,
    integrity: "sha512-x",
    folder: path.join(dataDirectory, "agent-programs", `fictional-${program.command}-1.0.0`, "package"),
  });
}

/** The registry, asked for a package's size: 260 MB. */
const registry: typeof fetch = vi.fn(() => Promise.resolve(new Response(null, { headers: { "content-length": "260000000" } })));

function executableIn(folder: string, command: string): string {
  fs.mkdirSync(folder, { recursive: true });
  const file = path.join(folder, process.platform === "win32" ? `${command}.exe` : command);
  fs.writeFileSync(file, "a fictional program");
  return file;
}

function connectorFile(text: string): string {
  const file = path.join(temporaryDirectory("setup-configuration"), "connector.toml");
  fs.writeFileSync(file, text, "utf8");
  return file;
}

describe("the connector's setup offers the bundled agents, as an opt-out (Johannes, 27 Oct)", () => {
  it("offers each bundled program nobody chose, ticked, with its size; where the person's own is installed, theirs is chosen and nothing asked", async () => {
    const dataDirectory = temporaryDirectory("setup-offer");
    const ownCodex = executableIn(temporaryDirectory("own-install"), "codex");
    const offer = await programSetupOffer(loadConfiguration(connectorFile("")), dataDirectory, {
      fetch: registry,
      environment: { PATH: path.dirname(ownCodex), PATHEXT: ".exe" },
      root: temporaryDirectory("fictional-root"),
      bundledProgram: packagedIn(dataDirectory),
    });
    expect(offer.format).toBe("dmw-connector-agent-offer/1");
    expect(offer.agents.map((agent) => [agent.agent_id, agent.proposed])).toEqual([["claude-code", "bundled"], ["codex", "own"]]);
    const [claude, codex] = offer.agents;
    expect(claude).toMatchObject({ name: "Claude Code", version: "1.0.0", size_bytes: 260_000_000, own_path: null });
    // Spec: papercuts 5: the tray asks only the download question, in the PC's language.
    expect(["Download Claude Code (260 MB)?", "Claude Code (260 MB) herunterladen?"]).toContain(claude?.question);
    expect(codex).toMatchObject({ own_path: ownCodex, question: null });
  });

  it("finds the person's own Claude Code in its native installer's folder, which the PATH lacks outside a shell (F117)", async () => {
    const dataDirectory = temporaryDirectory("setup-offer-native");
    const home = temporaryDirectory("fictional-home");
    const ownClaude = executableIn(path.join(home, ".local", "bin"), "claude");
    const offer = await programSetupOffer(loadConfiguration(connectorFile("")), dataDirectory, {
      fetch: registry,
      environment: { PATH: temporaryDirectory("empty-path"), PATHEXT: ".exe", [process.platform === "win32" ? "USERPROFILE" : "HOME"]: home },
      // Not the test host's own root, whose Homebrew or ChatGPT app may hold a real Codex.
      root: temporaryDirectory("fictional-root"),
      bundledProgram: packagedIn(dataDirectory),
    });
    expect(offer.agents.map((agent) => [agent.agent_id, agent.proposed])).toEqual([["claude-code", "own"], ["codex", "bundled"]]);
    expect(offer.agents[0]).toMatchObject({ own_path: ownClaude, question: null });
  });

  it("offers nothing for a program already chosen or already here, nor from a run from source", async () => {
    const dataDirectory = temporaryDirectory("setup-offer-none");
    const bundledProgram = packagedIn(dataDirectory);
    const codex = agentProgramOf({ adapter: "@agentclientprotocol/codex-acp" });
    if (codex === null) throw new Error("no program");
    executableIn(bundledProgram(codex).folder, "codex");
    const chosen = loadConfiguration(connectorFile(`[agents.claude-code]\nprogram = "own"\n`));
    expect((await programSetupOffer(chosen, dataDirectory, { fetch: registry, environment: {}, bundledProgram })).agents).toEqual([]);
    expect((await programSetupOffer(loadConfiguration(connectorFile("")), dataDirectory, { fetch: registry, environment: {} })).agents).toEqual([]);
  });

  it("asks in a terminal what the tray asks: Download means bundled, no question keeps the proposal, nobody to ask leaves it open", async () => {
    const dataDirectory = temporaryDirectory("setup-terminal");
    const ownCodex = executableIn(temporaryDirectory("own-install-terminal"), "codex");
    const offer = await programSetupOffer(loadConfiguration(connectorFile("")), dataDirectory, {
      fetch: registry,
      environment: { PATH: path.dirname(ownCodex), PATHEXT: ".exe" },
      root: temporaryDirectory("fictional-root"),
      bundledProgram: packagedIn(dataDirectory),
      presentation: "terminal",
    });
    const claudeQuestion = offer.agents[0]?.question;
    expect(claudeQuestion).toContain("on this PC's page in DMW");
    expect(claudeQuestion).not.toContain("DMW Connector menu");
    const asked: string[] = [];
    const answered = await setupChoicesFromOffer(offer, (question) => { asked.push(question); return Promise.resolve(true); });
    expect(asked).toEqual([claudeQuestion]);
    expect(answered).toEqual([{ agentId: "claude-code", program: "bundled" }, { agentId: "codex", program: "own" }]);
    expect(await setupChoicesFromOffer(offer, () => Promise.resolve(false))).toContainEqual({ agentId: "claude-code", program: "own" });
    expect(await setupChoicesFromOffer(offer, null)).toEqual([{ agentId: "codex", program: "own" }]);
  });

  it("checks the setup's answers before pairing, for agents with the choice only, and writes them after", () => {
    const file = connectorFile("");
    const configuration = loadConfiguration(file);
    for (const answer of ["opencode=bundled", "nobody=own", "claude-code=latest", "claude-code"]) {
      expect(() => setupChoicesOf(configuration, [answer]), answer).toThrow(SetupChoiceError);
    }
    applySetupChoices(file, setupChoicesOf(configuration, ["claude-code=bundled", "codex=own"]));
    const written = loadConfiguration(file);
    expect(written.agents["claude-code"]?.program).toBe("bundled");
    expect(written.agents["codex"]?.program).toBe("own");
  });

  it("has a packaged connector fetch a bundled program by itself only once someone chose it", () => {
    const claude = agentProgramOf({ adapter: claudeAdapter });
    if (claude === null) throw new Error("no program");
    const waiting: BundledOffer = { version: "1.0.0", present: false, downloadable: true };
    const missing = (bundled: BundledOffer, choice: "bundled" | "own" = "bundled"): AgentProgramCheck => ({ kind: "missing", program: claude, choice, bundled, installed: null });
    expect(downloadsByItself({ program: "bundled" }, missing(waiting))).toBe(true);
    // Nobody chose: it waits for Download on the PC's page.
    expect(downloadsByItself({}, missing(waiting))).toBe(false);
    expect(downloadsByItself({ program: "bundled" }, missing({ ...waiting, present: true }))).toBe(false);
    expect(downloadsByItself({ program: "bundled" }, missing({ ...waiting, downloadable: false }))).toBe(false);
    expect(downloadsByItself({ program: "own" }, missing(waiting, "own"))).toBe(false);
  });
});
