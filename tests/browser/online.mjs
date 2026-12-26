// Tình huống của bản trực tuyến đã dựng vào dist/, do tests/test_pages.py chạy.

import assert from "node:assert/strict";

import { give, search } from "./scenarios.mjs";

export const PATIENCE = 30_000; // trình duyệt phải nạp cả Python lẫn kho tài liệu rồi mới mở được trang

/** Mở một trang. Câu trả lời không đi qua mạng nên phải chờ tên trang đổi mới biết là nó đã về. */
async function visit(page, address, title) {
  await page.visit(address);
  await page.until((title) => document.title.startsWith(title), title);
  await page.quiet();
}

/** Không có máy chủ nào mà vẫn tìm, thêm, xóa, gán nhãn và tải bảng nhãn về được. */
export async function everythingWorksWithoutAServer(open) {
  const page = await open("#/tim");
  const examples = await page.run(() => [...document.querySelectorAll(".example")].map((button) => button.innerText));
  assert.equal(examples.length, 5);
  for (const example of examples) {
    await visit(page, search(example), example);
    assert.ok(await page.text(".hit"), `${example} không có kết quả`);
  }

  await visit(page, "#/tai-lieu", "Tài liệu");
  await give(page, { "Sổ gieo mạ.txt": "Gieo mạ ngày mồng ba, đặt tên là zirconitoba." });
  await page.until(() => document.querySelector(".reports").innerText.includes("Đã thêm 1 tài liệu"));
  await visit(page, search("zirconitoba"), "zirconitoba");
  assert.match(await page.text(".hit"), /^Sổ gieo mạ/);

  await page.run(async () => {
    const send = (method, path, body) =>
      fetch(path, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    await send("POST", "/api/topics", [{ query: "zirconitoba" }]);
    const [{ id }] = await fetch("/api/topics/1/pool?annotator=An").then((reply) => reply.json());
    await send("PUT", "/api/topics/1/judgments", { doc_id: id, annotator: "An", grade: 2 });
  });
  await visit(page, "#/danh-gia", "Đánh giá");
  const saved = page.run(() => new Promise((resolve) => {
    HTMLAnchorElement.prototype.click = function () { resolve(this.download); }; // chặn trước khi tệp rơi xuống đĩa
  }));
  await page.click("a", "Tải bảng nhãn");
  assert.equal(await saved, "visearch-judgments.csv");

  await visit(page, "#/tai-lieu", "Tài liệu");
  await page.click(".rows button", "Xóa");
  await page.click("dialog button", "Xóa tài liệu");
  await page.until(() => document.querySelector(".reports").innerText === "Đã xóa “Sổ gieo mạ” khỏi kho.");
  await visit(page, search("zirconitoba"), "zirconitoba");
  assert.equal(await page.text(".hit"), null);
}
