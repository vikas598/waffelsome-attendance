// The access token lives only in memory. The refresh token is an httpOnly cookie
// the browser sends by itself, so a reload gets a new access token from it.

// Empty on the website, which shares its address with /api. The phone app sets it in .env.app.
const BASE = `${import.meta.env.VITE_API_ORIGIN ?? ""}/api/v1`;

export class ApiError extends Error {
  code: string;
  status: number;

  constructor(code: string, message: string, status: number) {
    super(message);
    this.code = code;
    this.status = status;
  }
}

type ErrorBody = {
  code?: string;
  message?: string;
  fields?: { field: string; message: string }[];
};

type Options = { method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE"; body?: unknown };

let accessToken: string | null = null;
let onSignedOut: () => void = () => {};
let refreshing: Promise<boolean> | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function setSignedOutListener(listener: () => void): void {
  onSignedOut = listener;
}

function unreachable(): ApiError {
  return new ApiError("OFFLINE", "Cannot reach the server. Check your connection and try again.", 0);
}

async function send(path: string, options: Options): Promise<Response> {
  const headers: Record<string, string> = {};
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  // A form (the photo upload) sets its own content type.
  const { body } = options;
  const isForm = body instanceof FormData;
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  try {
    return await fetch(BASE + path, {
      method: options.method ?? "GET",
      headers,
      body: body === undefined || isForm ? (body as FormData | undefined) : JSON.stringify(body),
    });
  } catch {
    throw unreachable();
  }
}

async function readBody(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    // A proxy or a stopped server answers with something that is not JSON.
    throw unreachable();
  }
}

/** True if the refresh cookie gave a new access token. Calls made together share one request. */
export function refreshSession(): Promise<boolean> {
  refreshing ??= (async () => {
    const response = await send("/auth/refresh", { method: "POST" });
    if (response.status === 401) {
      accessToken = null;
      return false;
    }
    const body = await readBody(response);
    if (!response.ok) {
      // The server answered, so the connection is not what is wrong.
      const error = body as ErrorBody;
      throw new ApiError(
        error.code ?? "UNKNOWN",
        error.message ?? "Something went wrong. Try again.",
        response.status,
      );
    }
    accessToken = (body as { access_token: string }).access_token;
    return true;
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

export async function api<T>(path: string, options: Options = {}): Promise<T> {
  let response = await send(path, options);
  let body = await readBody(response);

  if (response.status === 401 && (body as ErrorBody).code === "NOT_AUTHENTICATED") {
    if (await refreshSession()) {
      response = await send(path, options);
      body = await readBody(response);
    }
    if (response.status === 401) onSignedOut();
  }

  if (!response.ok) {
    const error = body as ErrorBody;
    const fields = error.fields?.map((item) => item.message).join(" ");
    throw new ApiError(
      error.code ?? "UNKNOWN",
      fields || error.message || "Something went wrong. Try again.",
      response.status,
    );
  }
  return body as T;
}

/** Saves a file from the API. A plain link would not carry the sign-in token. */
export async function download(path: string, filename: string): Promise<void> {
  let response = await send(path, {});
  if (response.status === 401) {
    if (await refreshSession()) response = await send(path, {});
    if (response.status === 401) onSignedOut();
  }
  if (!response.ok) {
    const error = (await readBody(response)) as ErrorBody;
    throw new ApiError(
      error.code ?? "UNKNOWN",
      error.message ?? "The file could not be downloaded.",
      response.status,
    );
  }
  if (import.meta.env.MODE === "app") {
    const { shareTextFile } = await import("../native");
    // Reading as text drops the mark that tells Excel the file is UTF-8, so it is put back.
    const text = (await response.text()).replace(/^\ufeff?/, "\ufeff");
    await shareTextFile(text, filename);
    return;
  }
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
