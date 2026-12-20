import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { ToolCallPayload } from "../../../api/threads/liveMessages";
import "../../../i18n";
import { ToolCallBody } from "./TurnEntries";

const call: ToolCallPayload = {
  kind: "tool_call",
  turn_id: "fictional-turn",
  tool: "propose_change_set",
  arguments: {},
  outcome: "rdf_syntax_invalid",
  result_summary: {},
  references_read: [],
  started_at: "2026-10-21T12:00:00Z",
  duration_milliseconds: 1,
};

describe("ToolCallBody", () => {
  it("shows the recorded parser diagnostic with the failed call", () => {
    const detail = "Parser error at line 2 column 8: . is not a valid RDF object";
    const shown = renderToStaticMarkup(
      createElement(ToolCallBody, {
        payload: { ...call, result_summary: { problem: { code: call.outcome, detail } } },
      }),
    );
    expect(shown).toContain("rdf_syntax_invalid");
    expect(shown).toContain('role="alert"');
    expect(shown).toContain(detail);
    // renders older calls without a diagnostic.
    expect(renderToStaticMarkup(createElement(ToolCallBody, { payload: call }))).not.toContain('role="alert"');
  });
});
