import { describe, expect, it } from "vitest";
import {
  columnFallback,
  columnText,
  formLanguages,
  incompleteLanguages,
  readerName,
  withChoiceKey,
  withColumnText,
  withItemText,
  type Translations,
} from "./bilingualTexts";

const NAME = { field: "name" } as const;
const DESCRIPTION = { field: "description" } as const;

describe("both languages side by side (WD-1+3 D-9)", () => {
  it("puts the reader's language first", () => {
    expect(formLanguages("de-DE")).toEqual(["de", "en"]);
    expect(formLanguages("en")).toEqual(["en", "de"]);
    expect(formLanguages(undefined)).toEqual(["en", "de"]);
  });

  it("shows what each language's reader sees: English from its entry, else the item's own text; German from its entry, else nothing yet", () => {
    const translations: Translations = { en: { name: "Check the entry", description: "A person checks it." } };
    expect(columnText(translations, "en", NAME, "Older source name")).toBe("Check the entry");
    expect(columnText(null, "en", NAME, "Check the entry")).toBe("Check the entry");
    expect(columnText(translations, "de", NAME, "Check the entry")).toBe("");
  });

  it("writes English into an English entry where there is one, so it can't shadow the item's own text", () => {
    const translations: Translations = { en: { name: "Old name", description: "A person checks it." } };
    expect(withColumnText(translations, "en", NAME, "Check the entry")).toEqual({
      en: { name: "Check the entry", description: "A person checks it." },
    });
    expect(withColumnText(null, "en", NAME, "Check the entry")).toBeUndefined();
    // writes an item's own text from the English column and its German entry from the German one.
    {
      const step = { name: "Check the entry", description: "A person checks it.", translations: null };
      expect(withItemText(step, "en", "name", "Check the letter")).toEqual({
        name: "Check the letter",
        description: "A person checks it.",
        translations: null,
      });
      expect(withItemText(step, "de", "name", "Den Brief prüfen")).toEqual({
        ...step,
        translations: { de: { name: "Den Brief prüfen", description: "" } },
      });
    }
  });

  it("makes a German entry with its first text, keeps other languages, and drops the entry once it holds nothing", () => {
    const french: Translations = { fr: { name: "Vérifier l'entrée", description: "Une personne la vérifie." } };
    const named = withColumnText(french, "de", NAME, "Den Eintrag prüfen");
    expect(named).toEqual({ ...french, de: { name: "Den Eintrag prüfen", description: "" } });
    const described = withColumnText(named, "de", DESCRIPTION, "Eine Person prüft ihn.");
    expect(described?.["de"]).toEqual({ name: "Den Eintrag prüfen", description: "Eine Person prüft ihn." });
    expect(withColumnText(withColumnText(described, "de", NAME, ""), "de", DESCRIPTION, "")).toEqual(french);
    expect(withColumnText({ de: { name: "x", description: "" } }, "de", NAME, "")).toBeUndefined();
    // writes and clears one choice's label in a language.
    {
      const yes = { field: "choice_labels", key: "yes" } as const;
      const labelled = withColumnText({ de: { name: "Prüfen", description: "Prüft." } }, "de", yes, "Ja");
      expect(labelled?.["de"]?.choice_labels).toEqual({ yes: "Ja" });
      expect(columnText(labelled, "de", yes, "Yes")).toBe("Ja");
      expect(withColumnText(labelled, "de", yes, "")?.["de"]?.choice_labels).toBeNull();
    }
    // Sol 4c r1 C4: an entry left with nothing doesn't block the save as a half translation.
    // drops a language's entry once removing a choice leaves it empty.
    expect(
      withChoiceKey({ de: { name: "", description: "", choice_labels: { yes: "Ja" } } }, "yes", null),
    ).toBeUndefined();
  });

  it("moves a choice's labels with its key, and drops them with the choice", () => {
    const labelled: Translations = {
      de: { name: "Prüfen", description: "Prüft.", choice_labels: { yes: "Ja", no: "Nein" } },
    };
    expect(withChoiceKey(labelled, "yes", "accept")?.["de"]?.choice_labels).toEqual({ accept: "Ja", no: "Nein" });
    expect(withChoiceKey(labelled, "no", null)?.["de"]?.choice_labels).toEqual({ yes: "Ja" });
  });

  // Sol 4c r1 C3: what a reader sees meanwhile is never hidden behind a blank column.
  it("shows a blank German column what German readers see meanwhile, the item's own text", () => {
    const instructions = { field: "instructions" } as const;
    const german: Translations = { de: { name: "Prüfen", description: "Prüft." } };
    expect(columnFallback(german, "de", instructions, "Old rule")).toBe("Old rule");
    expect(
      columnFallback(
        { de: { name: "Prüfen", description: "Prüft.", instructions: "Neue Regel" } },
        "de",
        instructions,
        "Old rule",
      ),
    ).toBeUndefined();
    expect(columnFallback(german, "en", instructions, "Old rule")).toBeUndefined();
  });

  it("names a language whose entry lacks its name or description, which the format needs both of", () => {
    expect(
      incompleteLanguages({
        de: { name: "Den Eintrag prüfen", description: "" },
        en: { name: "Check", description: "Checks." },
      }),
    ).toEqual(["de"]);
    expect(incompleteLanguages(null)).toEqual([]);
  });
});

describe("an item's name as its reader calls it (change set titles, 14 Dec)", () => {
  const step = {
    name: "Extract person names",
    translations: { de: { name: "Personennamen finden", description: "" } },
  };

  it("takes the translation in the reader's language", () => {
    expect(readerName(step, "de-DE")).toBe("Personennamen finden");
  });

  it("falls back to the primary name where the reader's language has none", () => {
    expect(readerName(step, "en")).toBe("Extract person names");
    expect(
      readerName({ name: "Extract person names", translations: { de: { name: " ", description: "" } } }, "de"),
    ).toBe("Extract person names");
    expect(readerName({ name: "Extract person names" }, "de")).toBe("Extract person names");
  });
});
