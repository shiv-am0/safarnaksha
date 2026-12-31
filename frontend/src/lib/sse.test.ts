import { describe, expect, it } from "vitest";

import { createSseParser } from "./sse";

describe("createSseParser", () => {
  it("reads id and data, and ignores keep-alive comments", () => {
    const parse = createSseParser();

    const messages = parse(': ping\n\nid: 0\ndata: {"type":"RUN_STARTED"}\n\n');

    expect(messages).toEqual([
      { id: "0", event: undefined, data: '{"type":"RUN_STARTED"}' },
    ]);
  });

  it("joins messages split across chunks, wherever the split falls", () => {
    const wire = 'id: 1\ndata: {"a":1}\n\nid: 2\r\ndata: {"b":2}\r\n\r\n';
    for (let cut = 1; cut < wire.length; cut++) {
      const parse = createSseParser();
      const messages = [
        ...parse(wire.slice(0, cut)),
        ...parse(wire.slice(cut)),
      ];
      expect(messages.map((m) => [m.id, m.data])).toEqual([
        ["1", '{"a":1}'],
        ["2", '{"b":2}'],
      ]);
    }
  });

  it("joins multi-line data and keeps the last id for later messages", () => {
    const parse = createSseParser();

    const messages = parse("id: 7\ndata: one\ndata: two\n\ndata:three\n\n");

    expect(messages).toEqual([
      { id: "7", event: undefined, data: "one\ntwo" },
      { id: "7", event: undefined, data: "three" },
    ]);
  });

  it("waits for the blank line before giving a message", () => {
    const parse = createSseParser();

    expect(parse("data: half")).toEqual([]);
    expect(parse("\n")).toEqual([]);
    expect(parse("\n")).toEqual([
      { id: undefined, event: undefined, data: "half" },
    ]);
  });
});
