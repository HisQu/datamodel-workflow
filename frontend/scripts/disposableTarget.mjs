// F144 (Johannes, 2 Nov 2026): "the autoamted sandbox tests need to make sure they don't actuallyconnect to the
// productio ndatabase or clutter anything. i would like that neforced please". Walks and browser checks run against a
// DMW on this PC: a sandbox's, the dev server, Docker's, or a deploy rehearsal reached through `fleet forward`. Never
// against a deployed server, production among them: its journey walk runs on the rehearsal (docs/deploy.md D-12).
// The one target rule for the sandbox's walk driver (sandbox/drive.ts) and the browser checks.

const LOOPBACK_V4 = /^127(?:\.\d{1,3}){3}$/;

function refused(given, why) {
  return new Error(
    `F144: walks and browser checks run against a DMW on this PC, never a deployed server; ${why}: ${given}`,
  );
}

function onThisPc(hostname) {
  return hostname === "localhost" || hostname === "[::1]" || LOOPBACK_V4.test(hostname);
}

/** The origin of a DMW on this PC, from `given`; throws for anything else. */
export function disposableOrigin(given) {
  let url;
  try {
    url = new URL(given);
  } catch {
    throw refused(given, "not an origin");
  }
  const plain =
    (url.protocol === "http:" || url.protocol === "https:") &&
    url.username === "" &&
    url.password === "" &&
    url.pathname === "/" &&
    url.search === "" &&
    url.hash === "";
  if (!plain) throw refused(given, "not a plain http(s) origin");
  if (!onThisPc(url.hostname)) throw refused(given, "not on this PC");
  return url.origin;
}

/** `disposableOrigin` for a command line: the refusal goes to stderr, and the process exits 2. */
export function originOrExit(given) {
  try {
    return disposableOrigin(given);
  } catch (error) {
    console.error(error.message);
    process.exit(2);
  }
}

/** The address of `path` (from `/`) on `origin`; throws if it would lead anywhere else. */
export function addressIn(origin, path) {
  if (!path.startsWith("/")) throw refused(path, "a path starts with /");
  const url = new URL(path, origin);
  if (url.origin !== origin) throw refused(path, `this path leaves ${origin}`);
  return url.href;
}
