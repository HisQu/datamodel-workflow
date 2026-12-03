import { describe, expect, it } from "vitest";
import { readAmount, readDate, type AmountReadingShape, type DateReadingShape } from "./valueReadings";
import { type Individual, type NestedDescription } from "./statementModel";
import "regest-view-host";

// A fictional data model in the shape of a register's date records and amounts; no real term.
const M = "https://example.invalid/fictional#";
const individual = (iri: string, classes: string[], name: string | null = null): Individual => ({ iri, name, words: null, classes, lines: [] });
const text = (value: string) => ({ kind: "text" as const, text: value });
const DATES: DateReadingShape = { classes: [`${M}DateRecord`], year: `${M}year`, month: `${M}month`, day: `${M}day`, calendar: `${M}calendar`, expression: `${M}words` };
const AMOUNTS: AmountReadingShape = { classes: [`${M}Amount`], value: `${M}value`, unit: `${M}unit` };
const isOf = (description: NestedDescription) => (classes: readonly string[]) => description.individual.classes.some((iri) => classes.includes(iri));
const dateRecord: NestedDescription = {
  individual: individual("urn:date1", [`${M}DateRecord`]),
  rows: [
    { property: `${M}year`, values: [text("1455")] },
    { property: `${M}month`, values: [text("--08")] },
    { property: `${M}day`, values: [text("---26")] },
    { property: `${M}calendar`, values: [{ kind: "term", iri: `${M}julian` }] },
    { property: `${M}words`, values: [text("26 aug. 1455")] },
    { property: `${M}unit`, values: [{ kind: "term", iri: `${M}dayUnit` }] },
  ],
};

describe("dates and amounts read as one value (Daniel's viewer, the bar, 4 Nov; usability round 3: dates took 7 rows)", () => {
  it("reads a date record as one date in the reader's language, with its calendar and the source's own words", () => {
    // Spec: usability round 3, P2: "Show 26 Aug 1455 (Julian) · terminal date ... with the structure on request".
    const read = readDate(dateRecord, DATES, isOf(dateRecord), "en");
    expect(read?.text).toBe("26 Aug 1455");
    expect(readDate(dateRecord, DATES, isOf(dateRecord), "de")?.text).toBe("26. Aug. 1455");
    expect(read?.year).toBe(1455);
    expect(read?.calendar).toEqual({ kind: "term", iri: `${M}julian` });
    expect(read?.original).toBe("26 aug. 1455");
    // What the reading doesn't use still shows (Sol R6's rule: the card drops nothing).
    expect(read?.rest.map((row) => row.property)).toEqual([`${M}unit`]);
  });

  it("reads a year alone as a year, and anything not of the profile's date classes as written", () => {
    const yearOnly: NestedDescription = { individual: dateRecord.individual, rows: [{ property: `${M}year`, values: [text("1455")] }] };
    expect(readDate(yearOnly, DATES, isOf(yearOnly), "en")?.text).toBe("1455");
    const place: NestedDescription = { individual: individual("urn:place", [`${M}Place`]), rows: dateRecord.rows };
    expect(readDate(place, DATES, isOf(place), "en")).toBeNull();
    expect(readDate(dateRecord, null, isOf(dateRecord), "en")).toBeNull();
  });

  it("keeps a day the reading can't show, when there is no month to show it with", () => {
    // Spec: Sol review R9 (4 Nov): year 1455 and day ---26 without a month read "1455", and the day stays as a row;
    // the card drops nothing the data says (Sol R6's rule).
    const dayWithoutMonth: NestedDescription = { individual: dateRecord.individual, rows: [{ property: `${M}year`, values: [text("1455")] }, { property: `${M}day`, values: [text("---26")] }] };
    const read = readDate(dayWithoutMonth, DATES, isOf(dayWithoutMonth), "en");
    expect(read?.text).toBe("1455");
    expect(read?.rest.map((row) => row.property)).toEqual([`${M}day`]);
  });

  it("reads an amount as its value and unit, keeping its other rows", () => {
    // Spec: usability round 3, P2: "Show 8 marks of silver".
    const silver = individual("urn:silver", [`${M}Currency`], "mark of silver");
    const amount: NestedDescription = {
      individual: individual("urn:amount1", [`${M}Amount`]),
      rows: [{ property: `${M}value`, values: [text("8")] }, { property: `${M}unit`, values: [{ kind: "individual", individual: silver }] }],
    };
    const read = readAmount(amount, AMOUNTS, isOf(amount));
    expect(read?.value).toBe("8");
    expect(read?.unit).toEqual({ kind: "individual", individual: silver });
    expect(read?.rest).toEqual([]);
  });
});
