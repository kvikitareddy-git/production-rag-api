let key = "";
export function setKey(value) {
  key = value;
}
async function request(path, method, body) {
  const headers = {};
  if (key) headers["X-API-Key"] = key;
  if (body && !(body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(body);
  }
  const response = await fetch("/api" + path, { method, body, headers });
  if (!response.ok) {
    if (response.status === 401)
      window.dispatchEvent(new Event("folio-locked"));
    const { detail } = await response.json().catch(() => ({}));
    throw new Error(
      typeof detail === "string"
        ? detail
        : detail?.[0]?.msg || "The API could not process this request.",
    );
  }
  return response;
}
export async function api(path, method = "GET", body) {
  const response = await request(path, method, body);
  return response.status === 204 ? null : response.json();
}

// A network read can split a UTF-8 code point or combine several SSE frames.
export async function readEvents(stream, onEvent) {
  const reader = stream.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += value;
      const frames = buffer.split(/\r?\n\r?\n/);
      buffer = frames.pop();
      for (const frame of frames) {
        const lines = frame.split(/\r?\n/);
        const type = lines
          .find((s) => s.startsWith("event:"))
          ?.slice(6)
          .trim();
        const json = lines
          .filter((s) => s.startsWith("data:"))
          .map((s) => s.slice(5))
          .join("\n");
        if (!json) continue;
        const payload = JSON.parse(json);
        if (type === "failed") throw new Error(payload.detail);
        if (type === "done") return payload;
        onEvent(type, payload);
      }
    }
    throw new Error("Connection interrupted. Please retry your question.");
  } finally {
    reader.releaseLock();
  }
}
export async function ask(payload, onEvent) {
  const response = await request("/ask/stream", "POST", payload);
  return readEvents(response.body, onEvent);
}
