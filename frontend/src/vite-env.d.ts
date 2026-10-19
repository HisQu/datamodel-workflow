/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Base URL of the DMW server's HTTP API, without a trailing slash. Default: `/api`. */
  readonly VITE_DMW_API_BASE_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
