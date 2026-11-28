import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { ProjectedHumanStep } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { chipToneClass } from "../../../ui/styles/chipStyles";
import { outranksWoke, rowStatus } from "./runStateLabels";
import ThreadStatusBadge from "./ThreadStatusBadge";
import type { ThreadDisplayStatus } from "./threadStatus";

const waiting = (audience: ProjectedHumanStep["audience"]): ProjectedHumanStep => ({ request_entry: 7, step_key: "review", response_kind: "text", audience });

interface Shown {
  readonly status?: ThreadDisplayStatus;
  readonly step?: ProjectedHumanStep | null;
  readonly hostName?: string | null;
  readonly seen?: boolean;
}

function badge({ status = "input", step = null, hostName = null, seen }: Shown): string {
  return renderToStaticMarkup(createElement(ThreadStatusBadge, { status, waiting: step, hostName, seen, compact: true }));
}

async function label(language: "en" | "de", shown: Shown): Promise<string> {
  await i18n.changeLanguage(language);
  // The words on the badge, without its hover text.
  return badge(shown).replace(/<[^>]*>/g, "");
}

describe("the Input badge of a Run someone else hosts", () => {
  // Spec: Johannes, 4 Nov 07:23 and 07:42: another person's waiting Run under "Geteilt" must not read as if he had to
  // act; its badge names whose turn it is, "Wartet auf Patrick". A request its writers answer, a saved Run's (its host
  // alone) or a live Run's (W-22), waits on the host who runs it.
  it("names the host when the Run's writers answer the request", async () => {
    expect(await label("en", { step: waiting("host"), hostName: "Hanna" })).toBe("Waiting for Hanna");
    expect(await label("de", { step: waiting("host"), hostName: "Hanna" })).toBe("Wartet auf Hanna");
    expect(await label("de", { step: waiting("participants"), hostName: "Hanna" })).toBe("Wartet auf Hanna");
  });

  // Spec: the brief of 4 Nov: the viewer's own Runs keep "Eingabe" (F54).
  it("stays Input on the viewer's own Run", async () => {
    expect(await label("en", { step: waiting("host") })).toBe("Input");
    expect(await label("de", { step: waiting("host") })).toBe("Eingabe");
    expect(await label("de", { step: waiting("participants") })).toBe("Eingabe");
  });

  // Spec: W-22 slice 1: a review is the curators' or the memory owner's, whoever hosts; the host isn't whose turn it
  // is, and the viewer may be one of them.
  it("never names the host for a review its owners decide", async () => {
    for (const audience of ["change_set_curators", "result_curators", "memory_owner"] as const) {
      expect(await label("de", { step: waiting(audience), hostName: "Hanna" })).toBe("Eingabe");
    }
  });
});

describe("the badge says a Run's progress in his colours", () => {
  // Spec: Johannes, 4 Nov 09:28: "needs input (blue)". That a Run's status is never its connection module C now
  // decides (test_thread_status.py, test_a_run_says_its_progress_never_its_connection).
  it("is blue while a person step waits for its input", async () => {
    await i18n.changeLanguage("de");
    expect(badge({ step: waiting("host") })).toContain(chipToneClass("info"));
  });

  // Spec: Johannes, 4 Nov 09:28: "done (green)"; T3 Code's own source (a21d7887, SidebarThreadRow.tsx ~709, Sidebar.logic.ts
  // ~882; the orchestrator, 23:36): Done shows only while the viewer hasn't opened the Run since it finished; a quiet,
  // seen row shows no label.
  it("says Done in green until its viewer opened the Run, then nothing", async () => {
    expect(await label("de", { status: "done", seen: false })).toBe("Fertig");
    expect(await label("en", { status: "done", seen: false })).toBe("Done");
    expect(badge({ status: "done", seen: false })).toContain(chipToneClass("success"));
    expect(badge({ status: "done", seen: true })).toBe("");
  });

  // Spec: accepted 09:43: a pending approval goes blue, a person's to act; T3 Code: Approval is its own label.
  it("says Approval in blue, never folded into Input", async () => {
    expect(await label("de", { status: "approval" })).toBe("Freigabe");
    expect(await label("en", { status: "approval" })).toBe("Approval");
    expect(badge({ status: "approval" })).toContain(chipToneClass("info"));
  });

  // Spec: T3 Code shows no label on a quiet row; Johannes, 4 Nov 07:23: another person's Run waiting on its host still
  // says "Wartet auf Patrick" (kept, 23:36).
  it("shows nothing for a Run idle mid-Workflow, but names another person's host", async () => {
    expect(await label("de", { status: "ready" })).toBe("");
    expect(await label("de", { status: "ready", hostName: "Hanna" })).toBe("Wartet auf Hanna");
  });
});

// Spec: T3 Code's labels (the orchestrator, 23:36, from its source): Input, Approval, Working, Failed, Done while unseen;
// nothing for ready, closed and offline (the connection shows apart). A turn not started yet waits, as its step says, the
// way T3 Code names a session still connecting apart from Working (run-view-polish, fault 2 of the 28 Nov image review:
// "Arbeitet" while the step said "Wartet auf den Start").
describe("the T3 labels a Run row shows", () => {
  it.each([
    ["input", "Eingabe", "Input"],
    ["working", "Arbeitet", "Working"],
    ["waiting", "Wartet", "Waiting"],
    ["failed", "Fehlgeschlagen", "Failed"],
    // Its person cancelled its step: the word its step and that turn's ending say (run-view-polish, Sol r1 finding 1).
    ["cancelled", "Abgebrochen", "Cancelled"],
    ["closed", "", ""],
    ["offline", "", ""],
  ] as const)("shows %s as %j / %j", async (status, de, en) => {
    expect(await label("de", { status })).toBe(de);
    expect(await label("en", { status })).toBe(en);
  });
});

// Spec: T3 Code's precedence (the orchestrator, 23:36): Approval > Input > Working > Failed > Woke > Done > none. A woken
// Run's "Woke" gives way to those four and takes Done's place.
it("lets Approval, Input, Working and Failed outrank Woke, and Woke outrank Done", () => {
  expect((["approval", "input", "working", "waiting", "failed"] as const).map(outranksWoke)).toEqual([true, true, true, true, true]);
  expect((["done", "ready", "closed", "offline"] as const).map(outranksWoke)).toEqual([false, false, false, false]);
});

// Spec: the orchestrator, 5 Nov 08:49, on Johannes's 08:45 words ("when there is action to do, it halts the run anyways"):
// a Run whose review or result waits for this person shows Eingabe, also when module C says it is ready (a send-back
// makes its producing step due on request); a Run working on it keeps Working.
it("shows Input for a ready Run whose item waits for the person, and leaves other statuses as they are", () => {
  expect(rowStatus("ready", true)).toBe("input");
  expect(rowStatus("ready", false)).toBe("ready");
  expect((["working", "approval", "failed", "done"] as const).map((status) => rowStatus(status, true))).toEqual(["working", "approval", "failed", "done"]);
});

describe("a Run whose waiting step can't be answered where it waits", () => {
  // Spec: the orchestrator's walk on 710adf694, faults 1 and 2: the badge says the step is blocked, with why on hover,
  // never Input or "Waiting for" a host who may not answer.
  it("reads Blocked, with why on hover, over Input and whom it waits for", async () => {
    await i18n.changeLanguage("en");
    const shown = renderToStaticMarkup(createElement(ThreadStatusBadge, { status: "input", waiting: waiting("host"), hostName: "Konrad", blocked: "Why it is blocked" }));
    expect(shown.replace(/<[^>]*>/g, "")).toBe("Blocked");
    expect(shown).toContain('title="Why it is blocked"');
  });
});

describe("a held Run whose fork completed its process schema", () => {
  // Spec: Sol on a7efba949: after the fork completed, the held Run's host read Input and others "Waiting for <host>",
  // though nobody answers its step; the badge says the fork completed it, in two or three words.
  it("reads that a fork completed it, over Input and whom it waits for", async () => {
    for (const [language, words] of [["en", "Completed in a fork"], ["de", "In einem Fork abgeschlossen"]] as const) {
      await i18n.changeLanguage(language);
      for (const hostName of [null, "Konrad"]) {
        const shown = renderToStaticMarkup(createElement(ThreadStatusBadge, { status: "input", waiting: waiting("host"), hostName, completedInFork: true }));
        expect(shown.replace(/<[^>]*>/g, "")).toBe(words);
      }
    }
  });
});
