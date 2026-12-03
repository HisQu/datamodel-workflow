import { expect, it } from "vitest";
import { clauseLinks, type ClauseReading } from "./clauseReadings";
import "regest-view-host";

// Spec: Daniel's clause (contract of 25 Nov): a clause read as a whole is a row of the statement that has it, naming its
// members, and each member says which clause it is part of; link rows in both directions, never nested, nothing twice;
// a clause names its statements as a list, with commas, as his page does (review of 25 Nov).
it("links a clause's owner to its members and each member back to its owner", () => {
  const reading = { line: { shown: { key: "r#20" } }, clause: { iri: "<clause>" }, owners: ["r#1"], members: ["r#3", "r#4"] } as unknown as ClauseReading;
  const links = clauseLinks([reading], () => "Non-Obstanz", { partOf: "Teil von", of: "von" });
  expect(links.get("r#1")).toEqual([{ label: "Non-Obstanz", lead: "", targets: ["r#3", "r#4"], listed: true }]);
  expect(links.get("r#3")).toEqual([{ label: "Teil von", lead: "Non-Obstanz von", targets: ["r#1"], listed: true }]);
  expect(links.get("r#4")).toEqual(links.get("r#3"));
  expect(links.has("r#20")).toBe(false);
});
