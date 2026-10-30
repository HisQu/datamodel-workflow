import fs from "node:fs";
import path from "node:path";

import { expect, it } from "vitest";

import { readPairingRecord, writePairingRecord } from "../../src/identity/pairingRecord.js";
import { temporaryDirectory } from "../support/fixtures.js";

// Spec: owner's R3 steer: successful re-pairing removes earlier ended facts for this server only.
it("replaces the pairing and clears earlier ended facts without removing current or unrelated files", () => {
  const directory = temporaryDirectory("pairing-ended");
  const oldEnd = path.join(directory, "pairing-ended-fictional-old.json");
  const newEnd = path.join(directory, "pairing-ended-fictional-new.json");
  const unrelated = path.join(directory, "journal.json");
  const fact = JSON.stringify({ reason: "revoked", at: "2026-10-30T00:00:00Z" });
  fs.writeFileSync(oldEnd, fact);
  fs.writeFileSync(newEnd, fact);
  fs.writeFileSync(unrelated, "{}");
  const record = { server_origin: "https://dmw.example.invalid", connector_id: "fictional-new", public_key: "fictional", paired_at: "2026-10-30T00:00:00Z" };
  writePairingRecord(directory, record);
  expect(readPairingRecord(directory)).toEqual(record);
  expect(fs.existsSync(oldEnd)).toBe(false);
  expect(fs.readFileSync(newEnd, "utf8")).toBe(fact);
  expect(fs.readFileSync(unrelated, "utf8")).toBe("{}");
});
