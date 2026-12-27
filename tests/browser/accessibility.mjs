// Khả năng tiếp cận: axe-core soi từng màn hình theo WCAG 2.2 mức A, AA và các thông lệ tốt mà nó biết.
// tests/test_browser.py và tests/test_pages.py chạy tệp này khi biến môi trường VISEARCH_AXE chỉ tới axe.min.js. Chữ
// nằm trên nền chuyển màu thì axe-core không tự kết luận được độ tương phản, nên ca này không tính.

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { search } from "./scenarios.mjs";

export const PATIENCE = 30_000; // một lượt đi qua mọi màn hình

const AXE = readFileSync(process.env.VISEARCH_AXE, "utf8");
const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"];
const WIDE = '("lúa tốt" OR gió OR nắng OR mưa) AND NOT (cối OR xay) AND lúa~1';

/** Mở hết các phần đang khép, kể cả phần chỉ hiện ra khi phần chứa nó mở. */
const unfold = (page) =>
  page.run(() => {
    for (let shut; (shut = document.querySelector("details:not([open]) > summary")); ) shut.click();
  });

async function sign(page) {
  await page.click("#annotator");
  await page.type("Hà");
  await page.press("Enter");
  await page.until(() => document.querySelector(".pool li"));
}

/** Các màn hình phải soi: địa chỉ, rồi việc cần làm ở đó trước khi soi. */
const SCREENS = [
  ["#/danh-gia/1", (page) => page.until(() => document.querySelector("#annotator"))], // chưa ai xưng tên
  ["#/tim"],
  ["#/tim", (page) => page.click("button", "Ghép điều kiện")],
  ["#/tim", async (page) => {
    await page.type("huong dan");
    await page.until(() => document.querySelector(".names li"));
  }],
  [search("lúa"), unfold],
  [search("lúa"), (page) => page.click("button", "Tùy chọn")],
  [search("lúa", { page: "2" }), (page) => page.click(".wordmark")], // danh sách vừa tìm
  [search(WIDE), unfold],
  [search(WIDE), async (page) => {
    await unfold(page);
    await page.click(".switch button", "Sau khi tối ưu");
    await unfold(page);
  }],
  [search("l*a")],
  [search("nawng nhej")],
  [search("xyzzyq")],
  [search("lúa", { page: "99" })],
  [search("(lúa AND")],
  ["#/tai-lieu"],
  ["#/tai-lieu", (page) => page.click(".rows button", "Xóa")],
  ["#/tai-lieu", async (page) => {
    await page.offline(true);
    await page.click("nav a", "Quản trị");
    await page.until(() => document.querySelector("[role=alert]"));
  }],
  ["#/tai-lieu/1"],
  ["#/tai-lieu/1?q=thư"],
  ["#/tai-lieu/999999"],
  ["#/danh-gia/1", async (page) => {
    await sign(page);
    await page.click(".pool li button", "2");
    await page.quiet();
  }],
  ["#/danh-gia"],
  ["#/danh-gia/999999"],
  ["#/quan-tri"],
];

async function inspect(open, options, screens = SCREENS) {
  const found = [];
  const queue = screens.values();
  const lane = async () => {
    for (const [address, act] of queue) {
      const page = await open(address, { ...options, setup: `() => {${AXE}; ${options.setup ?? ""}}` });
      await act?.(page);
      await page.quiet();
      const faults = await page.run(async (tags) => {
        const { violations } = await axe.run(document, { runOnly: tags, resultTypes: ["violations"] });
        return violations.flatMap(({ id, help, nodes }) => nodes.map(({ target }) => `${id}, ${help}: ${target.join(" ")}`));
      }, TAGS);
      found.push(...faults.map((fault) => `${address}: ${fault}`));
      page.errors.length = 0; // ở các màn hình báo lỗi, trình duyệt có ghi lại lượt gọi hỏng
    }
  };
  await Promise.all([lane(), lane(), lane()]); // ba thẻ cùng lúc, mỗi thẻ xong thì lấy màn hình kế tiếp
  assert.deepEqual(found, []);
}

export const wideAndLight = (open) => inspect(open, {});
export const wideAndDark = (open) => inspect(open, { dark: true });
export const narrowAndLight = (open) => inspect(open, { width: 390 });
export const narrowAndDark = (open) => inspect(open, { width: 390, dark: true });

// Bản trực tuyến còn có trang chứa: những gì hiện ra khi giao diện chưa tải xong, rồi chân trang riêng của nó.
export const onlineAndLoading = (open) => inspect(open, { setup: "delete globalThis.Worker" }, [["#/tim"]]);
export const onlineAndReady = (open) => inspect(open, {}, [
  ["#/tim"],
  ["#/quan-tri", (page) => page.until(() => document.title.startsWith("Quản trị"))],
]);
