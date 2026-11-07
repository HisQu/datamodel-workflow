import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { migrateAgentSetups, type DedicatedLogin } from "../../src/config/agentSetupMigration.js";
import { ConfigurationWriter } from "../../src/config/configurationWriter.js";
import { loadConfiguration } from "../../src/config/loadConfiguration.js";
import type { LogFields, Logger, LogLevel } from "../../src/logging/logger.js";
import { agentProfileDirectory, dedicatedProfileUsed } from "../../src/routes/acp/adapterLaunch.js";
import { temporaryDirectory } from "../support/fixtures.js";

/**
 * Moving existing installations to the accepted default (agent-profiles.md AP-1; the lead's decision 1 A, 7 Nov):
 * new installations and those without a dedicated login get the person's own setup plus DMW; one with a dedicated
 * login keeps DMW's own profile, written once by the config owner, so no upgrade signs anyone out. The login comes
 * from the agent's own status answer, never from its files.
 */

interface LoggedLine {
  readonly level: LogLevel;
  readonly event: string;
  readonly fields: LogFields;
}

interface Installation {
  readonly file: string;
  readonly data: string;
  readonly lines: LoggedLine[];
  readonly asked: string[];
  migrate(answer?: DedicatedLogin): Promise<"changed" | "unchanged">;
  readonly deadlines: number[];
  text(): string | null;
}

function installation(text: string | null): Installation {
  const root = temporaryDirectory("setup-migration");
  const file = path.join(root, "connector.toml");
  const data = path.join(root, "data");
  if (text !== null) fs.writeFileSync(file, text, "utf8");
  const lines: LoggedLine[] = [];
  const asked: string[] = [];
  const deadlines: number[] = [];
  const logger: Logger = {
    log: (level, event, fields = {}) => lines.push({ level, event, fields }),
    child: () => logger,
  };
  return {
    file,
    data,
    lines,
    asked,
    deadlines,
    migrate: (answer = "signed_out") =>
      migrateAgentSetups({
        configurationFile: file,
        logger,
        dedicatedProfile: {
          used: (agentId) => dedicatedProfileUsed(data, agentId),
          // C1-P1's status read in DMW's own profile owns the deadline it is given (accountStatus.ts, at most 60 s).
          login: (agentId, deadlineMilliseconds) => {
            asked.push(agentId);
            deadlines.push(deadlineMilliseconds);
            return Promise.resolve(answer);
          },
        },
      }),
    text: () => (fs.existsSync(file) ? fs.readFileSync(file, "utf8") : null),
  };
}

/** DMW's own profile folder in use, with a fictional credentials file that says "signed in": the migration must never read it. */
function usedDedicatedFolder(data: string, agentId = "claude-code"): void {
  const folder = agentProfileDirectory(data, agentId);
  fs.mkdirSync(folder, { recursive: true });
  fs.writeFileSync(path.join(folder, ".credentials.json"), JSON.stringify({ fictionalAccount: { signedIn: true } }));
}

const profileOf = (file: string, agentId = "claude-code") => loadConfiguration(file).agents[agentId]?.profile;

describe("moving installations to the person's own setup plus DMW (AP-1, decision 1 A)", () => {
  it("gives a new installation the person's own setup plus DMW, without asking the agent", async () => {
    const fresh = installation(null);
    await fresh.migrate();
    expect(profileOf(fresh.file)).toBe("user");
    expect(fresh.asked).toEqual([]);
    expect(fresh.lines).toContainEqual({ level: "info", event: "agent_setup_migrated", fields: { agent: "claude-code", profile: "user", reason: "no_dedicated_folder" } });
  });

  it("gives an installation without a dedicated login its own setup plus DMW, as the agent says and not as its files say", async () => {
    const existing = installation(`[[servers]]\norigin = "https://dmw.example.invalid"\n`);
    usedDedicatedFolder(existing.data);
    await existing.migrate("signed_out");
    expect(profileOf(existing.file)).toBe("user");
    expect(existing.asked).toEqual(["claude-code"]);
    expect(existing.text()).toContain('origin = "https://dmw.example.invalid"');
  });

  // Sol r1 S4 (design note A12, I-2): only a missing folder means "no login there". One DMW can't list (an access or
  // I/O failure) is asked about, so a passing failure never writes the person's own setup over a dedicated login.
  it("asks the agent when DMW's own profile folder can't be listed, and writes what it says", async () => {
    const unreadable = installation(`[[servers]]\norigin = "https://dmw.example.invalid"\n`);
    const folder = agentProfileDirectory(unreadable.data, "claude-code");
    fs.mkdirSync(path.dirname(folder), { recursive: true });
    // A file where the folder belongs: listing it fails, and not because it is missing.
    fs.writeFileSync(folder, "fictional, not a folder");
    await unreadable.migrate("signed_in");
    expect(unreadable.asked).toEqual(["claude-code"]);
    expect(profileOf(unreadable.file)).toBe("dedicated");
  });

  it("keeps an installation with a dedicated login on DMW's own profile, written once", async () => {
    const signedIn = installation(`# my notes\n[agents.claude-code]\nprogram = "own"\n`);
    usedDedicatedFolder(signedIn.data);
    expect(await signedIn.migrate("signed_in")).toBe("changed");
    expect(profileOf(signedIn.file)).toBe("dedicated");
    expect(signedIn.text()).toContain("# my notes");
    expect(signedIn.lines).toContainEqual({ level: "info", event: "agent_setup_migrated", fields: { agent: "claude-code", profile: "dedicated", reason: "dedicated_login" } });
    const once = signedIn.text();
    await signedIn.migrate("signed_out");
    expect(signedIn.text()).toBe(once);
    expect(signedIn.asked).toEqual(["claude-code"]);
    expect(signedIn.lines.filter((line) => line.event === "agent_setup_migrated")).toHaveLength(1);
  });

  it("never re-decides: signing in to DMW's own profile later keeps the person's own setup", async () => {
    const later = installation(null);
    await later.migrate();
    usedDedicatedFolder(later.data);
    const before = later.text();
    await later.migrate("signed_in");
    expect(later.text()).toBe(before);
    expect(profileOf(later.file)).toBe("user");
    expect(later.asked).toEqual([]);
  });

  it("leaves a profile the owner wrote, and a table with its own program, without asking the agent", async () => {
    for (const text of [`[agents.claude-code]\nprofile = "dedicated"\n`, `[agents.claude-code]\ncommand = ["my-claude-acp"]\nprofile = "user"\n`]) {
      const owned = installation(text);
      usedDedicatedFolder(owned.data);
      await owned.migrate("signed_in");
      expect(owned.text()).toBe(text);
      expect(owned.asked).toEqual([]);
    }
  });

  it("writes nothing when the agent cannot say in time, logs it, and asks again at the next start", async () => {
    const unclear = installation(null);
    usedDedicatedFolder(unclear.data);
    expect(await unclear.migrate("unknown")).toBe("unchanged");
    expect(unclear.text()).toBeNull();
    expect(unclear.lines).toContainEqual({ level: "warn", event: "agent_setup_migration_deferred", fields: { agent: "claude-code", reason: "login_unknown" } });
    await unclear.migrate("unknown");
    expect(unclear.asked).toEqual(["claude-code", "claude-code"]);
    // Within the status read's own limit (accountStatus.ts: at most 60 s).
    expect(unclear.deadlines.every((deadline) => deadline > 0 && deadline <= 60_000)).toBe(true);
  });

  it("skips an agent the owner turned off", async () => {
    const text = `[agents.claude-code]\nenabled = false\n`;
    const off = installation(text);
    usedDedicatedFolder(off.data);
    expect(await off.migrate("signed_in")).toBe("unchanged");
    expect(off.text()).toBe(text);
    expect(off.asked).toEqual([]);
  });

  it("leaves a file it cannot change safely as it is, and logs what to add by hand", async () => {
    const text = `agents = { claude-code = { program = "own" } }\n`;
    const inline = installation(text);
    usedDedicatedFolder(inline.data);
    await inline.migrate("signed_in");
    expect(inline.text()).toBe(text);
    expect(inline.lines).toContainEqual(expect.objectContaining({ level: "error", event: "agent_setup_migration_refused", fields: expect.objectContaining({ agent: "claude-code", profile: "dedicated" }) as LogFields }));
  });

  it("decides again inside the writer's lock: two migrations at once write once and lose no other change", async () => {
    const shared = installation(null);
    usedDedicatedFolder(shared.data);
    let answerFirst: (answer: DedicatedLogin) => void = () => undefined;
    let firstAsks: () => void = () => undefined;
    const firstAsked = new Promise<void>((resolve) => { firstAsks = resolve; });
    const quiet: Logger = { log: () => undefined, child: () => quiet };
    const migration = (dedicatedLogin: () => Promise<DedicatedLogin>) =>
      migrateAgentSetups({ configurationFile: shared.file, logger: quiet, dedicatedProfile: { used: (agentId) => dedicatedProfileUsed(shared.data, agentId), login: dedicatedLogin } });
    const first = migration(() => new Promise<DedicatedLogin>((resolve) => { answerFirst = resolve; firstAsks(); }));
    await firstAsked;
    expect(await migration(() => Promise.resolve("signed_in"))).toBe("changed");
    new ConfigurationWriter(shared.file).setAgentsAtOnce(3);
    answerFirst("signed_out");
    expect(await first).toBe("unchanged");
    expect(profileOf(shared.file)).toBe("dedicated");
    expect(loadConfiguration(shared.file).limits.agents_at_once).toBe(3);
  });

  it("touches only agents whose default is the person's own setup", async () => {
    const fresh = installation(null);
    usedDedicatedFolder(fresh.data, "codex");
    await fresh.migrate("signed_in");
    expect(fresh.text()).not.toContain("[agents.codex]");
    expect(fresh.text()).not.toContain("[agents.opencode]");
    expect(fresh.asked).not.toContain("codex");
  });
});
