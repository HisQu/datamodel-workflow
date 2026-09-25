"use strict";

// CRA 5 derives an undefined allowedHost for an explicit loopback HOST. Keep its
// existing dev server and proxy implementation, supplying the local instance's
// host and API before CRA constructs those objects. No node_modules edits.
const { createRequire } = require("node:module");
const path = require("node:path");
const frontendRequire = createRequire(path.join(__dirname, "../frontend/package.json"));

function configureLocalFrontend() {
  const api = new URL(process.env.REACT_APP_API_BASE);
  if (api.protocol !== "http:" || api.hostname !== "127.0.0.1" || !api.port ||
      api.username || api.password || api.pathname !== "/" || api.search || api.hash) {
    throw new Error("The WP2 frontend requires an explicit HTTP API on 127.0.0.1.");
  }
  process.env.NODE_ENV = "development";
  process.env.BABEL_ENV = "development";
  process.env.HOST = "127.0.0.1";

  const utils = frontendRequire("react-dev-utils/WebpackDevServerUtils");
  const prepareProxy = utils.prepareProxy;
  utils.prepareProxy = (_target, ...arguments_) => prepareProxy(api.origin, ...arguments_).map((entry) => ({
    ...entry,
    // API upgrades have no Accept header; they must not reach the SPA/HMR fallback.
    context: (pathname, request) => pathname.startsWith("/api/") || entry.context(pathname, request),
  }));

  const configPath = frontendRequire.resolve("react-scripts/config/webpackDevServer.config");
  const makeConfig = frontendRequire(configPath);
  require.cache[configPath].exports = (proxy) => ({
    ...makeConfig(proxy, "127.0.0.1"),
    allowedHosts: ["127.0.0.1"],
  });
}

module.exports = { configureLocalFrontend };

if (require.main === module) {
  configureLocalFrontend();
  frontendRequire("react-scripts/scripts/start");
}
