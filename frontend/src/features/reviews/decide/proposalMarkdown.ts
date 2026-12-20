import type { CandidateListing, ReviewUnit } from "../../../api/content/curationApi";
import type { Review } from "../../../api/content/reviewDecoders";
import { readableChangeSetTitle } from "../../changeSets/changeSetTitle";
import { textFileName } from "../../../shared/files/textDownload";

/**
 * A change set as a Markdown document to download (v1's proposal download, which held
 * the explanation and the generated Turtle): title, state, origin, the reasons given in
 * its history, each unit's statements, the possible duplicates and how they were
 * resolved, and the decisions. Pure; names come from `nameOf`.
 */
export function proposalMarkdown(
  review: Review,
  units: readonly ReviewUnit[],
  candidates: CandidateListing | null,
  nameOf: (userId: string) => string,
): string {
  const changeSet = review.changeSet;
  const lines: string[] = [`# ${readableChangeSetTitle(changeSet.title)}`, ""];
  lines.push(
    `- State: ${changeSet.state}`,
    `- Head: ${review.head}`,
    `- Proposed by ${nameOf(changeSet.openedBy)} at ${changeSet.openedAt}`,
  );
  for (const entry of changeSet.originThreadEntries) {
    lines.push(`- Saved from Thread entry ${entry}`);
  }
  const reasons = changeSet.history.filter((entry) => entry.reason.trim() !== "");
  if (reasons.length > 0) {
    lines.push("", "## Explanation and history", "");
    for (const entry of reasons) {
      lines.push(`- ${entry.at} · ${entry.event} · ${nameOf(entry.actor)}: ${entry.reason}`);
    }
  }
  lines.push("", "## Changes", "");
  for (const item of review.items) {
    lines.push(`- ${item.kind} “${item.name}”: ${item.change}`);
  }
  // Each changed term, then what a module changes about no term (a widened domain, its header).
  const statementUnits = units.filter(
    (entry) => entry.kind === "term" || (entry.kind === "item" && entry.addedCount + entry.removedCount > 0),
  );
  for (const unit of statementUnits) {
    const name = unit.term ?? review.items.find((item) => `item:${item.itemId}` === unit.key)?.name ?? unit.key;
    lines.push("", `### ${name} (${unit.change ?? "changed"})`, "");
    if (unit.removedTriples.length + unit.addedTriples.length > 0) {
      lines.push("```turtle", ...unit.removedTriples.map((line) => `# removed: ${line}`), ...unit.addedTriples, "```");
    }
  }
  const proposals = candidates?.candidates ?? [];
  if (proposals.length > 0) {
    lines.push("", "## Possible duplicates", "");
    for (const view of proposals) {
      const candidate = view.candidate;
      const resolution =
        candidate.resolution === null
          ? ""
          : `, ${candidate.resolution.kind}${candidate.resolution.reason !== "" ? `: ${candidate.resolution.reason}` : ""}`;
      lines.push(
        `- ${candidate.term} may duplicate ${candidate.target} (${Math.round(candidate.scores.total * 100)}%): ${candidate.state}${resolution}`,
      );
    }
  }
  if (review.decisions.length > 0) {
    lines.push("", "## Decisions", "");
    for (const decision of review.decisions) {
      lines.push(
        `- ${decision.at} · ${decision.kind} · ${nameOf(decision.reviewer)}${decision.comment !== "" ? `: ${decision.comment}` : ""}`,
      );
    }
  }
  return `${lines.join("\n")}\n`;
}

/** A file name from the change set's title. */
export function proposalFileName(title: string, extension: string): string {
  return textFileName(readableChangeSetTitle(title), "change-set", extension);
}
