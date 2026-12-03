# @monish394/api-response-utils

Reusable API response, success payload, and error parser utility for frontend applications interacting with REST and FastAPI backends.

## Features

- **Success Response Extraction (`parseApiResponse`)**: Safely unwraps Axios `response.data` or nested payloads with fallback defaults.
- **Success Status Verification (`isApiSuccess`)**: Conveniently validates HTTP status codes (2xx) or boolean success flags.
- **Success Message Extraction (`parseApiSuccessMessage`)**: Retrieves success messages from API response bodies or falls back to a custom default.
- **Paginated Response Parsing (`parsePaginatedResponse`)**: Standardizes paginated items and counts from FastAPI endpoints (`{ items, total, page, page_size }`).
- **Universal Error Extraction (`parseApiError`)**: Extracts human-readable error messages from unknown error objects, Axios responses, FastAPI validation errors, standard `Error` instances, or strings.
- **Zero Runtime Dependencies**: Ultra-lightweight and fast.
- **Dual Module Support**: Full CommonJS and ESM support with first-class TypeScript `.d.ts` declaration types.

## Installation

```bash
npm install @monish394/api-response-utils
```

## Quick Start

### 1. Success Handling
```typescript
import { 
  parseApiResponse, 
  isApiSuccess, 
  parseApiSuccessMessage,
  parsePaginatedResponse 
} from '@monish394/api-response-utils';

// Unwrapping response data payload
const response = await api.get('/films');
const films = parseApiResponse<Film[]>(response, []);

// Checking status
if (isApiSuccess(response)) {
  console.log("Request succeeded!");
}

// Handling paginated data
const { items, total } = parsePaginatedResponse<Film>(response);
console.log(`Loaded ${items.length} of ${total} films`);

// Extracting success messages
const deleteRes = await api.delete('/files/123');
const successMessage = parseApiSuccessMessage(deleteRes, 'File deleted successfully');
```

### 2. Error Handling
```typescript
import { parseApiError } from '@monish394/api-response-utils';

try {
  await api.post('/reviews', data);
} catch (error) {
  const message = parseApiError(error);
  console.error(message);
}
```

## License

MIT
