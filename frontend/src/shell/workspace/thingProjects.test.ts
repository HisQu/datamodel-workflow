import { describe, expect, it } from "vitest";
import { projectForPlace } from "./thingProjects";

const READABLE = ["project-a", "project-b"];
const held = (...projects: string[]) => ({ kind: "held", projects }) as const;

// Spec: Q-37 and the orchestrator's decisions of 19 Nov: a thing opens in its own project; a section in the default
// project (the last worked in, else the only one, else the chooser); never a guess between two projects; a thing
// that can't be found or read says so, never "no project".
describe("where a place opens (Q-37)", () => {
  it("opens a thing in its own project, whichever project the tab or the person was in", () => {
    expect(projectForPlace(held("project-b"), "project-a", null, READABLE)).toEqual({ kind: "open", projectId: "project-b" });
    expect(projectForPlace(held("project-a"), null, "project-a", READABLE)).toEqual({ kind: "open", projectId: "project-a" });
  });

  it("opens a section in the project last worked in, else the only one, else lets the person choose", () => {
    expect(projectForPlace(null, null, "project-b", READABLE)).toEqual({ kind: "open", projectId: "project-b" });
    expect(projectForPlace(null, null, null, ["project-a"])).toEqual({ kind: "open", projectId: "project-a" });
    expect(projectForPlace(null, null, null, READABLE)).toEqual({ kind: "choose", choices: READABLE });
    // A project last worked in that the person can't open any more is no answer.
    expect(projectForPlace(null, null, "project-gone", READABLE)).toEqual({ kind: "choose", choices: READABLE });
  });

  it("never guesses between two projects that hold a thing, and keeps the preferred one among them", () => {
    expect(projectForPlace(held(...READABLE), null, null, READABLE)).toEqual({ kind: "choose", choices: READABLE });
    expect(projectForPlace(held(...READABLE), null, "project-b", READABLE)).toEqual({ kind: "open", projectId: "project-b" });
  });

  it("says a thing was not found or can't be read, and never opens it in the project last worked in", () => {
    expect(projectForPlace({ kind: "unreachable", reason: "notFound" }, null, "project-a", READABLE)).toEqual({ kind: "unreachable", reason: "notFound" });
    expect(projectForPlace({ kind: "unreachable", reason: "refused" }, "project-a", null, READABLE)).toEqual({ kind: "unreachable", reason: "refused" });
  });

  // An item names no project of its own: a library's item belongs to every project that pins it.
  it("shows an item the person may read in the tab's project, and outside every project lets them choose", () => {
    expect(projectForPlace({ kind: "anyProject" }, "project-a", "project-b", READABLE)).toEqual({ kind: "open", projectId: "project-a" });
    expect(projectForPlace({ kind: "anyProject" }, null, "project-b", READABLE)).toEqual({ kind: "choose", choices: READABLE });
  });
});
