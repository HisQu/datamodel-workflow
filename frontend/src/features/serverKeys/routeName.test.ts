import fs from "node:fs";
import path from "node:path";
import { expect, it } from "vitest";
import { deriveServerRouteId } from "./routeName";

// Spec: F124's contract (PRV-059) derives a lowercase route ID from a readable name,
// replaces runs of unsupported characters with '-', and limits it to 64 characters.
it.each([
  ["Anthropic Server", "anthropic-server"],
  ["  OpenAI  / Server!  ", "openai-server-"],
  ["9_API.v2-Test", "9_api.v2-test"],
  ["München Server", "m-nchen-server"],
  ["A".repeat(65), "a".repeat(64)],
  ["", null],
  ["   ", null],
  ["💡", null],
  ["_Server", null],
  [".Server", null],
  ["-Server", null],
])("derives %j as %j, respecting the server's published route ID rule", (name, expected) => {
  const schema = JSON.parse(
    fs.readFileSync(path.resolve(import.meta.dirname, "../../../../schema/openapi.json"), "utf8"),
  ) as {
    components: { schemas: { ServerKeyRequestBody: { properties: { route_id: { pattern: string } } } } };
  };
  const routeId = deriveServerRouteId(name);
  expect(routeId).toBe(expected);
  if (routeId !== null)
    expect(routeId).toMatch(new RegExp(schema.components.schemas.ServerKeyRequestBody.properties.route_id.pattern));
});
