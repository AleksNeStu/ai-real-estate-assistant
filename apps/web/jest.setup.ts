import '@testing-library/jest-dom';
import { TextEncoder, TextDecoder } from 'util';

// Polyfill TextEncoder/TextDecoder for jspdf and other libraries
if (typeof globalThis.TextEncoder === 'undefined') {
  globalThis.TextEncoder = TextEncoder as typeof globalThis.TextEncoder;
}
if (typeof globalThis.TextDecoder === 'undefined') {
  globalThis.TextDecoder = TextDecoder as typeof globalThis.TextDecoder;
}

// Polyfill ResizeObserver for Recharts and other browser libraries
if (typeof globalThis.ResizeObserver === 'undefined') {
  globalThis.ResizeObserver = class ResizeObserver {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof globalThis.ResizeObserver;
}

// MapLibre builds its worker blob URL at import time; jsdom has no object URLs.
if (typeof URL.createObjectURL !== 'function') {
  URL.createObjectURL = () => 'blob:mock-map-worker';
  URL.revokeObjectURL = () => {};
}

// jsdom has no PointerEvent; the slider and drag handlers read clientX and
// pointerId from it, so typing the tests against MouseEvent keeps them real.
// Node-environment suites have neither DOM class and do not need it.
if (
  typeof globalThis.PointerEvent === 'undefined' &&
  typeof globalThis.MouseEvent !== 'undefined'
) {
  class PointerEventPolyfill extends MouseEvent {
    pointerId: number;
    pointerType: string;
    constructor(type: string, params: PointerEventInit = {}) {
      super(type, params);
      this.pointerId = params.pointerId ?? 0;
      this.pointerType = params.pointerType ?? 'mouse';
    }
  }
  globalThis.PointerEvent = PointerEventPolyfill as unknown as typeof PointerEvent;
}

type ResponseInitLike = {
  status?: number;
  statusText?: string;
  headers?: HeadersInit;
};

class PolyfilledResponse {
  body: unknown;
  status: number;
  statusText: string;
  headers: Headers;
  ok: boolean;

  constructor(body?: unknown, init?: ResponseInitLike) {
    this.body = body;
    this.status = init?.status ?? 200;
    this.statusText = init?.statusText ?? '';
    this.headers = new Headers(init?.headers);
    this.ok = this.status >= 200 && this.status < 300;
  }

  async text(): Promise<string> {
    return typeof this.body === 'string' ? this.body : '';
  }

  async json(): Promise<unknown> {
    const raw = await this.text();
    return raw ? JSON.parse(raw) : null;
  }
}

// Polyfill Response if not available
if (typeof Response === 'undefined') {
  (globalThis as unknown as { Response: unknown }).Response = PolyfilledResponse;
}

// Mock fetch globally
const mockFetch = jest.fn(() =>
  Promise.resolve(new PolyfilledResponse(JSON.stringify({ message: 'success' }), { status: 200 }))
);

(globalThis as unknown as { fetch: unknown }).fetch = mockFetch;
