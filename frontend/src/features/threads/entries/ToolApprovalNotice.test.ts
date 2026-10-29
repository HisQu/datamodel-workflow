import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { toolApprovalOf, type ToolApproval } from "./toolApproval";
import ToolApprovalNotice from "./ToolApprovalNotice";

vi.mock("./useApprovalPage", () => ({ useApprovalTarget: () => ({ connectorId: "host-pc", pc: "Desk PC" }) }));

const TOOL = { reference: "01a15806-d722-75c5-a78e-28c1322e487b@7099b7a0df9a8e294f77fe395cda63ef20cc8585", name: "expand_abbreviations" };

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

describe("the tool approval notice's approvals on the host's PC (connector.md TA-4, F85)", () => {
  it("offers to open the approvals on the PC it names, with no app link", () => {
    const approval = toolApprovalOf("tool_consent_required", TOOL, "http://127.0.0.1:5173") as ToolApproval;
    const markup = renderToStaticMarkup(createElement(ToolApprovalNotice, { approval, waiting: false, hostConnectorId: "host-pc" }));
    expect(markup).toContain("Open the approvals on Desk PC");
    expect(markup).not.toContain("dmw-connector://");
  });

  it("keeps the terminal the folded backup: one command, after the approvals button (F47, DR-C-01)", () => {
    const approval = toolApprovalOf("tool_consent_required", TOOL, "http://127.0.0.1:5173") as ToolApproval;
    const markup = renderToStaticMarkup(createElement(ToolApprovalNotice, { approval, waiting: false, hostConnectorId: "host-pc" }));
    const fold = markup.indexOf("<details");
    expect(fold).toBeGreaterThan(markup.indexOf("Open the approvals on Desk PC"));
    expect(markup.indexOf("dmw-connector tools approve")).toBeGreaterThan(fold);
    expect(markup).not.toContain("just connector-approve-tool");
    expect(markup).not.toContain("--config");
  });

  it("says a waiting step runs by itself once approved, and offers no retry (TR-B1-01)", () => {
    const approval = toolApprovalOf("tool_consent_required", TOOL, "http://127.0.0.1:5173") as ToolApproval;
    const markup = renderToStaticMarkup(createElement(ToolApprovalNotice, { approval, waiting: true, hostConnectorId: "host-pc" }));
    expect(markup).toContain("Waiting for approval on Desk PC");
    expect(markup).not.toContain("failed step");
  });
});
