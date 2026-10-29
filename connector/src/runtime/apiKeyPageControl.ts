import type { ApiKeyControl, ApiKeyPageEntry, ApiKeySaving } from "../approvalPage/apiKeyControl.js";
import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import { createConnectorGta } from "../gta/connectorGta.js";
import type { GtaInstaller } from "../gta/gtaInstallation.js";
import { routeHost } from "../gta/gtaRoutes.js";
import type { Logger } from "../logging/logger.js";
import { checkApiKey } from "../capabilities/apiKeyCheck.js";
import type { ApiKeyResolver } from "../secrets/apiKeyResolver.js";
import type { SecretStore } from "../secrets/secretStore.js";
import type { UvProgram } from "../tools/python/uvProgram.js";

interface ApiKeyPageControlDependencies {
  readonly configuration: ConnectorConfiguration;
  readonly dataDirectory: string;
  /** Where the PC's keys are kept: the OS keychain. */
  readonly store: SecretStore;
  /** Whether a key is there, wherever the connector finds it. */
  readonly keys: ApiKeyResolver;
  readonly logger: Logger;
  readonly uv: UvProgram;
  /** The connector's one GTA installer, shared with its main GTA. */
  readonly install: GtaInstaller;
  /** After a key was stored: the routes are checked and reported again. */
  readonly afterStored: () => void;
}

/**
 * The running connector's keys for its own page (DR-C-08): each key its API routes use, and
 * storing one the provider accepts, checked by the same rule as `dmw-connector keys set`.
 */
export class ApiKeyPageControl implements ApiKeyControl {
  private stored = new Map<string, boolean>();
  /** One check at a time: each starts a GTA of its own for the candidate key. */
  private saving: Promise<unknown> = Promise.resolve();

  constructor(private readonly dependencies: ApiKeyPageControlDependencies) {}

  /** Reads which keys are there; the page shows a key as missing until this ran. */
  async readPresence(): Promise<void> {
    const names = [...new Set(this.routes().map(([, route]) => route.key))];
    const present = await Promise.all(names.map(async (name) => [name, await this.dependencies.keys.isApiKeyPresent(name)] as const));
    this.stored = new Map(present);
  }

  entries(): readonly ApiKeyPageEntry[] {
    const byKey = new Map<string, { api: string; host: string }[]>();
    for (const [, route] of this.routes()) {
      byKey.set(route.key, [...(byKey.get(route.key) ?? []), { api: route.api, host: routeHost(route) }]);
    }
    return [...byKey.entries()].map(([keyName, providers]) => ({ key_name: keyName, providers, stored: this.stored.get(keyName) ?? false }));
  }

  save(keyName: string, key: string): Promise<ApiKeySaving | null> {
    const next = this.saving.catch(() => undefined).then(() => this.saveNow(keyName, key));
    this.saving = next;
    return next;
  }

  private async saveNow(keyName: string, key: string): Promise<ApiKeySaving | null> {
    const { configuration, dataDirectory, logger, uv, install } = this.dependencies;
    if (!this.routes().some(([, route]) => route.key === keyName)) return null;
    const check = await checkApiKey(configuration, keyName, key, async (routes, use) => {
      const gta = createConnectorGta(routes.configuration, dataDirectory, routes.apiKeys, logger, uv, install);
      try {
        return await use(gta);
      } finally {
        await gta.stop();
      }
    });
    if (!check.accepted) {
      const refused = check.routes.find((route) => !route.accepted);
      logger.log("info", "api_key_refused", { key_name: keyName });
      return { outcome: "refused", detail: refused?.problem?.detail ?? "The provider did not accept the key." };
    }
    this.dependencies.store.write(keyName, key);
    this.stored.set(keyName, true);
    logger.log("info", "api_key_stored", { key_name: keyName });
    this.dependencies.afterStored();
    return { outcome: "stored" };
  }

  private routes() {
    return Object.entries(this.dependencies.configuration.api_routes).flatMap(([routeId, route]) => (route === undefined ? [] : [[routeId, route] as const]));
  }
}
