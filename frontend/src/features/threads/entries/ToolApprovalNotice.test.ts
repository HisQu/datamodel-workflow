import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import type { PendingToolApproval } from "../../../api/threads/liveMessages";
import { toolApprovalOf, type ToolApproval } from "./toolApproval";
import ToolApprovalNotice from "./ToolApprovalNotice";

const target = vi.hoisted(() => ({ value: { connectorId: "host-pc", pc: "Desk PC", pageServed: true, elsewhere: false } }));
vi.mock("./useApprovalPage", () => ({ useApprovalTarget: () => target.value }));
vi.mock("../page/threadPageContext", () => ({ useThreadContext: () => ({ stepName: () => "Expand abbreviations" }) }));

const TOOL = { reference: "01a15806-d722-75c5-a78e-28c1322e487b@7099b7a0df9a8e294f77fe395cda63ef20cc8585", name: "expand_abbreviations" };

beforeEach(async () => {
  await i18n.changeLanguage("en");
  target.value = { connectorId: "host-pc", pc: "Desk PC", pageServed: true, elsewhere: false };
});

function pending(webAppAnswers: "accepted" | "off"): PendingToolApproval {
  return {
    request_id: "0192f0d0-6666-7000-8000-000000000060",
    input_digest: `sha256-jcs:${"64".repeat(32)}`,
    expires_at: "2026-10-29T14:12:00.000Z",
    web_app_answers: webAppAnswers,
    tool: {
      tool_ref: TOOL.reference,
      tool_name: TOOL.name,
      description: "Expands the abbreviations of a fictional entry.",
      runtime: "node",
      requires_python: null,
      dependencies: [],
      author: "Fictional author",
      reviewers: ["Fictional curator"],
      provenance_known: true,
      model_use: "none",
      model: null,
      limits: null,
      input_kinds: ["text_units"],
      workspace_files: [],
      reads_sources: false,
    },
  };
}

function waitingOn(webAppAnswers: "accepted" | "off"): ToolApproval {
  const approval = toolApprovalOf("tool_consent_required", TOOL, "http://127.0.0.1:5173", "prepare") as ToolApproval;
  return { ...approval, answerable: { threadId: "thread", turnId: "turn", pending: pending(webAppAnswers) } };
}

describe("the tool approval notice's approvals on the host's PC (connector.md TA-4, F85)", () => {
  it("offers to open the approvals on the PC it names, with no app link", () => {
    const approval = toolApprovalOf("tool_consent_required", TOOL, "http://127.0.0.1:5173", "prepare") as ToolApproval;
    const markup = renderToStaticMarkup(createElement(ToolApprovalNotice, { approval, waiting: false, hostConnectorId: "host-pc" }));
    expect(markup).toContain("Open the approvals on Desk PC");
    expect(markup).not.toContain("dmw-connector://");
  });

  it("keeps the terminal the folded backup: one command, after the approvals button (F47, DR-C-01)", () => {
    const approval = toolApprovalOf("tool_consent_required", TOOL, "http://127.0.0.1:5173", "prepare") as ToolApproval;
    const markup = renderToStaticMarkup(createElement(ToolApprovalNotice, { approval, waiting: false, hostConnectorId: "host-pc" }));
    const fold = markup.indexOf("<details");
    expect(fold).toBeGreaterThan(markup.indexOf("Open the approvals on Desk PC"));
    expect(markup.indexOf("dmw-connector tools approve")).toBeGreaterThan(fold);
    expect(markup).not.toContain("just connector-approve-tool");
    expect(markup).not.toContain("--config");
  });

  it("says a waiting step runs by itself once approved, and offers no retry (TR-B1-01)", () => {
    const approval = toolApprovalOf("tool_consent_required", TOOL, "http://127.0.0.1:5173", "prepare") as ToolApproval;
    const markup = renderToStaticMarkup(createElement(ToolApprovalNotice, { approval, waiting: true, hostConnectorId: "host-pc" }));
    expect(markup).toContain("Waiting for approval on Desk PC");
    expect(markup).not.toContain("failed step");
  });
});

describe("answering a waiting tool version where the host is signed in (connector.md TA-6)", () => {
  it("asks right here, naming the PC it runs on, with the page's Approve and Decline; the PC's page stays second", () => {
    const markup = renderToStaticMarkup(createElement(ToolApprovalNotice, { approval: waitingOn("accepted"), waiting: true, hostConnectorId: "host-pc" }));
    expect(markup).toContain("Expand abbreviations wants to run on Desk PC");
    expect(markup).toContain("By Fictional author, reviewed by Fictional curator.");
    expect(markup.indexOf(">Approve<")).toBeGreaterThan(-1);
    expect(markup.indexOf(">Decline<")).toBeGreaterThan(markup.indexOf(">Approve<"));
    expect(markup.indexOf("Open the approvals on Desk PC")).toBeGreaterThan(markup.indexOf(">Decline<"));
    expect(markup).not.toContain("Only the owner of the PC");
  });

  it("says plainly when it runs on another PC than this one", () => {
    target.value = { ...target.value, elsewhere: true };
    const markup = renderToStaticMarkup(createElement(ToolApprovalNotice, { approval: waitingOn("accepted"), waiting: true, hostConnectorId: "host-pc" }));
    expect(markup).toContain("Runs on Desk PC, not on this PC.");
  });

  it("names in its details the tool helpers the request also asks about, and none once the PC approved them (connector consent, T-1 (a))", () => {
    const approval = waitingOn("accepted");
    const answerable = approval.answerable;
    if (answerable == null) throw new Error("The notice waits on no request.");
    const sdk = { version: "dmw-tool-sdk/2", digest: `sha256-jcs:${"5d".repeat(32)}`, files: ["dmw-tool-sdk.mjs"] };
    const asking = { ...approval, answerable: { ...answerable, pending: { ...answerable.pending, tool: { ...answerable.pending.tool, sdk } } } };
    const markup = renderToStaticMarkup(createElement(ToolApprovalNotice, { approval: asking, waiting: true, hostConnectorId: "host-pc" }));
    expect(markup).toContain("Tool helpers");
    expect(markup).toContain("dmw-tool-sdk/2 from the DMW server, new on this PC");
    const approved = renderToStaticMarkup(createElement(ToolApprovalNotice, { approval, waiting: true, hostConnectorId: "host-pc" }));
    expect(approved).not.toContain("Tool helpers");
  });

  it("leaves the answer to the PC's own page where its owner turned web app answers off, or the connector reports no request", () => {
    const off = renderToStaticMarkup(createElement(ToolApprovalNotice, { approval: waitingOn("off"), waiting: true, hostConnectorId: "host-pc" }));
    expect(off).toContain("Desk PC takes answers only on its own page.");
    expect(off).not.toContain(">Approve<");
    const older = renderToStaticMarkup(createElement(ToolApprovalNotice, { approval: { ...waitingOn("accepted"), answerable: null }, waiting: true, hostConnectorId: "host-pc" }));
    expect(older).toContain("Open the approvals on Desk PC");
    expect(older).not.toContain(">Approve<");
  });
});
