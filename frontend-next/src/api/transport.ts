let authenticatedFetch: typeof fetch | undefined;

export const authAwareFetch: typeof fetch = (input, init) =>
  (authenticatedFetch ?? globalThis.fetch)(input, init);

export function bindAuthFetch(handler: typeof fetch): () => void {
  authenticatedFetch = handler;
  return () => {
    if (authenticatedFetch === handler) authenticatedFetch = undefined;
  };
}
