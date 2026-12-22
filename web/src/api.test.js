import { test } from "node:test";
import assert from "node:assert/strict";
import { readEvents } from "./api.js";

function stream(text) {
  const bytes = new TextEncoder().encode(text);
  return new ReadableStream({
    start(controller) {
      for (const byte of bytes) controller.enqueue(Uint8Array.of(byte));
      controller.close();
    },
  });
}
test("preserve split Unicode and CRLF event boundaries", async () => {
  let result = "";
  const events = stream(
    'event: delta\r\ndata: {"text":"₹800"}\r\n\r\nevent: done\ndata: {"id":1}\n\n',
  );
  const final = await readEvents(events, (_, data) => {
    result += data.text;
  });
  assert.equal(result, "₹800");
  assert.deepEqual(final, { id: 1 });
});
test("incomplete streams do not become answers", async () => {
  await assert.rejects(
    readEvents(stream(""), () => {}),
    /interrupted/,
  );
  await assert.rejects(
    readEvents(stream('event: failed\ndata: {"detail":"retry"}\n\n'), () => {}),
    /retry/,
  );
});
