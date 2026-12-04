import { describe, expect, it } from "vitest";

import { parseServerOrigin } from "../../src/config/serverOrigin.js";
import type { TurnStart } from "../../src/protocol/messages.js";
import type { SessionDirectory } from "../../src/routes/sessionDirectory.js";
import { admitTurn, type AdmissionContext } from "../../src/turns/turnAdmission.js";
import { testConfiguration, turnStartMessage } from "../support/fixtures.js";

const configuration = testConfiguration(`
[skill_servers.fictional-notes]
url = "http://127.0.0.1:9/mcp"

[permission_profiles.notes-tools]
workspace = ""
read = "deny"
write = "deny"
execute = "deny"
fetch = "deny"
skill_servers = ["fictional-notes"]
`);
const noSessions: SessionDirectory = { find: () => undefined, liveSessionKeys: () => [], close: () => Promise.resolve(false), closeAll: () => Promise.resolve() };

function admit(overrides: Partial<TurnStart>, agentIsReady: AdmissionContext["agentIsReady"] = () => true) {
  const turn = turnStartMessage({ permission_profile: "notes-tools", tools: { dmw: ["read_source_text"], skill_servers: ["fictional-notes"], agent_skills: [] }, ...overrides }).payload;
  return admitTurn(turn, { configuration, serverOrigin: parseServerOrigin("https://dmw.example.invalid"), sessions: noSessions, agentIsReady, agentSlotAvailable: true });
}

// Spec: connector.md TA-5b (M5): an agent on the person's profile has a login for each setup, and a turn is admitted by
// the login of the setup it asks for, so a signed-out own login refuses no DMW-only turn.
describe("an agent turn and the login it will use", () => {
  it("is admitted by the readiness of the setup it asks for", () => {
    const onlyDmwLoginWorks: AdmissionContext["agentIsReady"] = (_agentId, setup) => setup === "dmw_only";
    expect(admit({ agent_setup: "dmw_only" }, onlyDmwLoginWorks)).toEqual({ kind: "accept" });
    expect(admit({ agent_setup: "extend" }, onlyDmwLoginWorks)).toMatchObject({ kind: "reject", code: "agent_unavailable" });
  });
});

// Spec: connector.md CN-5 step 1 with CN-6 (Sol audit at 18dcf7e58, item 3): a turn is accepted only for what its route can
// do. An API-key route's tool loop offers DMW's tools alone, so a skill server the profile allows is refused there before any
// provider is contacted, and an agent route takes it.
describe("a turn's skill servers and its route", () => {
  it("refuses skill servers on an API-key route and takes them on an agent route", () => {
    expect(admit({ route: { kind: "api_key", route_id: "local", model_id: "fake-model" } })).toMatchObject({ kind: "reject", code: "skill_server_unavailable", retriable: false });
    expect(admit({})).toEqual({ kind: "accept" });
  });
});
