import { expect, it } from "vitest";
import i18n from "../../i18n";
import { namedPerson } from "./namedPerson";

// Spec: F155 (3 Nov, decided 10:58): a result's page read "Arbeitsstand von Sie" and "von Sie, vor 3 Min."; it reads
// "von Ihnen" where the person is the viewer, and the person's name otherwise. In English, "Working state of you"
// reads "Your working state".
it("names the viewer in a result's sentences as German and English say it, and anyone else by name", async () => {
  await i18n.loadLanguages(["de", "en"]);
  const people = {
    nameOf: (userId: string) => (userId === "viewer" ? i18n.getFixedT("de")("threads.people.you") : "Anna Fiktiv"),
    currentUserId: "viewer",
  };
  const values = { time: "vor 3 Min.", statements: 2, newer: 0, count: 2 };
  const german = i18n.getFixedT("de");
  for (const key of [
    "data.lineage.workingState",
    "data.curation.by",
    "data.lineage.pending",
    "data.lineage.newer",
    "data.lineage.inboxEntry",
    "discussion.openedBy",
    "data.dataset.versionFacts",
  ]) {
    expect(german(key, { ...values, ...namedPerson(people, "viewer") })).toMatch(/\b[Vv]on Ihnen\b/);
    expect(german(key, { ...values, ...namedPerson(people, "someone") })).toContain("Anna Fiktiv");
  }
  expect(german("data.provenance.review", namedPerson(people, "viewer"))).toBe("Ihr Review");
  expect(german("data.provenance.review", namedPerson(people, "someone"))).toContain("Anna Fiktiv");
  // A provenance row's value after its label "Angefordert von" / "Lief auf" (28 Nov review: "Lief auf dem PC von Sie").
  expect(german("data.provenance.person", namedPerson(people, "viewer"))).toBe("Ihnen");
  expect(german("data.provenance.pc", namedPerson(people, "viewer"))).toBe("Ihrem PC");
  expect(german("data.provenance.pc", namedPerson(people, "someone"))).toBe("dem PC von Anna Fiktiv");
  // Sentences naming two people say which one is the viewer by their own form (28 Nov review: "von Sie").
  expect(german("threads.events.hostChanged", { to: "Sie", from: "Anna Fiktiv", context: "toYou" })).toBe(
    "Jetzt von Ihnen ausgeführt, vorher von Anna Fiktiv.",
  );
  expect(german("threads.events.hostChanged", { to: "Anna Fiktiv", from: "Sie", context: "fromYou" })).toBe(
    "Jetzt von Anna Fiktiv ausgeführt, vorher von Ihnen.",
  );
  expect(german("reviews.collaboration.requests.asked", { from: "Sie", to: "Anna Fiktiv", context: "you" })).toBe(
    "Sie baten Anna Fiktiv",
  );
  const english = i18n.getFixedT("en");
  expect(english("data.lineage.workingState", namedPerson({ ...people, nameOf: () => "you" }, "viewer"))).toBe(
    "Your working state",
  );
  expect(english("data.provenance.review", namedPerson({ ...people, nameOf: () => "you" }, "viewer"))).toBe(
    "Your review",
  );
});
