/** Connector surfaces use German when it is the first language, otherwise English. */
export type ConnectorLanguage = "en" | "de";

export function connectorLanguageOf(locale: string | undefined): ConnectorLanguage {
  return locale !== undefined && /^\s*de\b/i.test(locale) ? "de" : "en";
}
