import { DELETE, GET, OPTIONS, PATCH, POST, PUT } from "../[...path]/route";

function makeRequest(options: {
  url: string;
  method: string;
  headers?: Record<string, string>;
  body?: unknown;
}): Request {
  return {
    url: options.url,
    method: options.method,
    headers: new Headers(options.headers ?? {}),
    body: options.body ?? null,
  } as unknown as Request;
}

describe("API v1 proxy route", () => {
  beforeEach(() => {
    jest.resetAllMocks();
    (global.fetch as unknown as jest.Mock) = jest.fn();
    process.env.BACKEND_API_URL = "http://backend:8000/api/v1";
    process.env.API_ACCESS_KEY = "server-secret-key";
    delete process.env.API_ACCESS_KEYS;
  });

  afterEach(() => {
    delete process.env.BACKEND_API_URL;
    delete process.env.API_ACCESS_KEY;
    delete process.env.API_ACCESS_KEYS;
  });

  it("forwards requests to backend and injects X-API-Key server-side", async () => {
    (global.fetch as unknown as jest.Mock).mockResolvedValueOnce(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: {
          "Content-Type": "application/json",
          "X-Request-ID": "req-1",
        },
      })
    );

    const request = makeRequest({
      url: "http://localhost/api/v1/search?foo=1",
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-User-Email": "user@example.com",
        "X-API-Key": "malicious-client-key",
      },
    });

    const response = await POST(request, { params: Promise.resolve({ path: ["search"] }) });

    expect(global.fetch).toHaveBeenCalledTimes(1);
    const [backendUrl, init] = (global.fetch as unknown as jest.Mock).mock.calls[0] as [
      string,
      RequestInit & { headers?: Headers },
    ];

    expect(backendUrl).toBe("http://backend:8000/api/v1/search?foo=1");
    expect(init.method).toBe("POST");

    const headers = init.headers as Headers;
    expect(headers.get("X-API-Key")).toBe("server-secret-key");
    expect(headers.get("Content-Type")).toBe("application/json");
    // An asserted identity never reaches the backend: a browser can put any
    // address in the header, so the proxy drops it and the backend resolves
    // the account behind the session token instead.
    expect(headers.get("X-User-Email")).toBeNull();

    expect(response.status).toBe(200);
    expect(response.headers.get("X-Request-ID")).toBe("req-1");
  });

  it("forwards the session cookie and authorization header, but overrides client-supplied X-API-Key", async () => {
    (global.fetch as unknown as jest.Mock).mockResolvedValueOnce(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: {
          "Content-Type": "application/json",
        },
      })
    );

    const request = makeRequest({
      url: "http://localhost/api/v1/settings/notifications",
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Cookie: "access_token=jwt-token",
        Authorization: "Bearer jwt-token",
        "X-API-Key": "malicious-client-key",
      },
    });

    await POST(request, { params: Promise.resolve({ path: ["settings", "notifications"] }) });

    const [, init] = (global.fetch as unknown as jest.Mock).mock.calls[0] as [string, RequestInit & { headers?: Headers }];
    const headers = init.headers as Headers;
    // The backend reads the session from the access_token cookie or the
    // Authorization header — without them every authenticated surface 401s.
    expect(headers.get("cookie")).toBe("access_token=jwt-token");
    expect(headers.get("authorization")).toBe("Bearer jwt-token");
    expect(headers.get("X-API-Key")).toBe("server-secret-key");
  });

  it("forwards the address of the visitor, so a rate limit counts one caller and not all of them", async () => {
    (global.fetch as unknown as jest.Mock).mockResolvedValueOnce(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: {
          "Content-Type": "application/json",
        },
      })
    );

    const request = makeRequest({
      url: "http://localhost/api/v1/chat",
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Forwarded-For": "198.51.100.4",
        "CF-Connecting-IP": "198.51.100.4",
      },
    });

    await POST(request, { params: Promise.resolve({ path: ["chat"] }) });

    const [, init] = (global.fetch as unknown as jest.Mock).mock.calls[0] as [string, RequestInit & { headers?: Headers }];
    const headers = init.headers as Headers;
    // Without these the backend sees this proxy's own address, and every
    // visitor of a public deployment counts as one caller.
    expect(headers.get("x-forwarded-for")).toBe("198.51.100.4");
    expect(headers.get("x-real-ip")).toBe("198.51.100.4");
  });

  it("does not forward cf-connecting-ip, which Cloudflare refuses on a Cloudflare-fronted backend", async () => {
    (global.fetch as unknown as jest.Mock).mockResolvedValueOnce(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: {
          "Content-Type": "application/json",
        },
      })
    );

    const request = makeRequest({
      url: "http://localhost/api/v1/chat",
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "CF-Connecting-IP": "198.51.100.4",
      },
    });

    await POST(request, { params: Promise.resolve({ path: ["chat"] }) });

    const [, init] = (global.fetch as unknown as jest.Mock).mock.calls[0] as [string, RequestInit & { headers?: Headers }];
    const headers = init.headers as Headers;
    // `cf-connecting-ip` marks the request as coming through Cloudflare, and
    // a Cloudflare-fronted backend answers that with error 1000 ("DNS points
    // to prohibited IP") - a 403 on every API call. The address travels under
    // the other headers instead.
    expect(headers.get("cf-connecting-ip")).toBeNull();
    expect(headers.get("x-forwarded-for")).toBe("198.51.100.4");
    expect(headers.get("x-real-ip")).toBe("198.51.100.4");
  });

  it("falls back to the right-most x-forwarded-for hop, which the browser cannot write", async () => {
    (global.fetch as unknown as jest.Mock).mockResolvedValueOnce(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: {
          "Content-Type": "application/json",
        },
      })
    );

    const request = makeRequest({
      url: "http://localhost/api/v1/chat",
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Forwarded-For": "198.51.100.7, 10.0.0.1",
      },
    });

    await POST(request, { params: Promise.resolve({ path: ["chat"] }) });

    const [, init] = (global.fetch as unknown as jest.Mock).mock.calls[0] as [string, RequestInit & { headers?: Headers }];
    const headers = init.headers as Headers;
    // The first entry is whatever the browser sent; the right-most hop is
    // the one the last proxy appended. The old expectation trusted the former.
    expect(headers.get("x-forwarded-for")).toBe("10.0.0.1");
    expect(headers.get("x-real-ip")).toBe("10.0.0.1");
  });

  it("ignores a spoofed x-forwarded-for and x-real-ip when cf-connecting-ip is present", async () => {
    (global.fetch as unknown as jest.Mock).mockResolvedValueOnce(
      new Response(JSON.stringify({ ok: true }), { status: 200 })
    );
    const request = makeRequest({
      url: "http://localhost/api/v1/chat",
      method: "POST",
      headers: {
        "cf-connecting-ip": "203.0.113.9",
        "X-Forwarded-For": "1.2.3.4, 203.0.113.9",
        "X-Real-IP": "1.2.3.4",
      },
    });

    await POST(request, { params: Promise.resolve({ path: ["chat"] }) });

    const [, init] = (global.fetch as unknown as jest.Mock).mock.calls[0] as [string, RequestInit & { headers?: Headers }];
    const headers = init.headers as Headers;
    expect(headers.get("x-forwarded-for")).toBe("203.0.113.9");
    expect(headers.get("x-real-ip")).toBe("203.0.113.9");
  });

  it("does not trust a browser-written x-real-ip and forwards no address it cannot resolve", async () => {
    (global.fetch as unknown as jest.Mock).mockResolvedValueOnce(
      new Response(JSON.stringify({ ok: true }), { status: 200 })
    );
    const request = makeRequest({
      url: "http://localhost/api/v1/chat",
      method: "POST",
      headers: { "X-Real-IP": "1.2.3.4" },
    });

    await POST(request, { params: Promise.resolve({ path: ["chat"] }) });

    const [, init] = (global.fetch as unknown as jest.Mock).mock.calls[0] as [string, RequestInit & { headers?: Headers }];
    const headers = init.headers as Headers;
    expect(headers.get("x-forwarded-for")).toBeNull();
    expect(headers.get("x-real-ip")).toBeNull();
  });

  it("forwards the CORS headers so a preflight reaches the backend intact", async () => {
    (global.fetch as unknown as jest.Mock).mockResolvedValueOnce(
      new Response(null, {
        status: 204,
        headers: {
          "Access-Control-Allow-Origin": "https://demo.propvectorai.com",
          "Access-Control-Allow-Methods": "GET",
        },
      })
    );

    const request = makeRequest({
      url: "http://localhost/api/v1/search",
      method: "OPTIONS",
      headers: {
        Origin: "https://demo.propvectorai.com",
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "content-type",
      },
    });

    const response = await OPTIONS(request, { params: Promise.resolve({ path: ["search"] }) });

    const [, init] = (global.fetch as unknown as jest.Mock).mock.calls[0] as [
      string,
      RequestInit & { headers?: Headers },
    ];
    const headers = init.headers as Headers;
    // Without these the backend cannot recognise a browser request and drops
    // the allow-origin header, and a preflight loses the method and header it
    // is asking about — so the backend answers 405 instead of the preflight.
    expect(headers.get("origin")).toBe("https://demo.propvectorai.com");
    expect(headers.get("access-control-request-method")).toBe("GET");
    expect(headers.get("access-control-request-headers")).toBe("content-type");

    expect(response.status).toBe(204);
    expect(response.headers.get("Access-Control-Allow-Origin")).toBe(
      "https://demo.propvectorai.com"
    );
  });

  it("supports empty path and omits X-API-Key when no access key env is set", async () => {
    delete process.env.API_ACCESS_KEY;
    delete process.env.API_ACCESS_KEYS;

    (global.fetch as unknown as jest.Mock).mockResolvedValueOnce(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: {
          "Content-Type": "application/json",
        },
      })
    );

    const request = makeRequest({
      url: "http://localhost/api/v1?x=1",
      method: "GET",
      headers: {
        Accept: "application/json",
      },
    });

    await GET(request, { params: Promise.resolve({ path: [] }) });

    const [backendUrl, init] = (global.fetch as unknown as jest.Mock).mock.calls[0] as [
      string,
      RequestInit & { headers?: Headers; body?: unknown },
    ];
    expect(backendUrl).toBe("http://backend:8000/api/v1?x=1");

    const headers = init.headers as Headers;
    expect(headers.get("X-API-Key")).toBeNull();
    expect(init.body).toBeUndefined();
  });

  it("falls back to API_ACCESS_KEYS when API_ACCESS_KEY is missing", async () => {
    delete process.env.API_ACCESS_KEY;
    process.env.API_ACCESS_KEYS = " rotated-key-1 , rotated-key-2 ";

    (global.fetch as unknown as jest.Mock).mockResolvedValueOnce(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: {
          "Content-Type": "application/json",
        },
      })
    );

    const request = makeRequest({
      url: "http://localhost/api/v1/verify-auth",
      method: "GET",
      headers: {
        Accept: "application/json",
      },
    });

    await GET(request, { params: Promise.resolve({ path: ["verify-auth"] }) });

    const [, init] = (global.fetch as unknown as jest.Mock).mock.calls[0] as [
      string,
      RequestInit & { headers?: Headers },
    ];
    const headers = init.headers as Headers;
    expect(headers.get("X-API-Key")).toBe("rotated-key-1");
  });

  it("marks every forwarded request as a request through the page", async () => {
    (global.fetch as unknown as jest.Mock).mockResolvedValueOnce(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: {
          "Content-Type": "application/json",
        },
      })
    );

    const request = makeRequest({
      url: "http://localhost/api/v1/admin/version",
      method: "GET",
      headers: {
        Accept: "application/json",
        // A browser may send the marker itself - it must not survive.
        "X-Aire-Proxy": "forged",
      },
    });

    await GET(request, { params: Promise.resolve({ path: ["admin", "version"] }) });

    const [, init] = (global.fetch as unknown as jest.Mock).mock.calls[0] as [
      string,
      RequestInit & { headers?: Headers },
    ];
    const headers = init.headers as Headers;
    // The proxy lends the deployment's API key to every visitor of the page,
    // so the backend needs to know that the key it just received belongs to
    // the deployment and not to the caller. The marker is set here and is not
    // forwarded from the browser, so it cannot be forged.
    expect(headers.get("x-aire-proxy")).toBe("web-frontend");
  });

  it("exposes method wrappers for PUT/PATCH/DELETE/OPTIONS", async () => {
    (global.fetch as unknown as jest.Mock).mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: {
          "Content-Type": "application/json",
        },
      })
    );

    const makeMethodRequest = (method: string) =>
      makeRequest({
        url: "http://localhost/api/v1/tools/mortgage-calculator",
        method,
        headers: { "Content-Type": "application/json" },
      });

    const params = Promise.resolve({ path: ["tools", "mortgage-calculator"] });
    await PUT(makeMethodRequest("PUT"), { params });
    await PATCH(makeMethodRequest("PATCH"), { params });
    await DELETE(makeMethodRequest("DELETE"), { params });
    await OPTIONS(makeMethodRequest("OPTIONS"), { params });

    expect(global.fetch).toHaveBeenCalledTimes(4);
  });

  it("returns 500 when BACKEND_API_URL is missing in production", async () => {
    const originalNodeEnv = process.env.NODE_ENV;
    process.env.NODE_ENV = "production";
    delete process.env.BACKEND_API_URL;

    const request = makeRequest({
      url: "http://localhost/api/v1/search",
      method: "GET",
      headers: {
        Accept: "application/json",
      },
    });

    const response = await GET(request, { params: Promise.resolve({ path: ["search"] }) });

    expect(response.status).toBe(500);
    const payload = (await response.json()) as { detail?: unknown };
    expect(payload.detail).toBe("BACKEND_API_URL must be set in production");
    expect(global.fetch).not.toHaveBeenCalled();

    process.env.NODE_ENV = originalNodeEnv;
  });

  it("returns 500 when BACKEND_API_URL points to localhost in production", async () => {
    const originalNodeEnv = process.env.NODE_ENV;
    process.env.NODE_ENV = "production";
    process.env.BACKEND_API_URL = "http://localhost:8000/api/v1";

    const request = makeRequest({
      url: "http://localhost/api/v1/search",
      method: "GET",
      headers: {
        Accept: "application/json",
      },
    });

    const response = await GET(request, { params: Promise.resolve({ path: ["search"] }) });

    expect(response.status).toBe(500);
    const payload = (await response.json()) as { detail?: unknown };
    expect(payload.detail).toBe("BACKEND_API_URL must not point to localhost in production");
    expect(global.fetch).not.toHaveBeenCalled();

    process.env.NODE_ENV = originalNodeEnv;
  });
});
