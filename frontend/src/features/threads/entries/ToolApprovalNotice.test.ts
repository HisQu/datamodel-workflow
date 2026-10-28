import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { toolApprovalOf, type ToolApproval } from "./toolApproval";
import ToolApprovalNotice from "./ToolApprovalNotice";

vi.mock("./useApprovalPage", () => ({ useApprovalTarget: () => ({ pc: "Desk PC", link: "dmw-connector://approvals" }) }));

const TOOL = { reference: "01a15806-d722-75c5-a78e-28c1322e487b@7099b7a0df9a8e294f77fe395cda63ef20cc8585", name: "expand_abbreviations" };

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

describe("the tool approval notice's Approve on this PC (connector.md TA-4, plan CI-4.8)", () => {
  it("links to the DMW Connector app, which opens the PC's own page signed in, in this browser", () => {
    const approval = toolApprovalOf("tool_consent_required", TOOL, "http://127.0.0.1:5173") as ToolApproval;
    const markup = renderToStaticMarkup(createElement(ToolApprovalNotice, { approval, onReturnToStep: null, hostConnectorId: "host-pc" }));
    expect(markup).toContain('href="dmw-connector://approvals"');
    expect(markup).toContain("Desk PC");
    // An app link opens no empty tab.
    expect(markup).not.toContain('target="_blank"');
  });
});
