// src/index.ts
function isRecord(value) {
  return typeof value === "object" && value !== null;
}
function parseApiError(error) {
  if (typeof error === "string") {
    return error.trim() || "Something went wrong";
  }
  if (isRecord(error)) {
    if (isRecord(error.error) && typeof error.error.message === "string") {
      const msg = error.error.message.trim();
      if (msg) return msg;
    }
    if (isRecord(error.response) && isRecord(error.response.data)) {
      const data = error.response.data;
      if (typeof data.detail === "string" && data.detail.trim().length > 0) {
        return data.detail.trim();
      }
      if (Array.isArray(data.detail)) {
        const msgs = data.detail.map((item) => isRecord(item) && typeof item.msg === "string" ? item.msg.trim() : String(item).trim()).filter(Boolean);
        if (msgs.length > 0) {
          return msgs.join(", ");
        }
      }
      if (typeof data.message === "string" && data.message.trim().length > 0) {
        return data.message.trim();
      }
    }
    if (typeof error.detail === "string" && error.detail.trim().length > 0) {
      return error.detail.trim();
    }
    if (typeof error.message === "string" && error.message.trim().length > 0) {
      return error.message.trim();
    }
  }
  return "Something went wrong";
}
function parseApiResponse(response, fallback) {
  if (isRecord(response)) {
    if ("data" in response) {
      const data = response.data;
      if (isRecord(data) && "data" in data && !("items" in data)) {
        return data.data ?? fallback;
      }
      return data ?? fallback;
    }
    return response ?? fallback;
  }
  return response ?? fallback;
}
function isApiSuccess(response) {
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
function parseApiSuccessMessage(response, fallbackMessage = "Operation completed successfully") {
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
function parsePaginatedResponse(response) {
  const data = parseApiResponse(response);
  if (Array.isArray(data)) {
    return {
      items: data,
      total: data.length
    };
    console.log(data)
  }
  if (isRecord(data)) {
    const items = Array.isArray(data.items) ? data.items : [];
    const total = typeof data.total === "number" ? data.total : items.length;
    const page = typeof data.page === "number" ? data.page : void 0;
    const pageSize = typeof data.page_size === "number" ? data.page_size : typeof data.pageSize === "number" ? data.pageSize : void 0;
    return { items, total, page, pageSize };
  }
  return { items: [], total: 0 };
}
export {
  isApiSuccess,
  parseApiError,
  parseApiResponse,
  parseApiSuccessMessage,
  parsePaginatedResponse
};
