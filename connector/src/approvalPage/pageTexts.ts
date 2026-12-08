import type { ConnectorLanguage } from "../locales/language.js";
import page from "../locales/page.json" with { type: "json" };
export { connectorLanguageOf as pageLanguageOf } from "../locales/language.js";

/**
 * The words of the PC's own page, in English and German (DMW is bilingual), from the connector's catalogue
 * `locales/page.json`. The page picks German when the browser prefers it, else English (`pageLanguageOf`).
 * DMW's copy check (frontend/scripts/check-screen-wording.mjs) keeps both languages' keys and `{placeholders}` in
 * step. Text from the connector or the server, such as a tool's name, is filled in as text, never as HTML.
 * `lockLead` is true with Automatic as the default (REV-01; Johannes, 10 Nov: "Yes automatic is default thats fine").
 */
/** The connector's locale owner chooses the page's language from Accept-Language. */
export type PageLanguage = ConnectorLanguage;

type PageTexts = { readonly [key in keyof typeof page.en]: string };

export const pageTexts: Readonly<Record<PageLanguage, PageTexts>> = page;
