import { describe, expect, it } from "vitest";
import type { TFunction } from "i18next";

import {
  programNote,
  testedVersionOffered,
  catalogueNote,
  joinedNotes,
  omittedNote,
} from "../features/connectors/management/catalogueNote";
import { decodeConnectorStatus, routeKey } from "./connectorStatus";

const subject = (routeKind: string, routeId: string) => ({ route_kind: routeKind, route_id: routeId, model_id: null });

describe("a connector's reported routes (Q-93)", () => {
  it("carry GTA's route status, the provider and how many facts came from each source", () => {
    const status = decodeConnectorStatus({
      online: true,
      last_seen_at: null,
      report_received_at: "2026-10-20T09:00:00.000Z",
      route_availability: [
        { route_kind: "api_key", route_id: "openai", unavailable_because: "blocked" },
        { route_kind: "api_key", route_id: "old", unavailable_because: "no_key" },
      ],
      report: {
        connector_version: "0.1.6",
        platform: { os: "linux", arch: "x64" },
        maximum_concurrent_turns: 5,
        agents: [],
        permission_profiles: [],
        api_routes: [
          {
            route_id: "openai",
            status: "ready",
            problem: null,
            base_url_host: "api.openai.com",
            key_present: true,
            models: [{ model_id: "fictional-chat-a", display_name: "Fictional chat A" }],
            api: "openai",
            provider_status: {
              state: "insufficient_credits",
              observed_at: "2026-10-20T09:00:00.000Z",
              retry_after_seconds: null,
            },
          },
          {
            route_id: "old",
            status: "ready",
            problem: null,
            base_url_host: "chat.example.invalid",
            key_present: false,
            models: [],
          },
        ],
        facts: [
          { subject: subject("api_key", "openai"), key: "tools", value: true, source: "reported" },
          { subject: subject("api_key", "openai"), key: "native_tool_calls", value: true, source: "probed" },
          { subject: subject("api_key", "openai"), key: "context_tokens", value: 1000, source: "reported" },
        ],
        gta: { version: "0.4.0a1", revision: "f3c5aa3793fafdb9ac81e58d6cf31e4125ab3957" },
      },
    });
    // Whether each runs is the server's answer, the one dispatch uses (CP-11).
    expect(status.apiRoutes[0]).toMatchObject({
      api: "openai",
      providerState: "insufficient_credits",
      problem: null,
      unavailableBecause: "blocked",
    });
    // A connector that predates GTA reports neither.
    expect(status.apiRoutes[1]).toMatchObject({ api: null, providerState: null, unavailableBecause: "no_key" });
    expect(status.factSources[routeKey("api_key", "openai")]).toEqual({ reported: 2, probed: 1 });
    expect(status.gta).toEqual({ version: "0.4.0a1", revision: "f3c5aa3793fafdb9ac81e58d6cf31e4125ab3957" });
  });
});

describe("an agent's model catalogue in the report (R2-4, R2-5)", () => {
  it("is counts only, and says what was left out", () => {
    const agent = (catalogue: unknown) => ({
      agent_id: "codex",
      status: "ready",
      agent_info: null,
      models: [],
      model_catalogue: catalogue,
    });
    const status = decodeConnectorStatus({
      online: true,
      last_seen_at: null,
      report_received_at: "2026-10-26T09:00:00.000Z",
      route_availability: [],
      report: {
        connector_version: "0.1.6",
        platform: { os: "linux", arch: "x64" },
        maximum_concurrent_turns: 5,
        agents: [
          {
            ...agent({
              state: "read",
              read_at: "2026-10-26T09:00:00.000Z",
              facts_reported: 3,
              facts_invalid: 2,
              facts_over_budget: 5,
            }),
            omitted_facts: 7,
          },
          { ...agent(undefined), agent_id: "old" },
        ],
        permission_profiles: [],
        api_routes: [],
        facts: [],
      },
    });
    expect(status.agents.map((reported) => reported.catalogue)).toEqual([
      { state: "read", reported: 3, invalid: 2, overBudget: 5, cause: null },
      null,
    ]);
    expect(status.agents.map((reported) => reported.problem)).toEqual([null, null]);
    const t = ((key: string, values?: Record<string, unknown>) =>
      `${key} ${JSON.stringify(values ?? {})}`) as unknown as TFunction;
    expect(catalogueNote(t, status.agents[0]?.catalogue ?? null)).toBe(
      'connectors.routes.catalogueLeftOut {"reported":"connectors.routes.factCount {\\"count\\":3}","invalid":2,"overBudget":5}',
    );
    expect(catalogueNote(t, { state: "read", reported: 4, invalid: 0, overBudget: 0, cause: null })).toBeNull();
    // A failed read says why where the connector names it (#203); older connectors name no cause.
    expect(catalogueNote(t, { state: "failed", reported: 0, invalid: 0, overBudget: 0, cause: null })).toBe(
      "connectors.routes.catalogueFailed {}",
    );
    expect(catalogueNote(t, { state: "failed", reported: 0, invalid: 0, overBudget: 0, cause: "timed_out" })).toBe(
      "connectors.routes.catalogueFailedBecause.timed_out {}",
    );
    // Optional facts the shared limit left out are said, never a block; older connectors report none (R4-2).
    expect(status.agents.map((reported) => reported.omittedFacts)).toEqual([7, 0]);
    expect(omittedNote(t, 7)).toBe('connectors.routes.factsOmitted {"count":7}');
    expect(joinedNotes(null, omittedNote(t, 0))).toBeNull();
  });
});

describe("a connector's permission profiles (CN-8, Q-81)", () => {
  it("say whether reviewed tools may use their workspace; older connectors do not say, which means none", () => {
    const status = decodeConnectorStatus({
      online: true,
      last_seen_at: null,
      report_received_at: null,
      route_availability: [],
      report: {
        connector_version: "0.1.6",
        platform: { os: "linux", arch: "x64" },
        maximum_concurrent_turns: 5,
        agents: [],
        api_routes: [],
        permission_profiles: [
          {
            name: "my-corpus",
            has_workspace: true,
            read: "deny",
            write: "deny",
            execute: "deny",
            fetch: "deny",
            skill_servers: [],
            item_tools_workspace: "read",
          },
          {
            name: "dmw_tools_only",
            has_workspace: false,
            read: "deny",
            write: "deny",
            execute: "deny",
            fetch: "deny",
            skill_servers: [],
          },
        ],
      },
    });
    expect(status.permissionProfiles).toEqual([
      { name: "my-corpus", hasWorkspace: true, itemToolsWorkspace: "read" },
      { name: "dmw_tools_only", hasWorkspace: false, itemToolsWorkspace: "none" },
    ]);
  });
});

describe("a connector's tool approval page (connector.md TA-4)", () => {
  const withPage = (approvalPage: unknown) =>
    decodeConnectorStatus({
      online: true,
      last_seen_at: null,
      report_received_at: null,
      route_availability: [],
      report: {
        connector_version: "0.1.6",
        platform: { os: "win32", arch: "x64" },
        maximum_concurrent_turns: 2,
        agents: [],
        api_routes: [],
        permission_profiles: [],
        approval_page: approvalPage,
      },
    }).approvalPageUrl;

  it("is a loopback address on the host's PC, and anything else is ignored", () => {
    expect(withPage({ url: "http://127.0.0.1:52817/" })).toBe("http://127.0.0.1:52817/");
    expect(withPage(null)).toBeNull();
    expect(withPage(undefined)).toBeNull();
    expect(withPage({ url: "https://attacker.example.invalid/" })).toBeNull();
    expect(withPage({ url: "http://127.0.0.1:52817/#unlock=fictional" })).toBeNull();
    expect(withPage("http://127.0.0.1:52817/")).toBeNull();
    expect(withPage({})).toBeNull();
  });
});

describe("an agent's program in the report (ADR-0046 D-5, #203)", () => {
  const withProgram = (program: unknown) =>
    decodeConnectorStatus({
      online: true,
      last_seen_at: null,
      report_received_at: "2026-11-19T15:00:00.000Z",
      route_availability: [],
      report: {
        connector_version: "0.1.12",
        platform: { os: "linux", arch: "x64" },
        maximum_concurrent_turns: 5,
        agents: [
          {
            agent_id: "claude-code",
            status: "ready",
            agent_info: null,
            models: [],
            ...(program === undefined ? {} : { program }),
          },
        ],
        api_routes: [],
        permission_profiles: [],
      },
    }).agents[0]?.program;
  const t = ((key: string, values?: Record<string, unknown>) =>
    `${key} ${JSON.stringify(values ?? {})}`) as unknown as TFunction;

  it("says which program runs, and offers the tested one where another runs or it is not on the PC yet", () => {
    const own = withProgram({ choice: "own", version: "2.1.311", tested_version: "2.1.300", tested_present: false });
    expect(own).toEqual({ choice: "own", version: "2.1.311", testedVersion: "2.1.300", testedPresent: false });
    expect(programNote(t, own ?? null)).toBe('connectors.providers.program.own {"version":"2.1.311"}');
    expect(testedVersionOffered(own ?? null)).toBe("2.1.300");

    const missing = withProgram({ choice: "bundled", version: null, tested_version: "2.1.300", tested_present: false });
    expect(programNote(t, missing ?? null)).toBe('connectors.providers.program.bundledMissing {"version":"2.1.300"}');
    expect(testedVersionOffered(missing ?? null)).toBe("2.1.300");

    const tested = withProgram({
      choice: "bundled",
      version: "2.1.300",
      tested_version: "2.1.300",
      tested_present: true,
    });
    expect(programNote(t, tested ?? null)).toBe('connectors.providers.program.bundled {"version":"2.1.300"}');
    expect(testedVersionOffered(tested ?? null)).toBeNull();
    // offers nothing where DMW bundles no program for the system, and nothing from a connector that predates it.
    {
      const ownOnly = withProgram({ choice: "own", version: "1.0.0", tested_version: null, tested_present: false });
      expect(testedVersionOffered(ownOnly ?? null)).toBeNull();
      expect(withProgram(undefined)).toBeNull();
      expect(programNote(t, null)).toBeNull();
      expect(testedVersionOffered(null)).toBeNull();
    }
  });
});

describe("a connector's agents at once (connector.md CN-14)", () => {
  const reported = (maximumConcurrentTurns: number | null) =>
    decodeConnectorStatus({
      online: false,
      last_seen_at: null,
      report_received_at: "2026-10-31T04:00:00.000Z",
      route_availability: [],
      report: {
        connector_version: "0.1.6",
        platform: { os: "linux", arch: "x64" },
        maximum_concurrent_turns: maximumConcurrentTurns,
        agents: [],
        api_routes: [],
        permission_profiles: [],
      },
    });

  it("is the setting as a number or no limit; nothing before the first report", () => {
    expect(reported(5).agentsAtOnce).toBe(5);
    expect(reported(null).agentsAtOnce).toBe("unlimited");
    const unreported = decodeConnectorStatus({
      online: false,
      last_seen_at: null,
      report_received_at: null,
      route_availability: [],
      report: null,
    });
    expect(unreported.agentsAtOnce).toBeNull();
  });
});
