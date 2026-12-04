import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import {
  apiRequest,
  clearStoredTokens,
  getStoredTokens,
  setStoredTokens,
} from "../lib/apiClient";
import type { LoginResponse, User, UserRole } from "../types/api";

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<User>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<User | null>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function getHomePathForRole(role: UserRole): string {
  switch (role) {
    case "ADMIN":
      return "/admin/dashboard";
    case "ORGANIZER":
      return "/organizer/dashboard";
    case "POS":
      return "/pos/sell";
    case "SCANNER":
      return "/scanner/validate";
    case "ATTENDEE":
    default:
      return "/attendee/dashboard";
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  const refreshUser = useCallback(async (): Promise<User | null> => {
    const { access } = getStoredTokens();
    if (!access) {
      setUser(null);
      return null;
    }
    try {
      const me = await apiRequest<User>("/auth/me/");
      setUser(me);
      return me;
    } catch {
      clearStoredTokens();
      setUser(null);
      return null;
    }
  }, []);

  useEffect(() => {
    void (async () => {
      await refreshUser();
      setIsLoading(false);
    })();
  }, [refreshUser]);

  const login = useCallback(
    async (email: string, password: string): Promise<User> => {
      const res = await apiRequest<LoginResponse>("/auth/login/", {
        method: "POST",
        auth: false,
        body: { email, password },
      });
      setStoredTokens(res.access, res.refresh);
      setUser(res.user);
      return res.user;
    },
    [],
  );

  const logout = useCallback(async (): Promise<void> => {
    const { refresh } = getStoredTokens();
    try {
      if (refresh) {
        await apiRequest<void>("/auth/logout/", {
          method: "POST",
          body: { refresh },
        });
      }
    } catch {
      // Clear local session regardless of server response
    } finally {
      clearStoredTokens();
      setUser(null);
    }
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({ user, isLoading, login, logout, refreshUser }),
    [user, isLoading, login, logout, refreshUser],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
