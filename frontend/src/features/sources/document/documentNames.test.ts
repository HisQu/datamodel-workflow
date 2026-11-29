import { expect, it } from "vitest";
import { documentDisplayName } from "./documentNames";

it.each<[Readonly<Record<string, string>>, string]>([
  [{ title: " Fictional chapter " }, "Fictional chapter"],
  [{ title: "  " }, "V12/0003"],
  [{}, "V12/0003"],
])("names a document by its title, else its key: %j", (metadata, name) => {
  expect(documentDisplayName({ key: "V12/0003", metadata })).toBe(name);
});
