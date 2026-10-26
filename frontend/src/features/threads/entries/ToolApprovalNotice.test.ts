import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { toolApprovalOf, type ToolApproval } from "./toolApproval";
import ToolApprovalNotice from "./ToolApprovalNotice";

vi.mock("./useApprovalPage", () => ({ useApprovalPage: () => "http://127.0.0.1:52817/" }));

const TOOL = { reference: "01a15806-d722-75c5-a78e-28c1322e487b@7099b7a0df9a8e294f77fe395cda63ef20cc8585", name: "expand_abbreviations" };

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

describe("the tool approval notice's Approve on this PC (connector.md TA-4)", () => {
  it("tells the connector's page which web app the link comes from, and nothing more", () => {
    const approval = toolApprovalOf("tool_consent_required", TOOL, "http://127.0.0.1:5173") as ToolApproval;
    const markup = renderToStaticMarkup(createElement(ToolApprovalNotice, { approval, onRetry: null, hostConnectorId: "host-pc" }));
    const link = /<a [^>]*href="http:\/\/127\.0\.0\.1:52817\/"[^>]*>/.exec(markup)?.[0] ?? "";
    // The page opens only for a navigation whose Referer is the paired web app; `noreferrer` would drop it.
    expect(link).toMatch(/referrerpolicy="origin"/i);
    expect(link).toContain('rel="noopener"');
    expect(link).not.toContain("noreferrer");
  });
});
