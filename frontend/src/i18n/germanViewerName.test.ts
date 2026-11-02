import { expect, it } from "vitest";
import i18n from ".";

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
