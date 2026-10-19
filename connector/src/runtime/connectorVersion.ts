import { createRequire } from "node:module";

/** The connector's own version, from its package manifest (src/ and dist/ sit at the same depth). */
export const connectorVersion: string = (createRequire(import.meta.url)("../../package.json") as { version: string }).version;
