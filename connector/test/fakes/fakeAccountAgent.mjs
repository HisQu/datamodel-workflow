#!/usr/bin/env node
// A scripted ACP agent with an account of its own, for the account operation tests. It never
// contacts a provider. Its login is `login.json` in the folder its profile variable names
// (FAKE_AGENT_HOME), so two setups are two logins; it reports that login as the carried adapters do
// (`_auth/status_update`), signs out on ACP `logout`, and signs in three ways: its own login
// program, which prints an address and reads a pasted code (`--login-program`); a device code
// shown through URL elicitation (`device`), and a login it completes itself once the person
// approved (`browser`). The person's approval at the provider is the file `approved` in that folder.
// The JSON file named by its first argument picks `scenario`, `email` and `recordFile`; the record
// gets the adapter's own process ID (`agentPid`).
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { Readable, Writable } from "node:stream";
import readline from "node:readline";

import { agent, methods, ndJsonStream, PROTOCOL_VERSION, RequestError } from "@agentclientprotocol/sdk";

const settingsFile = process.argv[2];
const settings = settingsFile && fs.existsSync(settingsFile) ? JSON.parse(fs.readFileSync(settingsFile, "utf8")) : {};
const scenario = settings.scenario ?? "program";
const home = process.env.FAKE_AGENT_HOME ?? settings.defaultHome;
const loginFile = path.join(home, "login.json");
const approvedFile = path.join(home, "approved");
const fictionalCode = "FAKE-CODE-42";

function remember(key, value) {
  if (!settings.recordFile) return;
  const record = fs.existsSync(settings.recordFile) ? JSON.parse(fs.readFileSync(settings.recordFile, "utf8")) : {};
  record[key] = value;
  const temporary = `${settings.recordFile}.${String(process.pid)}.tmp`;
  fs.writeFileSync(temporary, JSON.stringify(record));
  for (let attempt = 1; ; attempt += 1) {
    try {
      fs.renameSync(temporary, settings.recordFile);
      return;
    } catch (error) {
      if (attempt >= 20 || !["EPERM", "EBUSY", "EACCES"].includes(error.code)) throw error;
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 5);
    }
  }
}

function signIn() {
  fs.mkdirSync(home, { recursive: true });
  fs.writeFileSync(loginFile, JSON.stringify({ email: settings.email ?? "person@example.invalid" }));
}

function statusNow() {
  if (!fs.existsSync(loginFile)) return { kind: "none", label: "Not logged in" };
  const { email } = JSON.parse(fs.readFileSync(loginFile, "utf8"));
  return { kind: "account", label: "Fake Plan", account: { email } };
}

/** Resolves once the person approved at the fictional provider, polling its file. */
function approval() {
  return new Promise((resolve) => {
    const timer = setInterval(() => {
      if (!fs.existsSync(approvedFile)) return;
      clearInterval(timer);
      resolve();
    }, 50);
  });
}

// Its own login program: an address, a grandchild (a browser launcher, say), a pasted code.
if (process.argv.includes("--login-program")) {
  const grandchild = spawn(process.execPath, ["-e", "setInterval(() => {}, 1000)"], { stdio: "ignore" });
  remember("loginGrandchildPid", grandchild.pid);
  process.stdout.write("Opening your browser to sign in...\n");
  process.stdout.write("If it did not open, visit: https://login.fake.example/authorize?state=fictional\n");
  process.stdout.write("Paste code here if prompted > ");
  const lines = readline.createInterface({ input: process.stdin });
  lines.once("line", (line) => {
    if (line.trim() !== fictionalCode) process.exit(1);
    signIn();
    grandchild.kill();
    process.exit(0);
  });
  lines.once("close", () => { process.exit(1); });
} else {
  remember("agentPid", process.pid);
  agent({ name: "fake-account-agent" })
    .onRequest(methods.agent.initialize, (context) => {
      // `init_hangs`: an adapter that never finishes starting.
      if (scenario === "init_hangs") return new Promise(() => {});
      const capabilities = context.params.clientCapabilities ?? {};
      remember("initialize", context.params);
      setTimeout(() => { void context.client.notify("_auth/status_update", { authStatus: statusNow() }); }, 50);
      const authMethods = [{ id: "api-key", name: "API key", _meta: { "api-key": { provider: "fake" } } }];
      if (scenario === "program" && capabilities.auth?.terminal === true) authMethods.push({ type: "terminal", id: "program", name: "Fake login program", args: ["--login-program"] });
      if (scenario === "device" && capabilities.elicitation?.url != null) authMethods.push({ id: "device", name: "Fake device code" });
      if (scenario === "device" || scenario === "browser") authMethods.push({ id: "browser", name: "Fake browser login" });
      return {
        protocolVersion: PROTOCOL_VERSION,
        agentInfo: { name: "fake-account-agent", title: "Fake account agent", version: "0.0.1" },
        agentCapabilities: {
          promptCapabilities: { image: false, audio: false, embeddedContext: true },
          mcpCapabilities: { http: true, sse: false },
          ...(scenario === "no_logout" ? {} : { auth: { logout: {} } }),
          _meta: { authStatus: {} },
        },
        authMethods,
      };
    })
    .onRequest(methods.agent.authenticate, async (context) => {
      remember("authenticate", context.params.methodId);
      if (context.params.methodId === "device") {
        const answer = context.client.request(methods.client.elicitation.create, {
          mode: "url",
          requestId: "fake-request",
          elicitationId: "fake-login-1",
          url: "https://login.fake.example/device",
          message: `Sign in to Fake and enter this code: ${fictionalCode}`,
        });
        const first = await Promise.race([answer.then((response) => ({ response })), approval().then(() => ({ approved: true }))]);
        if (first.response !== undefined && first.response.action !== "accept") throw RequestError.requestCancelled({ methodId: "device" }, "The fictional sign-in was cancelled.");
        if (first.approved !== true) await approval();
        signIn();
        await context.client.notify(methods.client.elicitation.complete, { elicitationId: "fake-login-1" });
      } else {
        await approval();
        signIn();
      }
      void context.client.notify("_auth/status_update", { authStatus: statusNow() });
      return {};
    })
    .onRequest(methods.agent.logout, (context) => {
      remember("logout", true);
      fs.rmSync(loginFile, { force: true });
      void context.client.notify("_auth/status_update", { authStatus: statusNow() });
      return {};
    })
    .onRequest(methods.agent.session.new, (context) => {
      remember("newSession", { cwd: context.params.cwd, home });
      return { sessionId: `fake-account-session-${String(process.pid)}`, configOptions: [] };
    })
    .onRequest(methods.agent.session.prompt, () => {
      if (!fs.existsSync(loginFile)) throw RequestError.authRequired();
      return { stopReason: "end_turn" };
    })
    .connect(ndJsonStream(Writable.toWeb(process.stdout), Readable.toWeb(process.stdin)));
  process.stdin.on("end", () => process.exit(0));
}
