import fs from "node:fs";
import path from "node:path";
import { expect, it } from "vitest";
import { fitThreadTitle, THREAD_TITLE_MAX_LENGTH } from "./threadsApi";

const SCHEMA = path.resolve(import.meta.dirname, "..", "..", "..", "..", "schema", "openapi.json");

it("holds the server's title limit, as schema/openapi.json declares it for starts and forks", () => {
  const schemas = (
    JSON.parse(fs.readFileSync(SCHEMA, "utf8")) as {
      components: { schemas: Record<string, { properties: { title: { maxLength: number } } }> };
    }
  ).components.schemas;
  expect(schemas["StartThreadBody"]?.properties.title.maxLength).toBe(THREAD_TITLE_MAX_LENGTH);
  expect(schemas["ForkBody"]?.properties.title.maxLength).toBe(THREAD_TITLE_MAX_LENGTH);
});

it("counts characters as the server does, not UTF-16 units", () => {
  const title = "𝔇".repeat(THREAD_TITLE_MAX_LENGTH + 5);
  expect(Array.from(fitThreadTitle(title))).toHaveLength(THREAD_TITLE_MAX_LENGTH);
});
