import type { ApiSchema } from "../apiSchema";
import { JsonContractError, readInteger, readObject, readString } from "../http/jsonDecoding";

/** A problem as the log keeps it, and as batch items, chunks and rebuilds keep it too: worded by code like every other error (NFR-5, M1). */
export type RecordedProblem = ApiSchema<"RecordedProblem">;

/** A served recorded problem; `null` where the body has none. */
export function readRecordedProblem(value: unknown, what: string): RecordedProblem | null {
  if (value === undefined || value === null) return null;
  const object = readObject(value, what);
  const details = object["details"];
  if (typeof details !== "object" || details === null || Array.isArray(details))
    throw new JsonContractError(`Expected ${what} to have details.`);
  return {
    code: readString(object, "code"),
    title: readString(object, "title"),
    status: readInteger(object, "status"),
    detail: readString(object, "detail"),
    details: details as RecordedProblem["details"],
  };
}
