import { expect, it } from "vitest";
import { ENGLISH, GERMAN } from "./localeResources";

/** The text at a dotted key. */
function textAt(locale: unknown, key: string): string {
  const found = key.split(".").reduce<unknown>((node, part) => (typeof node === "object" && node !== null ? (node as Record<string, unknown>)[part] : undefined), locale);
  if (typeof found !== "string") throw new Error(`no text at ${key}`);
  return found;
}

/** Texts shown on any Run, also one whose steps need no DMW Connector and no LLM, with no word of its needs beside them. */
const ON_EVERY_RUN = [
  "threads.inbox.hostOffer",
  "threads.inbox.hostRequest",
  "threads.inbox.badge_one",
  "threads.inbox.badge_other",
  "refusals.not_host",
  "refusals.already_host",
  "refusals.host_lacks_permission",
  "threads.waits.hostLacks",
  "threads.events.hostChanged",
  "threads.events.hostChanged_fromYou",
  "threads.events.hostChanged_toYou",
  "threads.events.hostingReasons.reopened_by_host",
  "threads.fork.explanation",
  "threads.handOff.kinds.fork.description",
];

it("says nothing of a PC, an agent or a subscription in what every Run shows", () => {
  // Spec: Johannes, 16 Nov (package run-needs-honest), and walk 6 on a4086e0a7: on a Run that needs no connector the
  // screens say nothing false about a PC, an agent or a subscription. The inbox entry, the refusals and the log's lines
  // don't know what the Run needs, so their words are true for both kinds.
  const claims = /\bPCs?\b|agent|subscription|Abonnement/i;
  for (const [language, locale] of [["en", ENGLISH], ["de", GERMAN]] as const) {
    const claiming = ON_EVERY_RUN.filter((key) => claims.test(textAt(locale, key)));
    expect(claiming, language).toEqual([]);
  }
});
