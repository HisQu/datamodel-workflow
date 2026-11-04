import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { ProjectedHumanStep } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { chipToneClass } from "../../../ui/styles/chipStyles";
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

  // Spec: Johannes, 4 Nov 09:28: "done (green) ... read (grey)"; accepted 09:41 ("ok accepted true"): read means done
  // and opened, as T3 Code's Completed shows only until the thread is visited (`hasUnseenCompletion`).
  it("says a done Run in green until its viewer opened it, then in grey", async () => {
    expect(await label("de", { status: "done", seen: false })).toBe("Erledigt");
    expect(await label("en", { status: "done", seen: false })).toBe("Completed");
    expect(badge({ status: "done", seen: false })).toContain(chipToneClass("success"));
    expect(badge({ status: "done", seen: true })).not.toContain(chipToneClass("success"));
  });

  // Spec: accepted 09:43 ("Yes"): "Freigabe ausstehend" goes blue with needs input, a person's to act.
  it("says a pending approval in blue", async () => {
    await i18n.changeLanguage("de");
    expect(badge({ status: "approval" })).toContain(chipToneClass("info"));
  });

  // Spec: accepted 09:43: a Run idle mid-Workflow shows blue "Eingabe", and under Geteilt names the host, whose Run it
  // is, as a waiting person step does.
  it("says Input while a Workflow waits for a person to go on, naming another person's host", async () => {
    expect(await label("de", { status: "ready" })).toBe("Eingabe");
    expect(await label("de", { status: "ready", hostName: "Hanna" })).toBe("Wartet auf Hanna");
    expect(badge({ status: "ready" })).toContain(chipToneClass("info"));
  });
});

// Spec: Johannes, 4 Nov 23:06: a Run row's state is one of T3 Code's four, "Input / Eingabe", Working, Done, Error;
// 23:17: "It could be waiting too if its in a tool call". The badge maps what module C decides onto those four; the
// hover still says what exactly (details on hover).
describe("the four states a Run row shows", () => {
  it.each([
    ["approval", "input"],
    ["ready", "input"],
    ["waiting", "working"],
    ["offline", "working"],
    ["closed", "done"],
    ["failed", "failed"],
  ] as const)("shows %s as %s", async (status, shown) => {
    expect(await label("de", { status })).toBe(i18n.t(`threads.status.${shown}.label`));
    expect(await label("en", { status })).toBe(i18n.t(`threads.status.${shown}.label`));
  });
});
