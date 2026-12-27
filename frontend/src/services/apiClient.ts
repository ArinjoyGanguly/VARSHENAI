import { APP_CONFIG } from '@/utils/constants';

export class ApiError extends Error {
  status: number;
  code: string;
  isNetworkError: boolean;

  constructor(message: string, options?: { status?: number; code?: string; isNetworkError?: boolean }) {
    super(message);
    this.name = 'ApiError';
    this.status = options?.status ?? 0;
    this.code = options?.code ?? 'UNKNOWN_ERROR';
    this.isNetworkError = options?.isNetworkError ?? false;
  }
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE';
  body?: unknown;
  signal?: AbortSignal;
  params?: Record<string, string | number | undefined | null>;
  timeoutMs?: number;
}

export async function apiRequest<T>(endpoint: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, signal, params, timeoutMs = 6000 } = options;

  const base = APP_CONFIG.apiBaseUrl.replace(/\/+$/, '');
  const cleanEndpoint = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
  const url = new URL(`${base}${cleanEndpoint}`);

  if (params) {
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== '') {
        url.searchParams.set(key, String(value));
      }
    });
  }

  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), timeoutMs);

  const onExternalAbort = () => controller.abort();
  if (signal) {
    if (signal.aborted) {
      controller.abort();
    } else {
      signal.addEventListener('abort', onExternalAbort, { once: true });
    }
  }

  try {
    const response = await fetch(url.toString(), {
      method,
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });

    if (!response.ok) {
      let detail = `Request failed with status ${response.status}`;
      try {
        const errBody = await response.json();
        if (errBody?.detail) detail = String(errBody.detail);
        else if (errBody?.message) detail = String(errBody.message);
      } catch {
        // Ignore JSON parse errors on error bodies
      }
      throw new ApiError(detail, {
        status: response.status,
        code: `HTTP_${response.status}`,
      });
    }

    return (await response.json()) as T;
  } catch (err) {
    if (err instanceof ApiError) {
      throw err;
    }
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiError('Request timed out or was cancelled.', {
        code: 'ABORTED',
        isNetworkError: true,
      });
    }
    throw new ApiError(
      'Unable to reach VARSHAAI climate intelligence backend. Verify API service availability.',
      {
        code: 'BACKEND_UNREACHABLE',
        isNetworkError: true,
      }
    );
  } finally {
    window.clearTimeout(timeoutId);
    if (signal) {
      signal.removeEventListener('abort', onExternalAbort);
    }
  }
}
