"use strict";

const assert = require("node:assert/strict");
const { createRequire } = require("node:module");
const path = require("node:path");
const test = require("node:test");
const { configureLocalFrontend } = require("./local_wp2_frontend.cjs");

const frontend = path.join(__dirname, "../frontend");
const frontendRequire = createRequire(path.join(frontend, "package.json"));
const api = "http://127.0.0.1:8012";

test("real CRA config keeps host checks and directs proxy requests to this instance", () => {
  const originalDirectory = process.cwd();
  const originalEnvironment = { ...process.env };
  try {
    process.chdir(frontend);
    process.env.REACT_APP_API_BASE = api;
    // The adapter must retain its strict host list even if the ordinary CRA
    // escape hatch was accidentally present in the calling environment.
    process.env.DANGEROUSLY_DISABLE_HOST_CHECK = "true";
    configureLocalFrontend();

    const { prepareProxy } = frontendRequire("react-dev-utils/WebpackDevServerUtils");
    const proxy = prepareProxy("http://localhost:8000", path.join(frontend, "public"), "/");
    const makeConfig = frontendRequire("react-scripts/config/webpackDevServer.config");
    // Explicit HOST makes CRA supply undefined here: the original startup bug.
    const config = makeConfig(proxy, undefined);

    assert.equal(config.host, "127.0.0.1");
    assert.deepEqual(config.allowedHosts, ["127.0.0.1"]);
    assert.equal(proxy.length, 1);
    assert.equal(proxy[0].target, api);
    assert.equal(config.proxy, proxy);
    const upgrade = { method: "GET", headers: { upgrade: "websocket" } };
    assert.equal(proxy[0].ws, true);
    assert.equal(proxy[0].context("/api/runners/connect", upgrade), true);
    assert.ok(!proxy[0].context("/app", upgrade));
    assert.ok(!proxy[0].context("/ws", upgrade));

    const headers = new Map([["origin", "http://127.0.0.1:3012"]]);
    proxy[0].onProxyReq({
      getHeader: (name) => headers.get(name),
      setHeader: (name, value) => headers.set(name, value),
    });
    assert.equal(headers.get("origin"), api);
  } finally {
    process.chdir(originalDirectory);
    for (const key of Object.keys(process.env)) {
      if (!(key in originalEnvironment)) delete process.env[key];
    }
    Object.assign(process.env, originalEnvironment);
  }
});

test("local frontend rejects APIs outside the explicit loopback boundary", () => {
  const previous = process.env.REACT_APP_API_BASE;
  try {
    for (const target of [
      "http://example.com:8012",
      "http://0.0.0.0:8012",
      "http://localhost:8012",
      "https://127.0.0.1:8012",
      "http://127.0.0.1",
      "http://user:secret@127.0.0.1:8012",
      "http://127.0.0.1:8012/api",
    ]) {
      process.env.REACT_APP_API_BASE = target;
      assert.throws(() => configureLocalFrontend(), /explicit HTTP API on 127\.0\.0\.1/);
    }
  } finally {
    if (previous === undefined) delete process.env.REACT_APP_API_BASE;
    else process.env.REACT_APP_API_BASE = previous;
  }
});
