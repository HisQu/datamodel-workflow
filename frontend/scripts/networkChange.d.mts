// Types of the plain-JavaScript network-change test, for the walk driver (sandbox/drive.ts).
import type { Request } from "playwright-core";

export declare const NETWORK_CHANGED: string;
export declare function abortedByNetworkChange(request: Request): boolean;
