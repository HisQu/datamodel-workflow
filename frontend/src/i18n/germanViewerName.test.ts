import { expect, it } from "vitest";
import i18n from ".";
import { namedPerson } from "../features/threads/data/namedPerson";

// Spec: the orchestrator's UI wording brief, item 9 (walk guide, 2 Nov): with the viewer as the person, German
// read "Von Sie geforkt aus", and `reviews:you` was English. The viewer is "Sie" in German, so each sentence that
// names the viewer takes "Sie" where it stands.
it("reads as German when the person a sentence names is the viewer", async () => {
  await i18n.loadLanguages("de");
  const german = i18n.getFixedT("de");
  expect(german("reviews.you")).toBe(german("threads.people.you"));
  const you = german("threads.people.you");
  expect(german("threads.events.forkedBy", { user: you })).not.toMatch(/\bvon Sie\b/i);
  expect(german("reviews.item.approvedBy", { names: you })).not.toMatch(/\bvon Sie\b/i);
});

// Spec: F155 (3 Nov, decided 10:58): a result's page read "Arbeitsstand von Sie" and "von Sie, vor 3 Min."; it reads
// "von Ihnen" where the person is the viewer, and the person's name otherwise. In English, "Working state of you"
// reads "Your working state".
it("names the viewer in a result's sentences as German and English say it, and anyone else by name", async () => {
  await i18n.loadLanguages(["de", "en"]);
  const people = { nameOf: (userId: string) => (userId === "viewer" ? i18n.getFixedT("de")("threads.people.you") : "Anna Fiktiv"), currentUserId: "viewer" };
  const values = { time: "vor 3 Min.", statements: 2, newer: 0 };
  const german = i18n.getFixedT("de");
  for (const key of ["data.lineage.workingState", "data.curation.by", "data.lineage.pending", "data.lineage.newer", "data.lineage.inboxEntry"]) {
    expect(german(key, { ...values, ...namedPerson(people, "viewer") })).toMatch(/\bvon Ihnen\b/);
    expect(german(key, { ...values, ...namedPerson(people, "someone") })).toContain("Anna Fiktiv");
  }
  expect(german("data.provenance.review", namedPerson(people, "viewer"))).toBe("Ihre Prüfung");
  expect(german("data.provenance.review", namedPerson(people, "someone"))).toContain("Anna Fiktiv");
  const english = i18n.getFixedT("en");
  expect(english("data.lineage.workingState", namedPerson({ ...people, nameOf: () => "you" }, "viewer"))).toBe("Your working state");
  expect(english("data.provenance.review", namedPerson({ ...people, nameOf: () => "you" }, "viewer"))).toBe("Your review");
});
