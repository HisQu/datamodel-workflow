/** Imported review evidence retains source attribution and grants no local approval. */
import { readArray, readObject, readOneOf, readString } from "../http/jsonDecoding";

export interface HistoricalActor {
  readonly displayName: string;
  readonly email: string;
  readonly mapping: "matched" | "invited" | "unmatched";
}
export interface HistoricalReview {
  readonly author: HistoricalActor;
  readonly decisions: readonly {
    readonly decisionId: string;
    readonly kind: "approve" | "request_changes" | "scrap" | "merge";
    readonly reviewer: HistoricalActor;
    readonly reviewedHead: string;
    readonly comment: string;
    readonly at: string;
  }[];
}

function actor(value: unknown): HistoricalActor {
  const body = readObject(value, "historical actor");
  return { displayName: readString(body, "display_name"), email: readString(body, "email"),
    mapping: readOneOf(body, "mapping", ["matched", "invited", "unmatched"]) };
}
export function readHistoricalReview(value: unknown): HistoricalReview | null {
  if (value == null) return null;
  const body = readObject(value, "historical review");
  return { author: actor(body["author"]), decisions: readArray(body["decisions"], "historical decisions", (value) => {
    const decision = readObject(value, "historical decision");
    return { decisionId: readString(decision, "decision_id"),
      kind: readOneOf(decision, "kind", ["approve", "request_changes", "scrap", "merge"]),
      reviewer: actor(decision["reviewer"]), reviewedHead: readString(decision, "reviewed_head"),
      comment: readString(decision, "comment"), at: readString(decision, "at") };
  }) };
}
