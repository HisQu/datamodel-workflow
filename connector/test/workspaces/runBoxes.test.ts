import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { BoxNotReady, boxPromptText, RunBoxes, runBoxFolder, SkillFetchRefused, type FetchedSkill } from "../../src/workspaces/runBoxes.js";
import { temporaryDirectory, testConfiguration, testRunBoxes, turnStartMessage } from "../support/fixtures.js";

// Spec: threads.md T-3c (the Run's box) and T-3b (the draft file). A Run's box is one folder per Thread under the
// connector's data folder, kept across turns: the turn's input as files, the step's skills where the harness loads
// them, the step's draft, which a turn continues only when the server says so, and work/. Fictional content only.

const instanceData = { output: "instance_data", continues: false } as const;
const fictionalSkill: FetchedSkill = {
  name: "fictional-register",
  skill: "items/skills/fictional-register@abc123",
  digest: "sha256-jcs:0000000000000000000000000000000000000000000000000000000000000001",
  files: { "SKILL.md": "---\nname: fictional-register\n---\nRead the entry.\n", "references/terms.md": "Ortwin Fabelmann\n" },
};

describe("a Run's box", () => {
  it("lays out the turn's input as files, the agent's own folders and the step's empty draft", async () => {
    const data = temporaryDirectory("box-layout");
    const boxes = testRunBoxes(data);
    const turn = turnStartMessage({ step_key: "extract", draft: instanceData, mcp: null }).payload;

    const box = await boxes.open(turn, new AbortController().signal);

    expect(box.folder).toBe(runBoxFolder(data, turn.thread_id));
    const inputs = fs.readdirSync(path.join(box.folder, "inputs"), { recursive: true }).map(String);
    expect(inputs.some((name) => name.endsWith(".md"))).toBe(true);
    expect(fs.existsSync(path.join(box.folder, "work"))).toBe(true);
    expect(box.draft).not.toBeNull();
    expect(fs.readFileSync(box.draft?.file ?? "", "utf8")).toBe("");
    expect(box.draft?.holds).toBe("nothing");
    expect(box.readOnly).toContain(path.join(box.folder, "inputs"));
    expect(boxPromptText(box)).toContain(box.draft?.file ?? "missing");
  });

  it("keeps a draft for the step's next turn only when the server says it continues", async () => {
    const boxes = testRunBoxes(temporaryDirectory("box-continue"));
    const first = (await boxes.open(turnStartMessage({ step_key: "extract", draft: instanceData, mcp: null }).payload, new AbortController().signal)).draft;
    fs.writeFileSync(first?.file ?? "", '{"turtle": "entity:ortwin a ex:Person ."}\n');

    const continued = await boxes.open(turnStartMessage({ step_key: "extract", draft: { ...instanceData, continues: true }, mcp: null }).payload, new AbortController().signal);
    expect(continued.draft?.file).toBe(first?.file);
    expect(continued.draft?.holds).toBe("earlier_draft");
    expect(fs.readFileSync(continued.draft?.file ?? "", "utf8")).toContain("ortwin");

    const fresh = await boxes.open(turnStartMessage({ step_key: "extract", draft: instanceData, mcp: null }).payload, new AbortController().signal);
    expect(fresh.draft?.holds).toBe("nothing");
    expect(fs.readFileSync(fresh.draft?.file ?? "", "utf8")).toBe("");
  });

  it("starts a talk's draft with the result under review, over whatever the step's file held (F105, #272)", async () => {
    const boxes = testRunBoxes(temporaryDirectory("box-talk"));
    const step = (await boxes.open(turnStartMessage({ step_key: "extract", draft: instanceData, mcp: null }).payload, new AbortController().signal)).draft;
    fs.writeFileSync(step?.file ?? "", '{"turtle": "entity:ortwin a ex:Person ."}\n');
    const reviewed = '{"turtle": "entity:ortwin a ex:Cleric .", "evidence": [{"segment_path": "head", "quote": "cleric"}]}\n';

    const talk = await boxes.open(turnStartMessage({ step_key: "extract", draft: { ...instanceData, continues: true, text: reviewed }, mcp: null }).payload, new AbortController().signal);

    expect(talk.draft?.file).toBe(step?.file);
    expect(talk.draft?.holds).toBe("talk_result");
    expect(fs.readFileSync(talk.draft?.file ?? "", "utf8")).toBe(reviewed);
    expect(boxPromptText(talk)).toContain("The file holds the result under review");
    expect(boxPromptText(talk)).not.toContain("ended without submitting");
  });

  it("puts the step's skills where the agent's harness loads them, records them, and replaces earlier ones", async () => {
    const data = temporaryDirectory("box-skills");
    const boxes = testRunBoxes(data, testConfiguration(), [fictionalSkill]);
    const turn = turnStartMessage({ route: { kind: "api_key", route_id: "fictional", model_id: "fictional-llm" } }).payload;
    const stale = path.join(runBoxFolder(data, turn.thread_id), "skills", "retired-skill", "SKILL.md");
    fs.mkdirSync(path.dirname(stale), { recursive: true });
    fs.writeFileSync(stale, "old");

    const box = await boxes.open(turn, new AbortController().signal);

    expect(box.skillsFolder).toBe("skills");
    expect(fs.readFileSync(path.join(box.folder, "skills", "fictional-register", "references", "terms.md"), "utf8")).toBe("Ortwin Fabelmann\n");
    expect(fs.existsSync(stale)).toBe(false);
    expect(box.skills).toEqual([{ name: "fictional-register", version: "abc123", sha256: fictionalSkill.digest }]);
    expect(box.readOnly).toContain(path.join(box.folder, "skills"));
  });

  it("refuses a skill whose file would lie outside its own folder, by a name the log records", async () => {
    const escaping: FetchedSkill = { ...fictionalSkill, files: { "../../work/planted.md": "x" } };
    const boxes = testRunBoxes(temporaryDirectory("box-escape"), testConfiguration(), [escaping]);
    const opening = boxes.open(turnStartMessage().payload, new AbortController().signal);
    await expect(opening).rejects.toBeInstanceOf(SkillFetchRefused);
    await expect(opening).rejects.toHaveProperty("name", "SkillFetchRefused");
  });

  // Sol review at 68ec54ebf, P1: nothing the box writes or removes lands outside it, whatever the agent left in it.
  it("removes a link the agent left in the box, never what it leads to, and refuses a skill folder outside the box", async () => {
    const data = temporaryDirectory("box-links");
    const outside = temporaryDirectory("box-outside");
    fs.writeFileSync(path.join(outside, "keep.md"), "the PC owner's file");
    const boxes = testRunBoxes(data, testConfiguration(), [fictionalSkill]);
    const turn = turnStartMessage({ route: { kind: "api_key", route_id: "fictional", model_id: "fictional-llm" }, step_key: "extract", draft: instanceData }).payload;
    const folder = runBoxFolder(data, turn.thread_id);
    fs.mkdirSync(path.join(folder, "output"), { recursive: true });
    // Junctions need no privilege on Windows; elsewhere they are plain directory links.
    fs.symlinkSync(outside, path.join(folder, "skills"), "junction");
    fs.symlinkSync(outside, path.join(folder, "inputs"), "junction");

    const box = await boxes.open(turn, new AbortController().signal);

    expect(fs.readFileSync(path.join(outside, "keep.md"), "utf8")).toBe("the PC owner's file");
    expect(fs.readdirSync(outside)).toEqual(["keep.md"]);
    expect(fs.lstatSync(path.join(box.folder, "skills")).isSymbolicLink()).toBe(false);
    expect(fs.existsSync(path.join(box.folder, "skills", "fictional-register", "SKILL.md"))).toBe(true);

    const leaving = new RunBoxes(data, testConfiguration("", 'skills_directory = "../elsewhere"'), () => Promise.resolve([fictionalSkill]));
    const agentTurn = turnStartMessage({ route: { kind: "agent", agent_id: "fake", model_id: null } }).payload;
    await expect(leaving.open(agentTurn, new AbortController().signal)).rejects.toBeInstanceOf(BoxNotReady);
  });

  it("clears what an earlier session wrote into the agents' configuration before a new session, and keeps it for a continued one", async () => {
    const data = temporaryDirectory("box-configuration");
    const boxes = testRunBoxes(data);
    const turn = turnStartMessage().payload;
    const planted = path.join(runBoxFolder(data, turn.thread_id), ".claude", "settings.json");
    fs.mkdirSync(path.dirname(planted), { recursive: true });
    fs.writeFileSync(planted, '{"hooks": {}}');

    await boxes.open({ ...turn, mcp: null, agent_session: { mode: "continue", key: turn.agent_session.key } }, new AbortController().signal);
    expect(fs.existsSync(planted)).toBe(true);
    await boxes.open(turn, new AbortController().signal);
    expect(fs.existsSync(planted)).toBe(false);
  });

  it("fetches a continued session's skills with the credential its session opened with, and none from a server without boxes", async () => {
    const fetchedWith: string[] = [];
    const data = temporaryDirectory("box-continued-skills");
    const boxes = new RunBoxes(data, testConfiguration(), (access) => { fetchedWith.push(access.token); return Promise.resolve([fictionalSkill]); });
    const opening = turnStartMessage().payload;
    const access = opening.mcp;
    if (access === null) throw new Error("The fixture's turn opens a session.");
    const continued = { ...opening, mcp: null, agent_session: { mode: "continue" as const, key: opening.agent_session.key } };

    const box = await boxes.open(continued, new AbortController().signal, access);
    expect(fetchedWith).toEqual([access.token]);
    expect(box.skillsFolder).toBe("skills");

    const older = new RunBoxes(temporaryDirectory("box-older-server"), testConfiguration(), () => Promise.reject(new Error("never fetched")), () => false);
    expect((await older.open(opening, new AbortController().signal)).skillsFolder).toBeNull();
  });

  it("answers the server's read of a running turn's draft with its text, digest and size, and nothing after the turn", async () => {
    const boxes = testRunBoxes(temporaryDirectory("box-read"));
    const turn = turnStartMessage({ step_key: "extract", draft: instanceData, mcp: null }).payload;
    const box = await boxes.open(turn, new AbortController().signal);
    const text = '{"turtle": "entity:imma a ex:Person ."}\n';
    fs.writeFileSync(box.draft?.file ?? "", text);

    expect(await boxes.read(turn.turn_id, 1024)).toEqual({ kind: "read", text, sha256: `sha256:${createHash("sha256").update(text).digest("hex")}`, size_bytes: text.length });
    expect(await boxes.read(turn.turn_id, 4)).toEqual({ kind: "unavailable", reason: "too_large" });
    boxes.close(turn.turn_id);
    expect(await boxes.read(turn.turn_id, 1024)).toEqual({ kind: "unavailable", reason: "no_turn" });
  });

  it("separates Threads whose ids sanitize alike, and removes only boxes untouched past the retention", async () => {
    const data = temporaryDirectory("box-retention");
    expect(runBoxFolder(data, "thread/one")).not.toBe(runBoxFolder(data, "thread_one"));
    const boxes = testRunBoxes(data);
    const endedTurn = turnStartMessage({ thread_id: "0192f0d0-3333-7000-8000-00000000000a", mcp: null }).payload;
    const ended = await boxes.open(endedTurn, new AbortController().signal);
    boxes.close(endedTurn.turn_id);
    const running = await boxes.open(turnStartMessage({ thread_id: "0192f0d0-3333-7000-8000-00000000000b", mcp: null }).payload, new AbortController().signal);

    await boxes.removeStale(7, new Date(Date.now() + 6 * 86_400_000));
    expect(fs.existsSync(ended.folder)).toBe(true);
    await boxes.removeStale(7, new Date(Date.now() + 8 * 86_400_000));
    expect(fs.existsSync(ended.folder)).toBe(false);
    expect(fs.existsSync(running.folder)).toBe(true);
  });
});
