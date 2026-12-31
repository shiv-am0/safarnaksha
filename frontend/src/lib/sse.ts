/**
 * Server-Sent Events over fetch(). The browser's EventSource can't send headers, and our
 * job streams need the trip's X-Trip-Token, so we read the stream ourselves.
 *
 * Wire format (WHATWG HTML, "server-sent events"): lines of `field: value`; a blank line ends
 * one message; lines starting with ":" are comments (keep-alive pings).
 */

export interface SseMessage {
  id?: string;
  event?: string;
  data: string;
}

/** An incremental parser: feed it text as it arrives, get back the messages it completed. */
export function createSseParser(): (chunk: string) => SseMessage[] {
  let buffer = "";
  let data: string[] = [];
  let id: string | undefined;
  let event: string | undefined;

  function line(text: string, done: SseMessage[]) {
    if (text === "") {
      if (data.length) done.push({ id, event, data: data.join("\n") });
      data = [];
      event = undefined; // the id carries over to later messages, per the spec
      return;
    }
    if (text.startsWith(":")) return;
    const colon = text.indexOf(":");
    const field = colon === -1 ? text : text.slice(0, colon);
    let value = colon === -1 ? "" : text.slice(colon + 1);
    if (value.startsWith(" ")) value = value.slice(1);
    if (field === "data") data.push(value);
    else if (field === "id") id = value;
    else if (field === "event") event = value;
  }

  return (chunk) => {
    buffer += chunk;
    // A "\r" at the very end may be the first half of "\r\n": hold it back until more comes.
    const heldCr = buffer.endsWith("\r");
    const lines = (heldCr ? buffer.slice(0, -1) : buffer).split(/\r\n|\r|\n/);
    // The last piece may be half a line; keep it for the next chunk.
    buffer = (lines.pop() ?? "") + (heldCr ? "\r" : "");
    const done: SseMessage[] = [];
    for (const text of lines) line(text, done);
    return done;
  };
}

export class SseHttpError extends Error {
  constructor(readonly status: number) {
    super(`Event stream request failed (${status})`);
  }
}

interface ReadSseOptions {
  headers: Record<string, string>;
  signal: AbortSignal;
  onMessage: (message: SseMessage) => void;
}

/** Read one event stream until the server ends it. Throws on HTTP errors and network loss. */
export async function readSse(
  url: string,
  { headers, signal, onMessage }: ReadSseOptions,
): Promise<void> {
  const response = await fetch(url, {
    headers: { Accept: "text/event-stream", ...headers },
    signal,
    cache: "no-store",
  });
  if (!response.ok || !response.body) throw new SseHttpError(response.status);
  const parse = createSseParser();
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    parse(value).forEach(onMessage);
  }
  parse("\n\n").forEach(onMessage); // a last message without its blank line
}
