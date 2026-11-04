import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { ProjectedHumanStep } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import ThreadStatusBadge from "./ThreadStatusBadge";

const waiting = (audience: ProjectedHumanStep["audience"]): ProjectedHumanStep => ({ request_entry: 7, step_key: "review", response_kind: "text", audience });

async function label(language: "en" | "de", step: ProjectedHumanStep, hostName: string | null): Promise<string> {
  await i18n.changeLanguage(language);
  const markup = renderToStaticMarkup(createElement(ThreadStatusBadge, { status: "input", request: { step, hostName }, compact: true }));
  // The words on the badge, without its hover text.
  return markup.replace(/<[^>]*>/g, "");
}

describe("the Input badge of a Run someone else hosts", () => {
  // Spec: Johannes, 4 Nov 07:23 and 07:42: another person's waiting Run under "Geteilt" must not read as if he had to
  // act; its badge names whose turn it is, "Wartet auf Patrick". A request its writers answer, a saved Run's (its host
  // alone) or a live Run's (W-22), waits on the host who runs it.
  it("names the host when the Run's writers answer the request", async () => {
    expect(await label("en", waiting("host"), "Hanna")).toBe("Waiting for Hanna");
    expect(await label("de", waiting("host"), "Hanna")).toBe("Wartet auf Hanna");
    expect(await label("de", waiting("participants"), "Hanna")).toBe("Wartet auf Hanna");
  });

  // Spec: the brief of 4 Nov: the viewer's own Runs keep "Eingabe" (F54).
  it("stays Input on the viewer's own Run", async () => {
    expect(await label("en", waiting("host"), null)).toBe("Input");
    expect(await label("de", waiting("host"), null)).toBe("Eingabe");
    expect(await label("de", waiting("participants"), null)).toBe("Eingabe");
  });

  // Spec: W-22 slice 1: a review is the curators' or the memory owner's, whoever hosts; the host isn't whose turn it
  // is, and the viewer may be one of them.
  it("never names the host for a review its owners decide", async () => {
    for (const audience of ["change_set_curators", "result_curators", "memory_owner"] as const) {
      expect(await label("de", waiting(audience), "Hanna")).toBe("Eingabe");
    }
  });
});
