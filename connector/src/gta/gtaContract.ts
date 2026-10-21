/**
 * The parts of GTA's stdio contract the connector uses (ADR-0020), named once. The types
 * are generated from the schemas the pinned GTA exports (`schema/gta/`); a contract test
 * fails when the pinned GTA's export differs from them.
 */
import type { CompletionEventParamsResult } from "./generated/completionEventParams.js";
import type {
  CompletionRequest,
  Message,
  ToolDefinition,
} from "./generated/completionStreamParams.js";
import type { CompletionResponse, Usage } from "./generated/completionStreamResult.js";
import type { ErrorData } from "./generated/errorData.js";
import type { RouteConfig } from "./generated/initializeParams.js";
import type { InitializeResultResult } from "./generated/initializeResult.js";
import type { ModelFacts, RouteCapabilitiesResult } from "./generated/routeCapabilities.js";
import type { RouteStatus } from "./generated/routesStatusResult.js";

/** The contract this connector speaks; `initialize` rejects another major version. */
export const gtaContractVersion = "1.2.0";

export type GtaRouteConfig = RouteConfig;
export type GtaInitializeResult = InitializeResultResult;
export type GtaMessage = Message;
export type GtaToolMode = NonNullable<CompletionRequest["tool_mode"]>;
export type GtaToolDefinition = ToolDefinition;
export type GtaCompletionRequest = CompletionRequest;
export type GtaCompletionResponse = CompletionResponse;
export type GtaUsage = Usage;
export type GtaCompletionEvent = CompletionEventParamsResult["event"];
export type GtaRouteCapabilities = RouteCapabilitiesResult;
export type GtaModelFacts = ModelFacts;
export type GtaRouteStatus = RouteStatus;
export type GtaErrorData = ErrorData;
