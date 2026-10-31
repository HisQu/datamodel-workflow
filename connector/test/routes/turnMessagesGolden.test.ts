/**
 * Spec: an API route makes the run's agent instructions the system message of a new session and
 * every other block, a step's own agent instructions included, one user message (connector.md
 * CN-6; WD-1+3 D-2: never a system message). schema/turn-messages/golden.json holds module C's
 * cases; the server's adapter (server/tests/threads/server_keys/test_turn_messages_golden.py) and
 * this connector both reproduce them, so neither side can change the rule alone.
 */
import fs from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import type { InputBlock, TurnStart } from "../../src/protocol/messages.js";
import { turnMessages } from "../../src/routes/apiKey/apiTurnRoute.js";
import { turnStartMessage } from "../support/fixtures.js";

interface Golden {
  readonly cases: readonly {
    readonly name: string;
    readonly mode: TurnStart["agent_session"]["mode"];
    readonly input: InputBlock[];
    readonly messages: readonly { readonly role: string; readonly content: string }[];
  }[];
}

const golden = JSON.parse(fs.readFileSync(fileURLToPath(new URL("../../../schema/turn-messages/golden.json", import.meta.url)), "utf8")) as Golden;

describe("the API route's messages of module C's golden cases (schema/turn-messages/golden.json)", () => {
  for (const goldenCase of golden.cases) {
    it(goldenCase.name, () => {
      const turn = turnStartMessage({ input: goldenCase.input }).payload;
      expect(turnMessages({ ...turn, agent_session: { ...turn.agent_session, mode: goldenCase.mode } })).toEqual(goldenCase.messages);
    });
  }
});
