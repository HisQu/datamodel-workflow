import { expect, test } from "vitest";
import { ApiError, apiError, requireData } from "./errors";

test("preserves the backend rule code and support identity", () => {
  const error = apiError(new Response(null, { status: 409 }), {
    detail: { code: "thread.revision_conflict", message: "Reload this thread", error_id: "support-id" },
  });
  expect(error).toMatchObject({ status: 409, code: "thread.revision_conflict", errorId: "support-id", message: "Reload this thread" });
});

test("understands string HTTP errors and safely falls back for unknown payloads", () => {
  expect(apiError(new Response(null, { status: 401 }), { detail: "Invalid credentials" }).message).toBe("Invalid credentials");
  expect(apiError(new Response(null, { status: 500 }), "Private raw response").message).toBe("Request failed (500)");
});

test("unwraps inferred successful data and rejects unsuccessful or empty responses", () => {
  const account = { id: "account" };
  expect(requireData({ data: account, response: new Response(null, { status: 200 }) })).toBe(account);
  expect(() => requireData({ error: { detail: "Forbidden" }, response: new Response(null, { status: 403 }) })).toThrow(ApiError);
  expect(() => requireData({ response: new Response(null, { status: 204 }) })).toThrow("no response data");
});
