function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

/**
 * Extracts a human-readable error message from an unknown error or API response.
 *
 * Supports:
 * - Nested API error objects: { error: { message: string } }
 * - Axios/FastAPI responses: error.response.data.detail (string or validation array)
 * - Axios/FastAPI responses: error.response.data.message
 * - Top-level error details: { detail: string }
 * - Standard Error instances or objects: { message: string }
 * - Direct strings
 * - Fallback: "Something went wrong"
 */
export function parseApiError(error: unknown): string {
  if (typeof error === "string") {
    return error.trim() || "Something went wrong";
  }

  if (isRecord(error)) {
    // 1. Nested { error: { message: string } }
    if (isRecord(error.error) && typeof error.error.message === "string") {
      const msg = error.error.message.trim();
      if (msg) return msg;
    }

    // 2. Axios-like response { response: { data: { detail, message } } }
    if (isRecord(error.response) && isRecord(error.response.data)) {
      const data = error.response.data;

      // FastAPI string detail: { detail: "Invalid credentials" }
      if (typeof data.detail === "string" && data.detail.trim().length > 0) {
        return data.detail.trim();
      }

      // FastAPI validation error array: { detail: [{ loc: [...], msg: "field required" }] }
      if (Array.isArray(data.detail)) {
        const msgs = data.detail
          .map((item) => (isRecord(item) && typeof item.msg === "string" ? item.msg.trim() : String(item).trim()))
          .filter(Boolean);
        if (msgs.length > 0) {
          return msgs.join(", ");
        }
      }

      // Generic message inside data: { message: "Not found" }
      if (typeof data.message === "string" && data.message.trim().length > 0) {
        return data.message.trim();
      }
    }

    // 3. Top-level detail property: { detail: string }
    if (typeof error.detail === "string" && error.detail.trim().length > 0) {
      return error.detail.trim();
    }

    // 4. Standard Error instance or { message: string }
    if (typeof error.message === "string" && error.message.trim().length > 0) {
      return error.message.trim();
    }
  }

  return "Something went wrong";
}

/**
 * Safely extracts the data payload from an Axios response, fetch response, or raw data object.
 * Automatically unwraps `response.data` or nested `response.data.data`.
 */
export function parseApiResponse<T = unknown>(response: unknown, fallback?: T): T {
  if (isRecord(response)) {
    // Axios response wrapper
    if ("data" in response) {
      const data = response.data;
      if (isRecord(data) && "data" in data && !("items" in data)) {
        return (data.data as T) ?? (fallback as T);
      }
      return (data as T) ?? (fallback as T);
    }
    return (response as T) ?? (fallback as T);
  }
  return (response as T) ?? (fallback as T);
}

/**
 * Checks whether an API response, HTTP status code, or status object indicates success.
 */
export function isApiSuccess(response: unknown): boolean {
  if (typeof response === "number") {
    return response >= 200 && response < 300;
  }
  if (isRecord(response)) {
    if (typeof response.status === "number") {
      return response.status >= 200 && response.status < 300;
    }
    if (typeof response.success === "boolean") {
      return response.success;
    }
    if (isRecord(response.data) && typeof response.data.success === "boolean") {
      return response.data.success;
    }
    return !("error" in response) && !("errors" in response);
  }
  return false;
}

/**
 * Extracts a success message from an API response, or returns a fallback message.
 */
export function parseApiSuccessMessage(
  response: unknown,
  fallbackMessage = "Operation completed successfully"
): string {
  if (typeof response === "string" && response.trim().length > 0) {
    return response.trim();
  }
  if (isRecord(response)) {
    const target = isRecord(response.data) ? response.data : response;

    if (typeof target.message === "string" && target.message.trim().length > 0) {
      return target.message.trim();
    }
    if (typeof target.detail === "string" && target.detail.trim().length > 0) {
      return target.detail.trim();
    }
  }
  return fallbackMessage;
}

export interface PaginatedResult<T> {
  items: T[];
  total: number;
  page?: number;
  pageSize?: number;
}

/**
 * Standardizes paginated responses from FastAPI or REST backends (e.g. { items, total, page, page_size }).
 */
export function parsePaginatedResponse<T>(response: unknown): PaginatedResult<T> {
  const data = parseApiResponse<unknown>(response);

  if (Array.isArray(data)) {
    return {
      items: data as T[],
      total: data.length,
    };
  }

  if (isRecord(data)) {
    const items = Array.isArray(data.items) ? (data.items as T[]) : [];
    const total = typeof data.total === "number" ? data.total : items.length;
    const page = typeof data.page === "number" ? data.page : undefined;
    const pageSize =
      typeof data.page_size === "number"
        ? data.page_size
        : typeof data.pageSize === "number"
        ? data.pageSize
        : undefined;

    return { items, total, page, pageSize };
  }

  return { items: [], total: 0 };
}
