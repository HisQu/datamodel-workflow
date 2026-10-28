import { expect, it } from "vitest";
import { documentActivity } from "./documentActivity";

it("follows the newest move of a Thread about the document, on any of its versions", () => {
  // Spec: review S3: Documents reads what it shows again when an acceptance there moved.
  const thread = (subject: string | null, lastEntryAt: string) => ({ subject, lastEntryAt });
  const threads = [
    thread("d1@aaa", "2026-10-28T10:00:00Z"),
    thread("d1@bbb#head", "2026-10-28T11:00:00Z"),
    thread("d10@aaa", "2026-10-28T12:00:00Z"),
    thread(null, "2026-10-28T13:00:00Z"),
  ];
  expect(documentActivity(threads, "d1")).toBe("2026-10-28T11:00:00Z");
  expect(documentActivity(threads, "d2")).toBeNull();
  expect(documentActivity(null, "d1")).toBeNull();
});
