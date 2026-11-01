import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { apiUrl } from "../config/api";
import {
  USER_SECRETS_CHANGED_EVENT,
  type UserSecretMetadata,
} from "../utils/userSecrets";

export function useUserSecrets() {
  const { fetchJSON, isAuthenticated } = useAuth();
  const [secrets, setSecrets] = useState<UserSecretMetadata[]>([]);
  const [loading, setLoading] = useState(true);

  const reload = useCallback(async () => {
    if (!isAuthenticated) {
      setSecrets([]);
      setLoading(false);
      return;
    }

    setLoading(true);
    try {
      const response = await fetchJSON<{ secrets?: UserSecretMetadata[] }>(
        apiUrl("/api/user-secrets"),
      );
      setSecrets(Array.isArray(response.secrets) ? response.secrets : []);
    } catch {
      setSecrets([]);
    } finally {
      setLoading(false);
    }
  }, [fetchJSON, isAuthenticated]);

  useEffect(() => {
    void reload();
    const reloadOnChange = () => void reload();
    window.addEventListener("focus", reloadOnChange);
    window.addEventListener(USER_SECRETS_CHANGED_EVENT, reloadOnChange);
    return () => {
      window.removeEventListener("focus", reloadOnChange);
      window.removeEventListener(USER_SECRETS_CHANGED_EVENT, reloadOnChange);
    };
  }, [reload]);

  return { secrets, setSecrets, loading };
}
