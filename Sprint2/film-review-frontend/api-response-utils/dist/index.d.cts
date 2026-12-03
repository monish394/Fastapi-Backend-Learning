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
declare function parseApiError(error: unknown): string;
/**
 * Safely extracts the data payload from an Axios response, fetch response, or raw data object.
 * Automatically unwraps `response.data` or nested `response.data.data`.
 */
declare function parseApiResponse<T = unknown>(response: unknown, fallback?: T): T;
/**
 * Checks whether an API response, HTTP status code, or status object indicates success.
 */
declare function isApiSuccess(response: unknown): boolean;
/**
 * Extracts a success message from an API response, or returns a fallback message.
 */
declare function parseApiSuccessMessage(response: unknown, fallbackMessage?: string): string;
interface PaginatedResult<T> {
    items: T[];
    total: number;
    page?: number;
    pageSize?: number;
}
/**
 * Standardizes paginated responses from FastAPI or REST backends (e.g. { items, total, page, page_size }).
 */
declare function parsePaginatedResponse<T>(response: unknown): PaginatedResult<T>;

export { isApiSuccess, parseApiError, parseApiResponse, parseApiSuccessMessage, parsePaginatedResponse };
export type { PaginatedResult };
