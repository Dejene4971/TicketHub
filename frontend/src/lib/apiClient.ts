import type { ApiErrorEnvelope } from "../types/api";

export const API_BASE_URL =
  import.meta.env.VITE_API_URL || "http://localhost:8000/api";

const ACCESS_KEY = "tickethub_access_token";
const REFRESH_KEY = "tickethub_refresh_token";

export class ApiClientError extends Error {
  status: number;
  code: string;
  details: Record<string, unknown>;

  constructor(
    status: number,
    code: string,
    message: string,
    details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function getStoredTokens(): { access: string | null; refresh: string | null } {
  return {
    access: localStorage.getItem(ACCESS_KEY),
    refresh: localStorage.getItem(REFRESH_KEY),
  };
}

export function setStoredTokens(access: string, refresh: string): void {
  localStorage.setItem(ACCESS_KEY, access);
  localStorage.setItem(REFRESH_KEY, refresh);
}

export function clearStoredTokens(): void {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

export function extractFieldErrors(err: unknown): string {
  if (err instanceof ApiClientError) {
    const entries = Object.entries(err.details);
    if (entries.length > 0) {
      const parts: string[] = [];
      for (const [field, val] of entries) {
        if (Array.isArray(val)) {
          parts.push(`${field}: ${val.map(String).join(", ")}`);
        } else if (typeof val === "string") {
          parts.push(`${field}: ${val}`);
        }
      }
      if (parts.length > 0) {
        return `${err.message} (${parts.join("; ")})`;
      }
    }
    return err.message;
  }
  if (err instanceof Error) return err.message;
  return "An unexpected error occurred.";
}

let refreshPromise: Promise<string | null> | null = null;

async function attemptTokenRefresh(): Promise<string | null> {
  const { refresh } = getStoredTokens();
  if (!refresh) return null;

  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await fetch(`${API_BASE_URL}/auth/token/refresh/`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh }),
        });
        if (!res.ok) {
          clearStoredTokens();
          return null;
        }
        const data = (await res.json()) as { access: string; refresh?: string };
        localStorage.setItem(ACCESS_KEY, data.access);
        if (data.refresh) {
          localStorage.setItem(REFRESH_KEY, data.refresh);
        }
        return data.access;
      } catch {
        clearStoredTokens();
        return null;
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

function buildUrl(
  path: string,
  params?: Record<string, string | number | boolean | undefined | null>,
): string {
  const cleanPath = path.startsWith("/") ? path : `/${path}`;
  const url = new URL(`${API_BASE_URL}${cleanPath}`, window.location.origin);
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== "") {
        url.searchParams.set(k, String(v));
      }
    }
  }
  return url.toString();
}

async function parseErrorResponse(res: Response): Promise<ApiClientError> {
  try {
    const body = (await res.json()) as Partial<ApiErrorEnvelope> & {
      message?: string;
      result?: string;
    };
    if (body && body.error) {
      return new ApiClientError(
        res.status,
        body.error.code || "API_ERROR",
        body.error.message || "Request failed.",
        body.error.details || {},
      );
    }
    if (body && body.message) {
      return new ApiClientError(
        res.status,
        body.result || "API_ERROR",
        body.message,
      );
    }
  } catch {
    // Fall through to status text
  }
  return new ApiClientError(
    res.status,
    "HTTP_ERROR",
    res.statusText || "Request failed.",
  );
}

export interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  params?: Record<string, string | number | boolean | undefined | null>;
  auth?: boolean;
  isFormData?: boolean;
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const { method = "GET", body, params, auth = true, isFormData = false } = options;

  const makeFetch = async (tokenOverride?: string | null): Promise<Response> => {
    const headers: Record<string, string> = {};
    if (!isFormData) {
      headers["Content-Type"] = "application/json";
    }
    if (auth) {
      const token = tokenOverride ?? getStoredTokens().access;
      if (token) {
        headers["Authorization"] = `Bearer ${token}`;
      }
    }

    const requestBody =
      body === undefined
        ? undefined
        : isFormData
          ? (body as FormData)
          : JSON.stringify(body);

    return fetch(buildUrl(path, params), {
      method,
      headers,
      body: requestBody,
    });
  };

  let res = await makeFetch();

  if (res.status === 401 && auth && getStoredTokens().refresh) {
    const newAccess = await attemptTokenRefresh();
    if (newAccess) {
      res = await makeFetch(newAccess);
    }
  }

  if (!res.ok) {
    throw await parseErrorResponse(res);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  return (await res.json()) as T;
}

export async function apiFetchBlob(path: string): Promise<Blob> {
  const makeFetch = async (tokenOverride?: string | null): Promise<Response> => {
    const headers: Record<string, string> = {};
    const token = tokenOverride ?? getStoredTokens().access;
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    return fetch(buildUrl(path), { method: "GET", headers });
  };

  let res = await makeFetch();
  if (res.status === 401 && getStoredTokens().refresh) {
    const newAccess = await attemptTokenRefresh();
    if (newAccess) {
      res = await makeFetch(newAccess);
    }
  }
  if (!res.ok) {
    throw await parseErrorResponse(res);
  }
  return res.blob();
}
