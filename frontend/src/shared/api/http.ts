export const API_BASE = "/api";

interface ValidationErrorItem {
  loc?: Array<string | number>;
  msg?: string;
}

function extractErrorMessage(body: unknown, fallback: string): string {
  if (typeof body === "string" && body.trim()) {
    return body;
  }
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }
    if (Array.isArray(detail)) {
      const parts = detail
        .map((item: ValidationErrorItem) => {
          const loc = Array.isArray(item.loc) ? item.loc.join(".") : "";
          const msg = item.msg ?? "Invalid value";
          return loc ? `${loc}: ${msg}` : msg;
        })
        .filter(Boolean);
      if (parts.length > 0) {
        return parts.join("; ");
      }
    }
  }
  return fallback;
}

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }

  static async fromResponse(res: Response): Promise<ApiError> {
    const fallback = `Request failed with status ${res.status}`;
    try {
      const text = await res.text();
      if (!text) {
        return new ApiError(res.status, fallback);
      }
      try {
        const json: unknown = JSON.parse(text);
        return new ApiError(res.status, extractErrorMessage(json, fallback));
      } catch {
        return new ApiError(res.status, text);
      }
    } catch {
      return new ApiError(res.status, fallback);
    }
  }
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
  });

  if (!res.ok) {
    throw await ApiError.fromResponse(res);
  }

  return (await res.json()) as T;
}

export async function requestFormData<T>(
  path: string,
  formData: FormData,
  init?: Omit<RequestInit, "body">,
): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    ...init,
    body: formData,
  });

  if (!res.ok) {
    throw await ApiError.fromResponse(res);
  }

  return (await res.json()) as T;
}

export async function requestBlob(path: string, init?: RequestInit): Promise<Blob> {
  const res = await fetch(`${API_BASE}${path}`, init);

  if (!res.ok) {
    throw await ApiError.fromResponse(res);
  }

  return await res.blob();
}

export function checkHealth(): Promise<{ status: string }> {
  return request<{ status: string }>("/health");
}
