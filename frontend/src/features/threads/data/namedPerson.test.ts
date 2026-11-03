import { expect, it } from "vitest";
import i18n from "../../../i18n";
import { namedPerson } from "./namedPerson";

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
