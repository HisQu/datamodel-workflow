/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Base URL of the DMW server's HTTP API, without a trailing slash. Default: `/api`. */
  readonly VITE_DMW_API_BASE_URL?: string;
  /** This build's id (vite.config.ts); empty in development. */
  readonly VITE_DMW_BUILD: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
