/**
 * Small checks that turn untyped JSON from the server into typed values. A response that
 * breaks the API contract raises `JsonContractError`, which the HTTP client reports as an
 * unexpected response. Nothing is cast unchecked.
 */
export class JsonContractError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "JsonContractError";
  }
}

export type JsonObject = Readonly<Record<string, unknown>>;

export function readObject(value: unknown, context: string): JsonObject {
  if (!isJsonObject(value)) {
    throw new JsonContractError(`Expected ${context} to be a JSON object.`);
  }
  return value;
}

export function isJsonObject(value: unknown): value is JsonObject {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function readString(object: JsonObject, member: string): string {
  const value = object[member];
  if (typeof value !== "string") {
    throw new JsonContractError(`Expected "${member}" to be a string.`);
  }
  return value;
}

export function readOptionalString(object: JsonObject, member: string): string | undefined {
  const value = object[member];
  if (value === undefined || value === null) {
    return undefined;
  }
  if (typeof value !== "string") {
    throw new JsonContractError(`Expected "${member}" to be a string when present.`);
  }
  return value;
}

export function readLiteral<const T extends string>(
  object: JsonObject,
  member: string,
  expected: T,
): T {
  const value = readString(object, member);
  if (value !== expected) {
    throw new JsonContractError(`Expected "${member}" to be "${expected}".`);
  }
  return expected;
}
