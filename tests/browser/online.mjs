// Tình huống của bản trực tuyến đã dựng vào dist/, do tests/test_pages.py chạy.

import assert from "node:assert/strict";

import { give, search } from "./scenarios.mjs";

export const PATIENCE = 30_000; // trình duyệt phải nạp cả Python lẫn kho tài liệu rồi mới trả lời được

/** Mở một trang. Câu trả lời không đi qua mạng nên phải chờ tên trang đổi mới biết là nó đã về. */
async function visit(page, address, title) {
  await page.visit(address);
  await page.until((title) => document.title.startsWith(title), title);
  await page.quiet();
}

const says = (page, selector, text) =>
  page.until((selector, text) => document.querySelector(selector)?.innerText.includes(text), selector, text);

/** Gửi lại dãy yêu cầu mà bản cài đã trả lời; lần này người trả lời là Python và WebAssembly trong trình duyệt. */
export async function everyAnswerMatchesTheInstalledVersion(open) {
  const page = await open("#/tim");
  const { measured, asked } = await (await fetch(await page.run(() => new URL("expected.json", location).href))).json();
  for (const [method, target, headers, body, expected] of asked) {
    const [status, kind, text] = await page.run(async (method, target, headers, body) => {
      const content = method === "GET" ? undefined : Uint8Array.from(body, (letter) => letter.charCodeAt(0));
      const response = await fetch(target, { method, headers, body: content });
      const text = new TextDecoder("utf-8", { ignoreBOM: true }).decode(await response.arrayBuffer());
      return [response.status, response.headers.get("content-type") ?? "", text];
    }, method, target, headers, body);
    assert.deepEqual([target, status, kind, text.replaceAll(new RegExp(measured, "g"), "")], [target, ...expected]);
  }
}

/** Mở trang là gõ được ngay, và truy vấn ví dụ nào cũng ra kết quả. */
export async function theExamplesFindSomething(open) {
  const page = await open("#/tim");
  assert.equal(await page.run(() => document.querySelector("#q").placeholder), "Tìm trong 100.009 tài liệu");
  const examples = await page.run(() => [...document.querySelectorAll(".example")].map((button) => button.innerText));
  assert.equal(examples.length, 6);
  for (const example of examples) {
    await visit(page, search(example), example);
    assert.ok(await page.text(".hit"), `${example} không có kết quả`);
  }
  await page.until(() => document.querySelector(".strip").innerText === "");
}

/** Mẫu mở đầu bằng dấu * phải tải thêm một tệp chỉ mục. Mẫu khớp quá nhiều từ thì bị từ chối, kèm lời chỉ cách sửa. */
export async function patternsReachTheMiddleOfAWord(open) {
  const page = await open("#/tim");
  await visit(page, search("*egger"), "*egger");
  assert.match(await page.text(".variants"), /heidegger/);
  assert.ok(await page.text(".hit"));
  await page.visit(search("*a*"));
  await says(page, "[role=alert]", "“*a*” khớp quá nhiều từ. Hãy gõ thêm vài chữ.");
  page.errors.length = 0; // trình duyệt có thể ghi lại câu trả lời 400
}

/** Tệp và nhãn còn nguyên sau khi tải lại trang; thẻ mở sau không ghi đè lên thẻ mở trước; tải được bảng nhãn; xóa được. */
export async function whatTheUserAddsIsKept(open) {
  const asked = () => Boolean(globalThis.asked); // đã xin trình duyệt giữ kho lâu dài chưa
  const page = await open("#/tai-lieu", {
    setup: () => (navigator.storage.persist = async () => (globalThis.asked = true)),
  });
  await page.until(() => document.querySelector(".strip").innerText === "");
  assert.equal(await page.run(asked), false, "chưa có gì đáng giữ thì không hỏi");
  await give(page, { "Sổ gieo mạ.txt": "Gieo mạ ngày mồng ba, đặt tên là zirconitoba." });
  await says(page, ".reports", "Đã thêm 1 tài liệu");
  assert.equal(await page.run(asked), true);
  await page.run(async () => {
    const send = (method, path, body) =>
      fetch(path, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    await send("POST", "/api/topics", [{ query: "zirconitoba" }]);
    const topics = await fetch("/api/topics").then((response) => response.json());
    const { id } = topics.find(({ query }) => query === "zirconitoba");
    const [found] = await fetch(`/api/topics/${id}/pool?annotator=An`).then((response) => response.json());
    await send("PUT", `/api/topics/${id}/judgments`, { doc_id: found.id, annotator: "An", grade: 2 });
  });

  const other = await open("#/tai-lieu");
  await give(other, { "Sổ gặt lúa.txt": "Gặt lúa ngày rằm." });
  await says(other, "[role=alert]", "Kho đang mở ở một thẻ khác");

  await page.reload();
  await visit(page, search("zirconitoba"), "zirconitoba");
  assert.match(await page.text(".hit"), /^Sổ gieo mạ/);
  await visit(page, "#/danh-gia", "Đánh giá");
  const saved = page.run(() => new Promise((resolve) => {
    let content;
    const { createObjectURL } = URL;
    URL.createObjectURL = (blob) => {
      content = blob.text();
      return createObjectURL(blob);
    };
    HTMLAnchorElement.prototype.click = async function () { // chặn trước khi tệp rơi xuống đĩa
      resolve([this.download, await content]);
    };
  }));
  await page.click("a", "Tải bảng nhãn");
  const [name, content] = await saved;
  assert.equal(name, "visearch-judgments.csv");
  assert.match(content, /zirconitoba.*An,2/);

  await visit(page, "#/tai-lieu", "Tài liệu");
  await page.click(".rows button", "Xóa");
  await page.click("dialog button", "Xóa tài liệu");
  await says(page, ".reports", "Đã xóa “Sổ gieo mạ” khỏi kho.");
  await visit(page, search("zirconitoba"), "zirconitoba");
  assert.equal(await page.text(".hit"), null);
}

/** Một lượt tải bị máy chủ giữ lại thì người dùng không phải chờ theo nó. Hai bài này nằm trong hai tệp bị giữ của
 * test_pages.py: một tệp không có trả lời, một tệp chỉ có tiêu đề. */
export async function aStuckDownloadIsOvertaken(open) {
  const page = await open("#/tim");
  await page.until(() => document.querySelector(".strip").innerText === "");
  let shown = null;
  for (const id of [50001, 51001]) {
    const began = performance.now();
    await page.visit(`#/tai-lieu/${id}`);
    shown = await page.until((before) => {
      const now = document.querySelector("article")?.innerText;
      return now !== before && now;
    }, shown);
    const seconds = (performance.now() - began) / 1000;
    assert.ok(seconds < 5, `bài ${id} hiện ra sau ${seconds.toFixed(1)} giây`);
  }
}

/** Mất mạng giữa chừng thì nói rõ; có mạng lại thì tìm tiếp được mà không phải tải lại trang. */
export async function aLostConnectionIsExplained(open) {
  const page = await open("#/tim");
  await page.until(() => document.querySelector(".strip").innerText === "");
  await page.offline(true);
  await page.visit(search('"sông hồng" OR "núi ba vì"'));
  await says(page, "[role=alert]", "Hãy kiểm tra mạng rồi thử lại.");
  await page.offline(false);
  await page.click("button", "Thử lại");
  await page.until(() => document.querySelector(".hit"));
  page.errors.length = 0; // trình duyệt có ghi lại các lượt tải hỏng
}
