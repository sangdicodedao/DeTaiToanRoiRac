// Các tình huống chạy trong trình duyệt thật. Mỗi hàm được xuất là một kiểm thử, nhận hàm `open(địa chỉ, tùy
// chọn)` để mở ứng dụng trong một thẻ mới. Kho thử do tests/test_browser.py dựng: 9 tài liệu mẫu mang số hiệu 1
// đến 9, 45 bài ngắn về lúa, một bài dài có 6 chỗ khớp "cối xay" ở xa đầu bài, một bài có tên dài không dấu cách,
// và hai truy vấn đánh giá, truy vấn thứ hai có một dấu ngoặc kép lẻ.

import assert from "node:assert/strict";

export const PATIENCE = 8_000; // chờ một điều kiện trong trang, mili giây

const FAR = '"cối xay"';
export const search = (q, more = {}) => `#/tim?${new URLSearchParams({ q, ...more })}`;

const hash = (page) => page.run(() => location.hash);
const value = (page, selector) => page.run((selector) => document.querySelector(selector).value, selector);
/** Vị trí của một phần tử so với màn hình. */
const box = (page, selector) =>
  page.run((selector) => {
    const { left, right, top, bottom } = document.querySelector(selector).getBoundingClientRect();
    return { left, right, top, bottom, screen: innerHeight };
  }, selector);

/** Chọn tệp ở trang Tài liệu, hoặc thả tệp trượt ra ngoài khung; `files` là cặp tên tệp và nội dung. */
export const give = (page, files, way = "chọn") =>
  page.run((files, way) => {
    const dataTransfer = new DataTransfer();
    for (const [name, text] of Object.entries(files)) dataTransfer.items.add(new File([text], name));
    if (way === "thả") {
      return void document.body.dispatchEvent(new DragEvent("drop", { bubbles: true, cancelable: true, dataTransfer }));
    }
    const field = document.querySelector("input[type=file]");
    field.files = dataTransfer.files;
    field.dispatchEvent(new Event("change"));
  }, files, way);

/** Gõ thay toàn bộ chữ trong một ô rồi bấm Enter. */
async function submit(page, selector, text) {
  await page.run((selector) => document.querySelector(selector).select(), selector);
  await page.type(text);
  await page.press("Enter");
  await page.quiet();
}

/** Mở trang gán nhãn của một truy vấn, dưới tên một người chưa gán gì. */
async function judge(open, name, topic = 1) {
  const page = await open(`#/danh-gia/${topic}`);
  await page.click("#annotator");
  await page.type(name);
  await page.press("Enter");
  await page.until(() => document.querySelector(".pool li"));
  await page.quiet();
  return page;
}

// ---- nạp và xóa ----

/** Nạp xong khi người dùng đã sang trang khác thì không kéo họ về; lời báo vẫn chờ ở trang Tài liệu. */
export async function uploadDoesNotPullTheUserBack(open) {
  const page = await open("#/tai-lieu");
  const gate = await page.hold("POST");
  await give(page, { "Sổ gieo mạ.txt": "Gieo mạ ngày mồng ba.", "Hỏng.docx": "không phải tệp Word" });
  await page.click("nav a", "Tìm kiếm");
  await page.click("#q");
  await page.type("quy trình tát nước");
  await gate.release();
  await page.quiet();
  assert.equal(await hash(page), "#/tim");
  assert.equal(await value(page, "#q"), "quy trình tát nước");
  await page.click("nav a", "Tài liệu");
  const report = await page.until(() => document.querySelector(".reports")?.innerText);
  assert.match(report, /Đã thêm 1 tài liệu/);
  assert.match(report, /Hỏng\.docx/);
}

/** Tệp thả vào lúc đang nạp thì xếp hàng; trong lúc đó không xóa được tài liệu nào. */
export async function filesDroppedWhileLoadingAreQueued(open) {
  const page = await open("#/tai-lieu");
  const gate = await page.hold("POST");
  await give(page, { "Sổ bón phân.txt": "Bón phân ngày rằm." });
  await give(page, { "Sổ gặt hái.txt": "Gặt hái cuối vụ." }, "thả");
  await page.until(() => document.querySelector(".drop strong").innerText.startsWith("Đang nạp 1 trên 2 tệp"));
  await page.click(".rows button", "Xóa");
  assert.equal(await page.run(() => document.querySelector("dialog").open), false);
  await gate.release();
  await page.until(() => document.querySelector(".reports").innerText.includes("Đã thêm 2 tài liệu"));
}

/** Máy chủ nhận 50 tệp mỗi lượt: chọn nhiều hơn thì tự chia ra, có báo tiến độ. */
export async function manyFilesGoInBatches(open) {
  const page = await open("#/tai-lieu");
  const gate = await page.hold("POST");
  await give(page, Object.fromEntries(Array.from({ length: 51 }, (_, i) => [`Vé chợ ${i}.txt`, `Chợ phiên thứ ${i}.`])));
  await page.until(() => document.querySelector(".drop strong").innerText.startsWith("Đang nạp 50 trên 51 tệp"));
  await gate.release();
  await page.until(() => document.querySelector(".reports").innerText.includes("Đã thêm 51 tài liệu"));
}

/** Rớt mạng sau lượt đầu: 50 tệp đã tới nơi vẫn được tính, và trang nói rõ còn bao nhiêu tệp chưa nạp. */
export async function aLostConnectionCountsTheFilesLeft(open) {
  const page = await open("#/tai-lieu");
  const first = await page.hold("POST");
  await give(page, Object.fromEntries(Array.from({ length: 53 }, (_, i) => [`Vé đò ${i}.txt`, `Chuyến đò thứ ${i}.`])));
  await first.caught;
  first.release();
  const second = await page.hold("POST");
  await second.caught;
  await page.offline(true);
  await second.release();
  assert.match(await page.until(() => document.querySelector("[role=alert]")?.innerText), /Còn 3 tệp chưa nạp/);
  assert.match(await page.text(".reports"), /Đã thêm 50 tài liệu/);
  page.errors.length = 0; // trình duyệt có ghi lại lượt gọi hỏng
}

/** Xóa một tài liệu: hộp hỏi lại nêu đúng tên, lúc chờ thì ghi là đang xóa, xong thì báo cho tới khi lật trang. */
export async function deletingIsReportedUntilThePageTurns(open) {
  const page = await open("#/tai-lieu");
  await give(page, { "Phiếu nháp.txt": "Phiếu này để xóa." });
  await page.until(() => document.querySelector("li.fresh"));
  await page.quiet();
  const gate = await page.hold("DELETE");
  await page.click("li.fresh button");
  const asked = () => document.getElementById(document.querySelector("dialog").getAttribute("aria-describedby")).innerText;
  assert.match(await page.run(asked), /^“Phiếu nháp” sẽ bị bỏ khỏi kho/);
  await page.click("dialog button", "Xóa tài liệu");
  await page.until(() => document.querySelector(".drop strong").innerText === "Đang xóa…");
  await gate.release();
  await page.until(() => document.querySelector(".reports").innerText === "Đã xóa “Phiếu nháp” khỏi kho.");
  await page.quiet();
  await page.click(".pager button", "Trang sau");
  await page.quiet();
  assert.equal(await page.text(".reports"), "");
}

// ---- chuyển trang ----

/** Cú bấm rơi đúng lúc trang đang chuyển cảnh vẫn có tác dụng. */
export async function clicksDuringTransitionsLand(open) {
  const page = await open("#/tim");
  const jump = (to) => page.run((to) => void (location.hash = to), to);

  await jump("#/tai-lieu");
  await page.until(() => document.querySelector(".drop"));
  await page.click("nav a", "Đánh giá");
  await page.quiet();
  assert.equal(await hash(page), "#/danh-gia", "thẻ ở đầu trang");

  await jump("#/tai-lieu");
  await page.click("#filter");
  assert.equal(await page.run(() => document.activeElement.id), "filter", "ô lọc");
  await page.quiet();

  await page.click(".pager button", "Trang sau");
  await page.until(() => document.querySelector(".pager span").innerText === "Trang 2");
  await page.click(".pager button", "Trang sau");
  await page.quiet();
  assert.equal(await hash(page), "#/tai-lieu?trang=3", "nút Trang sau");

  await jump(search("lúa"));
  await page.click(".hit h2 a");
  await page.quiet();
  assert.match(await hash(page), /^#\/tai-lieu\/\d+/, "tên bài trong kết quả");
}

/** Lùi rồi Tiến: ô tìm luôn ghi đúng truy vấn của kết quả đang hiện. */
export async function backThenForwardKeepsTheBoxInStep(open) {
  const page = await open("#/tim");
  await submit(page, "#q", "lúa");
  await submit(page, "#q", "gió");
  await page.run(() => history.back());
  await page.quiet();
  assert.equal(await value(page, "#q"), "lúa");
  await page.run(() => history.forward());
  await page.quiet();
  assert.equal(await value(page, "#q"), "gió");
}

/** Xem kết quả xong, bấm "Tìm kiếm" hay tên ứng dụng để tìm câu khác: gõ được ngay, không phải bấm vào ô. */
export async function aNewSearchIsReadyToType(open) {
  const page = await open("#/tim");
  for (const [selector, text] of [["nav a", "Tìm kiếm"], [".wordmark", "ViSearch"]]) {
    await submit(page, "#q", "lúa");
    await page.click(selector, text);
    await page.quiet();
    assert.deepEqual(await page.run(() => [document.activeElement.id, location.hash]), ["q", "#/tim"], text);
    assert.equal(await value(page, "#q"), "", text);
  }
}

/** Đọc xong một bài, "Về kết quả" trả về đúng trang, đúng công thức, đúng chỗ, và đúng bài vừa đọc. */
export async function goingBackToResultsKeepsThePlace(open) {
  const results = search("lúa", { model: "tfidf", page: "3" });
  const page = await open(results);
  const opened = ".hit:nth-child(6) h2 a";
  await page.place(opened);
  await page.quiet();
  const before = await page.run((opened) => [scrollY, document.querySelector(opened).hash], opened);
  assert.ok(before[0] > 0);
  await page.click(opened);
  await page.quiet();
  await page.click("a", "Về kết quả");
  await page.quiet();
  assert.equal(await hash(page), results);
  assert.deepEqual(await page.run(() => [scrollY, document.activeElement.hash]), before);
}

/** Lật trang bằng bàn phím: xem từ đầu trang mới, và phím Tab đi tiếp từ đó. Đang lọc thì ở yên trong ô lọc. */
export async function turningThePageMovesTheFocus(open) {
  const page = await open(search("lúa"));
  for (const start of [search("lúa"), "#/tai-lieu"]) {
    await page.visit(start);
    await page.run(() => [...document.querySelectorAll(".pager button")].at(-1).focus());
    await page.press("Enter");
    await page.quiet();
    assert.equal(await page.text(".pager span"), "Trang 2");
    assert.deepEqual(await page.run(() => [scrollY, document.activeElement.tagName]), [0, "MAIN"], start);
  }
  await page.click("#filter");
  await submit(page, "#filter", "ruộng lúa");
  assert.equal(await page.run(() => document.activeElement.id), "filter");
}

/** Chờ lâu thì trình đọc màn hình nghe "Đang tải"; trang hiện ra rồi thì lời ấy phải mất, vì không còn đúng nữa. */
export async function theWaitIsAnnouncedOnlyWhileItLasts(open) {
  const page = await open("#/tim");
  const gate = await page.hold("GET", "/api/stats");
  await page.click("nav a", "Quản trị");
  await page.until(() => document.querySelector("[role=status]").innerText === "Đang tải");
  await gate.release();
  await page.until(() => document.querySelector("h1").innerText === "Quản trị");
  await page.quiet();
  assert.equal(await page.text("[role=status]"), "");
}

/** Bấm đúp "Trang sau" khi máy chủ trả lời chậm: trang mới vẫn mở từ đầu. */
export async function doubleClickOpensThePageAtItsTop(open) {
  const page = await open(search("lúa"));
  const gate = await page.hold("GET", "page=2");
  await page.click(".pager button", "Trang sau");
  await gate.caught;
  await page.click(".pager button", "Trang sau");
  await gate.release();
  await page.until(() => document.querySelector(".pager span").innerText === "Trang 2");
  await page.quiet();
  assert.equal(await page.run(() => scrollY), 0);
}

/** Ô lọc luôn ghi đúng bộ lọc của danh sách đang hiện, và dòng dưới tiêu đề nói có bao nhiêu tài liệu khớp. */
export async function theFilterFollowsTheAddress(open) {
  const page = await open("#/tai-lieu");
  await submit(page, "#filter", "ruộng lúa");
  assert.equal(await page.text("h1 + p"), "45 tài liệu có tên chứa “ruộng lúa”");
  await page.run(() => history.back());
  await page.quiet();
  assert.equal(await value(page, "#filter"), "");
}

/** Trình duyệt báo hộp hỏi lại đã đóng ở khung hình kế tiếp, có khi trang đã đổi rồi: không được lỗi. */
export async function theDialogMayCloseAfterThePageChanged(open) {
  const page = await open("#/tai-lieu");
  await page.run(async () => {
    const dialog = document.querySelector("dialog");
    location.hash = "#/quan-tri";
    while (dialog.isConnected) await new Promise(requestAnimationFrame);
    dialog.dispatchEvent(new Event("close"));
  });
}

/** Số trang quá lớn, như khi gõ tay vào địa chỉ: nói rõ và có lối về trang đầu. */
export async function aPageBeyondTheEndLeadsBack(open) {
  const page = await open("#/tim");
  for (const address of [search("lúa", { page: "99" }), "#/tai-lieu?trang=999"]) {
    await page.visit(address);
    await page.click("button", "Về trang đầu");
    await page.quiet();
    assert.equal(await page.text(".pager span"), "Trang 1");
  }
}

/** Mất kết nối rồi có lại: nút "Thử lại" và chính thẻ đang mở đều tải lại được trang. */
export async function aFailedPageCanBeRetried(open) {
  const page = await open("#/tim");
  for (const [selector, text] of [["button", "Thử lại"], ["nav a", "Tài liệu"]]) {
    await page.visit("#/tim");
    await page.offline(true);
    await page.click("nav a", "Tài liệu");
    await page.until(() => document.querySelector("[role=alert]"));
    await page.offline(false);
    await page.click(selector, text);
    await page.until(() => document.querySelector(".rows li"));
  }
  page.errors.length = 0; // trình duyệt có ghi lại các lượt gọi hỏng ở trên
}

/** Trang không mở được vẫn có đúng một tiêu đề, để người dùng trình đọc màn hình biết mình đang ở đâu. */
export async function aPageThatFailsStillHasAHeading(open) {
  const page = await open("#/tim");
  const pages = {
    [search("(lúa AND")]: "Chưa tìm được",
    "#/tai-lieu/999999": "Không mở được tài liệu",
    "#/danh-gia/999999": "Không mở được truy vấn",
  };
  for (const [address, heading] of Object.entries(pages)) {
    await page.visit(address);
    assert.ok(await page.text("[role=alert]"), address);
    assert.deepEqual(await page.run(() => [...document.querySelectorAll("h1")].map((one) => one.innerText)), [heading]);
  }
  page.errors.length = 0; // trình duyệt có ghi lại các lượt gọi bị từ chối
}

// ---- đọc tài liệu ----

/** Mở bài ở thẻ mới: dừng đúng chỗ khớp đầu tiên dù nó ở xa. Tải lại thì vẫn ở chỗ khớp đang xem. */
export async function aNewTabStopsAtTheFirstMatch(open) {
  const results = await open(search(FAR));
  const address = await results.run(() => document.querySelector(".hit h2 a").hash);
  const current = () => [...document.querySelectorAll("mark")].findIndex((mark) => mark.classList.contains("current"));
  const seen = async (page, index) => {
    const { top, bottom, screen } = await box(page, "mark.current");
    assert.ok(top > 60 && bottom < screen, `chỗ khớp nằm ở ${top} trên màn hình cao ${screen}`);
    assert.equal(await page.run(current), index);
    assert.equal(await page.text(".steps span"), `Chỗ khớp ${index + 1} trên 6`);
    assert.equal(await page.text(".scrolled .reminder"), "Nhật ký đồng áng", "thanh nút nhắc đang đọc bài nào");
  };
  await seen(await open(address, { calm: true }), 0);
  const page = await open(address);
  await seen(page, 0);
  await page.click("button", "Sau");
  await page.quiet();
  await seen(page, 1);
  await page.reload();
  await seen(page, 1);
}

/** Dòng ngắn đứng đầu một khối là tiêu đề mục; khối chỉ có một dòng, hay mở đầu bằng một câu, thì là đoạn văn. */
export async function theFullTextIsSetInSections(open) {
  const page = await open("#/tai-lieu");
  const text = "Chuẩn bị đất\nCày ải trước Tết.\nBừa kỹ hai lượt.\n\n\nGieo hạt\nNgâm hạt một đêm.\n\nHết phần một\n\nNhớ ba điều:\nđủ nước, đủ phân.";
  await give(page, { "Sổ tay cấy.txt": text });
  await page.until(() => document.querySelector("li.fresh"));
  await page.visit(await page.run(() => `${document.querySelector("li.fresh a").hash}?q=${encodeURIComponent('"kỹ hai lượt"')}`));
  const blocks = await page.run(() => [...document.querySelector(".full-text").children].map((one) => [one.localName, one.textContent]));
  assert.deepEqual(blocks, [
    ["h2", "Chuẩn bị đất"],
    ["p", "Cày ải trước Tết.\nBừa kỹ hai lượt."],
    ["h2", "Gieo hạt"],
    ["p", "Ngâm hạt một đêm."],
    ["p", "Hết phần một"],
    ["p", "Nhớ ba điều:\nđủ nước, đủ phân."],
  ]);
  assert.equal(await page.text("mark"), "kỹ hai lượt");
}

// ---- tìm kiếm ----

/** Đang gõ thì hiện các tài liệu có tên như vậy: chọn bằng phím hay bằng chuột đều mở thẳng tài liệu đó. */
export async function typingOffersTitles(open) {
  const page = await open("#/tim");
  const names = () => [...document.querySelectorAll(".names li")].map((one) => one.innerText);
  const expected = ["Hướng dẫn viết truy vấn", "Hướng dẫn an toàn phòng máy"];
  const offered = async () => {
    await page.type("huong dan");
    await page.until(() => document.querySelector(".names li"));
    assert.deepEqual(await page.run(names), expected);
  };
  await offered();
  await page.press("Escape");
  assert.deepEqual(await page.run(names), []);
  await page.press("Enter");
  await page.until(() => document.querySelector(".hit"));
  assert.equal(await hash(page), "#/tim?q=huong+dan", "không chọn dòng nào thì tìm đúng chữ đã gõ");

  await page.click("nav a", "Tìm kiếm");
  await page.quiet();
  await offered();
  for (const key of ["ArrowDown", "ArrowDown", "ArrowDown", "ArrowUp"]) await page.press(key); // qua hết danh sách thì về ô nhập
  assert.equal(await page.text(".names li[aria-selected=true]"), expected[1]);
  await page.press("Enter");
  await page.until(() => document.querySelector(".full-text"));
  assert.equal(await page.text("h1"), expected[1]);
  await page.quiet();

  await page.click("nav a", "Tìm kiếm");
  await page.quiet();
  await offered();
  await page.click(".names li", expected[0]);
  await page.until(() => document.querySelector(".full-text"));
  assert.equal(await page.text("h1"), expected[0]);
  assert.match(await hash(page), /\?q=huong\+dan$/, "các chỗ khớp trong bài vẫn được tô sáng");
}

/** Ba ô điều kiện được viết thành truy vấn ngay trong ô tìm, người dùng không cần biết AND, OR, NOT. */
export async function conditionsBecomeAQuery(open) {
  const page = await open("#/tim");
  await page.click("button", "Ghép điều kiện");
  const fields = [["Phải có", " lúa,  gió nhẹ ,"], ["Có ít nhất một", 'thửa, "nắng"'], ["Không được có", "cối xay, or, ?"]];
  for (const [label, text] of fields) {
    await page.click(".panel label", label);
    await page.type(text);
  }
  assert.equal(await value(page, "#q"), 'lúa AND "gió nhẹ" AND (thửa OR nắng) AND NOT "cối xay" AND NOT or');
  await page.press("Enter");
  await page.until(() => document.querySelector(".hit"));
  assert.match(await page.text(".results h1"), /^44 tài liệu khớp/);
  const written = () => page.run(() => [...document.querySelectorAll(".panel input")].map((one) => one.value));
  assert.deepEqual(await written(), fields.map(([, text]) => text), "tìm xong vẫn còn đó để sửa tiếp");
  await submit(page, "#q", "gió");
  assert.deepEqual(await written(), ["", "", ""], "ô tìm đã sang câu khác thì ba ô không giữ câu cũ");
  assert.equal(await value(page, "#q"), "gió");
}

/** Những truy vấn vừa tìm có kết quả được nhắc lại ở trang đầu, mới nhất trước, cho tới khi người dùng xóa đi. */
export async function recentSearchesAreOffered(open) {
  const page = await open("#/tim");
  assert.equal(await page.text(".recent"), null);
  for (const query of ["lúa", "gió", "không từ nào như thế xyz", "lúa"]) await page.visit(search(query));
  await page.visit(search("zyzyzy"));
  await page.visit("#/tim");
  await page.reload();
  const offered = () => [...document.querySelectorAll(".recent a")].map((one) => one.innerText);
  assert.deepEqual((await page.run(offered)).filter((query) => query.length < 5), ["lúa", "gió"]);
  assert.ok(!(await page.run(offered)).includes("zyzyzy"), "không có kết quả thì không nhắc lại");
  await page.click(".recent a", "gió");
  await page.until(() => document.querySelector(".hit"));
  assert.equal(await value(page, "#q"), "gió");
  await page.visit("#/tim");
  await page.click("button", "Xóa danh sách này");
  await page.reload();
  assert.equal(await page.text(".recent"), null);
}

/** Ví dụ nào ở trang đầu cũng có kết quả, và kết quả đều nằm trong bộ tài liệu mẫu. */
export async function everyExampleFindsASample(open) {
  const page = await open("#/tim", { calm: true });
  const examples = await page.run(() => [...document.querySelectorAll(".example")].map((button) => button.innerText));
  assert.equal(examples.length, 6);
  for (const example of examples) {
    await page.run(() => void (location.hash = "#/tim"));
    await page.click(".example", example);
    await page.quiet();
    const found = await page.run(() => [...document.querySelectorAll(".hit h2 a")].map((a) => parseInt(a.hash.split("/")[2])));
    assert.ok(found.length > 0, `${example} không có kết quả`);
    assert.ok(found.every((id) => id <= 9), `${example} tìm ra ${found}`);
  }
}

/** Câu giải thích WAND: phần trăm là số tài liệu được chấm trên số tài liệu có từ, không phải trên số mục. */
export async function theWorkloadAddsUp(open) {
  const page = await open(search("lúa gió"));
  const { scored, matched, postings } = await page.run(() => fetch("/api/search?q=lúa gió").then((reply) => reply.json()));
  assert.ok(matched < postings);
  const said = await page.text(".work");
  assert.match(said, new RegExp(`Mục trong chỉ mục\\s+${postings}\\s+Tài liệu có ít nhất một từ\\s+${matched}\\s+Tài liệu phải chấm trọn điểm\\s+${scored}\\s`));
  const share = (scored / matched) * 100;
  assert.ok(said.includes(share < 100 ? `${share.toFixed(1).replace(".", ",")}%` : "phải chấm hết"), said);
}

/** Truy vấn chỉ có vế NOT: không bài nào có điểm nên phải nói rõ đang xếp theo thứ tự nào. */
export async function aQueryWithOnlyNotExplainsItsOrder(open) {
  const page = await open(search("NOT lúa"));
  assert.match(await page.text(".results"), /không có từ nào để tính điểm, nên bài thêm vào kho trước đứng trước/);
  const found = await page.run(() => [...document.querySelectorAll(".hit h2 a")].map((a) => parseInt(a.hash.split("/")[2])));
  assert.deepEqual(found, found.toSorted((a, b) => a - b));
}

/** Mở "vì sao?" thì dòng vừa bấm đứng yên dưới con trỏ. Từ viết gần giống có số đếm lẻ thì phải giải thích. */
export async function theReasonsOpenUnderThePointer(open) {
  const page = await open(search("kiễm~1"));
  const before = await box(page, ".why summary");
  await page.click(".why summary");
  await page.quiet();
  assert.deepEqual(await box(page, ".why summary"), before);
  assert.match(await page.text(".why"), /Từ viết gần giống chỉ được tính một phần/);
}

/** Cây của một truy vấn dài tự co lại, nút gốc luôn nằm trong khung. */
export async function aWideTreeKeepsItsRootInSight(open) {
  const page = await open(search("toán OR học OR tin OR lịch OR sử OR địa OR văn OR hóa OR lý OR sinh OR nhạc OR họa OR múa OR hát"));
  const [root, frame] = [await box(page, ".tree .node"), await box(page, ".tree")];
  assert.ok(root.left >= frame.left && root.right <= frame.right, `gốc ở ${root.left}, khung hết ở ${frame.right}`);
}

/** Cây không vừa màn hình hẹp thì cuộn được cả bằng bàn phím; vừa rồi thì phím Tab không phải dừng thêm lần nào. */
export async function aWideTreeScrollsFromTheKeyboard(open) {
  const wide = '("lúa tốt" OR gió OR nắng OR mưa) AND NOT (cối OR xay) AND lúa~1';
  const page = await open(search(wide), { width: 390 });
  const stop = () => {
    const { scrollWidth, clientWidth, tabIndex } = document.querySelector(".tree");
    return [scrollWidth > clientWidth, tabIndex];
  };
  for (const [query, expected] of [[wide, [true, 0]], ["lúa AND gió", [false, -1]]]) {
    await page.visit(search(query));
    if (!(await page.run(() => document.querySelector(".fold").open))) await page.click(".fold summary");
    await page.quiet();
    assert.deepEqual(await page.run(stop), expected, query);
  }
}

/** Truy vấn viết sai: bôi đen đúng ký tự sai, kể cả khi đứng sau một ký tự dài hai đơn vị. */
export async function theMistakeIsSelected(open) {
  const page = await open(search("😀 lúa AND (mùa"));
  const selected = () => {
    const { value, selectionStart, selectionEnd } = document.querySelector("#q");
    return value.slice(selectionStart, selectionEnd);
  };
  assert.equal(await page.run(selected), "(");
  page.errors.length = 0; // trình duyệt ghi lại câu trả lời 400
}

/** Mẫu có dấu * thì kể ra những từ đã tìm và tô sáng đúng các từ ấy trong bài. */
export async function aPatternShowsTheWordsItFound(open) {
  const page = await open(search('"phòng đ*"'));
  assert.match(await page.text(".work"), /Đã tìm những từ này\s+đ\*\s+(\S+, )*đọc/);
  const marks = await page.run(() => [...document.querySelectorAll(".snippet mark")].map((one) => one.innerText.toLowerCase()));
  assert.ok(marks.length > 0);
  assert.ok(marks.every((text) => text.startsWith("phòng đ")), marks.join(", "));
}

// ---- đánh giá ----

/** Mở trang Đánh giá là thấy ngay chỗ bắt đầu gán nhãn và phần Kết quả, danh sách truy vấn dài đứng sau. */
export async function theEvaluationPageStartsWithWhatMatters(open) {
  const page = await open("#/danh-gia");
  const headings = await page.run(() => [...document.querySelectorAll("main h2")].map((one) => one.textContent.split(",")[0]));
  assert.deepEqual(headings.slice(0, 3), ["Gán nhãn", "Kết quả", "Truy vấn"]);
  await page.click("#annotator");
  await page.type("An");
  await page.click("button", "Bắt đầu gán nhãn");
  await page.until(() => document.querySelector(".pool li"));
  assert.equal(await hash(page), "#/danh-gia/1");
}

/** Bỏ dở một truy vấn: trang Đánh giá nói còn thiếu mấy tài liệu, lần sau mở lại đúng truy vấn đó cho tới khi gán đủ. */
export async function aHalfJudgedTopicIsNotForgotten(open) {
  const page = await judge(open, "Dũng");
  const topics = await page.run(() => fetch("/api/topics").then((answer) => answer.json()).then((all) => all.length));
  const docs = await page.run(() => document.querySelectorAll(".pool li").length);
  const left = () => page.text(".sheet .quiet");
  await page.click(".pool li:first-child button", "1");
  assert.match(await page.text(".pool + p"), new RegExp(`^Còn ${docs - 1} tài liệu chưa gán`));
  await page.quiet();
  await page.visit("#/danh-gia");
  assert.equal(await left(), `Còn ${topics} truy vấn Dũng chưa gán xong.`);
  assert.match(await page.text(".rows .facts"), new RegExp(`Dũng: 1 nhãn, còn thiếu ${docs - 1}`));
  await page.click("button", "Bắt đầu gán nhãn");
  await page.until(() => document.querySelector(".pool li"));
  assert.equal(await hash(page), "#/danh-gia/1");
  await page.run(() => document.querySelectorAll(".pool li button:first-child").forEach((button) => button.click()));
  await page.until(() => document.querySelector(".pool + p").innerText === "Đã gán đủ.");
  await page.quiet();
  await page.visit("#/danh-gia");
  assert.equal(await left(), `Còn ${topics - 1} truy vấn Dũng chưa gán xong.`);
  assert.doesNotMatch(await page.text(".rows .facts"), /Dũng: \d+ nhãn, còn thiếu/);
}

/** Hai cặp chia nhau danh sách: ai bắt đầu từ giữa thì buổi sau gán tiếp từ chỗ ấy, không bị đưa về đầu. */
export async function judgingGoesOnFromWhereItStopped(open) {
  const page = await judge(open, "Giang", 2);
  await page.run(() => document.querySelectorAll(".pool li button:first-child").forEach((button) => button.click()));
  await page.until(() => document.querySelector(".pool + p").innerText === "Đã gán đủ.");
  await page.quiet();
  await page.visit("#/danh-gia");
  await page.click("button", "Bắt đầu gán nhãn");
  await page.until(() => document.querySelector(".pool li"));
  assert.equal(await hash(page), "#/danh-gia/3");
}

/** Truy vấn đang soạn còn nguyên khi qua trang khác; thêm xong thì báo kết quả và bàn phím ở yên. */
export async function draftedTopicsAreKeptAndCounted(open) {
  const page = await open("#/danh-gia");
  await page.click(".add-topics button");
  assert.equal(await page.run(() => document.activeElement.id), "draft", "ô trống thì đưa con trỏ vào ô");
  await page.type("tát nước\nlúa");
  await page.click("nav a", "Tìm kiếm");
  await page.until(() => document.querySelector("#q"));
  await page.click("nav a", "Đánh giá");
  await page.until(() => document.querySelector("#draft")?.value === "tát nước\nlúa");
  await page.quiet();
  const add = ".add-topics button";
  await page.run((add) => document.querySelector(add).focus(), add);
  await page.press("Enter");
  await page.until(() => document.querySelector(".add-topics").innerText.includes("Đã thêm 1 truy vấn, 1 truy vấn đã có sẵn."));
  await page.quiet();
  assert.equal(await page.run((add) => document.activeElement === document.querySelector(add), add), true);
  await page.click("#draft");
  await page.type(`gieo mạ\n${"dài ".repeat(200)}`);
  await page.click(add);
  await page.until(() => document.querySelector("[role=alert]")?.innerText.includes("Dòng 2 dài quá 500 ký tự."));
}

/** Đổi ý liên tiếp: lượt sau chờ lượt trước nên máy chủ giữ đúng nhãn bấm sau cùng. */
export async function labelsReachTheServerInOrder(open) {
  const page = await judge(open, "Bình");
  const gate = await page.hold("PUT");
  await page.click(".pool li:last-child button", "1");
  await page.click(".pool li:last-child button", "2");
  await page.until(() => document.querySelector(".pool li:last-child [aria-pressed=true]").innerText.startsWith("2"));
  await gate.caught;
  await page.run(() => new Promise((resolve) => setTimeout(resolve, 100))); // lượt sau mà không chờ thì tới lúc này
  await gate.release();
  await page.quiet();
  await page.reload();
  assert.match(await page.text(".judging-progress span"), /^Bình đã gán 1 trên/);
  assert.match(await page.text(".pool [aria-pressed=true]"), /^2/);
}

/** Máy chủ không nhận nhãn: nhãn trở về như cũ và lời báo nằm trong màn hình, dù đang ở cuối danh sách. */
export async function aLostLabelIsReportedOnScreen(open) {
  const page = await judge(open, "Chi");
  await page.offline(true);
  await page.click(".pool li:last-child button", "2");
  await page.until(() => document.querySelector("[role=alert]"));
  await page.quiet();
  const { top, bottom, screen } = await box(page, "[role=alert]");
  assert.ok(top >= 0 && bottom <= screen, `lời báo nằm ở ${top}`);
  assert.equal(await page.run(() => document.querySelector(".pool [aria-pressed=true]")), null);
  page.errors.length = 0; // trình duyệt có ghi lại lượt gọi hỏng
}

/** Truy vấn có dấu ngoặc kép lẻ: từ trang gán nhãn vẫn mở được toàn văn. */
export async function aLoneQuoteStillOpensTheDocument(open) {
  const page = await judge(open, "Hà", 2);
  await page.visit(await page.run(() => document.querySelector(".pool h2 a").hash));
  assert.match(await page.text(".full-text"), /lúa/i);
}

// ---- mọi màn hình, mọi kiểu máy ----

/** Những điều chỉ máy chủ mới biết đều được nói ra: chờ bao lâu, tệp nào phải đổi bảng mã, điểm nào chưa đáng tin. */
export async function whatTheServerReportsIsShown(open) {
  const setup = () => {
    const edits = {
      "GET /api/search": (found) => ({ ...found, total_millis: 360, millis: 1.2 }),
      "POST /api/documents": (files) => files.map((file) => ({ ...file, note: "Đã đổi từ bảng mã cũ sang Unicode." })),
      "GET /api/evaluation": (report) => ({
        ...report, n_topics: 1, systems: [{ system: "Lucene", precision: 0, map: 0, ndcg: 0, judged_ratio: 1, missing: 2 }],
      }),
      "GET /api/stats": ({ index, timing, ...rest }) => ({
        ...rest,
        index: { ...index, segments: [{ n_docs: index.n_docs + 3 }] },
        timing: {
          ...timing, median: 360, index_median: 1.2, count: 4,
          buckets: [
            { from: 100, to: 200, count: 0 }, { from: 200, to: 500, count: 3 }, { from: 500, to: 1000, count: 0 },
            { from: 1000, to: 2000, count: 1 }, { from: 2000, to: null, count: 0 },
          ],
        },
      }),
    };
    const real = window.fetch;
    window.fetch = async (path, options) => {
      const reply = await real(path, options);
      const edit = edits[`${options.method ?? "GET"} ${path.split("?")[0]}`];
      return edit ? Response.json(edit(await reply.json())) : reply;
    };
  };
  const page = await open(search("lúa"), { setup });
  const reads = async (address, ...patterns) => {
    await page.visit(address);
    const text = await page.text("main");
    for (const pattern of patterns) assert.match(text, pattern);
  };
  await reads(search("lúa"), /trả lời trong 360 ms/, /Riêng tra chỉ mục mất 1,2 ms/);
  await reads("#/quan-tri", /Trung vị 360 ms/, /tra chỉ mục có trung vị 1,2 ms/, /3 tài liệu đã xóa, đang chờ dọn/);
  const spread = await page.run(() => [...document.querySelectorAll(".lined li")].map((row) => row.innerText.split(/\s*\n\s*/)));
  assert.deepEqual(spread, [["200 đến 500 ms", "75,0%"], ["0,5 đến 1 giây", "0,0%"], ["1 đến 2 giây", "25,0%"]]);
  await reads("#/danh-gia", /Lucene\s+Thiếu kết quả của 2 truy vấn/);
  await page.visit("#/tai-lieu");
  await give(page, { "Lịch tưới.txt": "Tưới ruộng sáng sớm." });
  await page.until(() => document.querySelector(".reports").innerText.includes("Lịch tưới.txt Đã đổi từ bảng mã cũ"));
}

const fits = (selector) => {
  const { scrollWidth, clientWidth } = document.querySelector(selector);
  return scrollWidth <= clientWidth;
};

/** Điện thoại không hiện thanh cuộn, nên năm cột của bảng kết quả phải nằm gọn trong màn hình, kể cả máy nhỏ nhất. */
export async function theResultTableFitsAPhone(open) {
  const setup = () => {
    const names = ["ViSearch BM25", "ViSearch BM25, không cộng điểm tên bài", "ViSearch TF-IDF", "Lucene BM25"];
    const systems = names.map((system) => ({ system, precision: 0.8, map: 0.332, ndcg: 0.735, judged_ratio: 1, missing: 0 }));
    const real = window.fetch;
    window.fetch = async (path, options) => {
      const reply = await real(path, options);
      return path.startsWith("/api/evaluation") ? Response.json({ ...(await reply.json()), n_topics: 1, systems }) : reply;
    };
  };
  const bar = 15; // thanh cuộn dọc của trình duyệt trên máy tính, điện thoại không có
  for (const width of [320, 390]) {
    const page = await open("#/danh-gia", { width: width + bar, setup });
    assert.equal(await page.run(() => document.querySelectorAll(".scroll tbody tr").length), 4);
    assert.ok(await page.run(fits, ".scroll"), `bảng kết quả ở ${width} px`);
  }
}

/** Tên tài liệu dài không dấu cách không làm danh sách, trang đọc hay hộp hỏi lại tràn ngang. */
export async function longNamesStayInside(open) {
  const name = "BAO_CAO_TONG_KET_NAM_HOC_2025_2026_PHONG_DAO_TAO_VA_CONG_TAC_SINH_VIEN";
  for (const width of [320, 1280]) {
    const page = await open(`#/tai-lieu?ten=${name}`, { width });
    assert.ok(await page.run(fits, "html"), `danh sách ở ${width} px`);
    const address = await page.run(() => document.querySelector(".rows a").hash);
    await page.click(".rows button", "Xóa");
    await page.quiet();
    assert.ok(await page.run(fits, "dialog"), `hộp hỏi lại ở ${width} px`);
    await page.press("Escape");
    await page.visit(`${address}?q=lúa`);
    assert.ok(await page.run(fits, "html"), `trang đọc ở ${width} px`);
  }
}

/** Đang ở đâu thì thấy viền ở đó: vùng chọn tệp khi đi tới bằng phím Tab, tài liệu vừa bấm chuột chọn để gán. */
export async function theFocusIsAlwaysVisible(open) {
  const outline = (selector) => getComputedStyle(document.querySelector(selector)).outlineStyle;
  const documents = await open("#/tai-lieu");
  await documents.run(() => document.querySelector("main").focus());
  await documents.press("Tab");
  assert.equal(await documents.run(() => document.activeElement.type), "file");
  assert.equal(await documents.run(outline, ".drop"), "solid");
  const judging = await judge(open, "Em");
  await judging.click(".pool li .snippet");
  assert.equal(await judging.run(outline, ".pool li:focus"), "solid");
}

/** Màn hình hẹp: phần giải thích khép lại thành một dòng nên kết quả nằm ngay trong màn hình đầu; bấm thì nó mở ra. */
export async function theExplanationIsFoldedOnNarrowScreens(open) {
  const page = await open(search("lúa AND gió"), { width: 640 });
  const hit = await box(page, ".hit");
  assert.ok(hit.bottom < hit.screen, `kết quả đầu tiên kết thúc ở ${hit.bottom} trên màn hình cao ${hit.screen}`);
  assert.equal(await page.run(() => document.querySelector(".fold").open), false);
  await page.click(".fold summary", "Xem cây truy vấn");
  await page.quiet();
  const work = await box(page, ".work");
  assert.ok(work.top > 0 && work.bottom > work.top + 100);
  assert.ok((await box(page, ".hit")).top > work.bottom, "đọc và đi bằng phím Tab đều gặp phần giải thích trước");
}

/** Máy đặt chế độ giảm chuyển động: đổi trang chỉ còn mờ dần, dấu ở tiêu đề không điền dần. */
export async function calmModeOnlyFades(open) {
  const page = await open(search("lúa"), { calm: true });
  const moving = (duration) =>
    page.run(async (duration) => {
      const changing = new Set();
      for (const end = performance.now() + duration; performance.now() < end; await new Promise(requestAnimationFrame)) {
        for (const { effect } of document.getAnimations()) {
          for (const frame of effect.getKeyframes()) Object.keys(frame).forEach((name) => changing.add(name));
        }
      }
      return ["transform", "opacity"].filter((name) => changing.has(name));
    }, duration);
  const watched = moving(500);
  await page.click(".hit h2 a");
  assert.deepEqual(await watched, ["opacity"]);
  await page.quiet();
  const home = moving(500);
  await page.click(".wordmark");
  assert.ok(!(await home).includes("transform"));
  assert.equal(await page.run(() => getComputedStyle(document.querySelector(".motto .accent")).animationName), "none");
}

/** Trình duyệt cấm lưu trữ: mọi thứ vẫn chạy, tên người gán nhãn được nhớ tới lúc đóng trang. */
export async function blockedStorageIsNotFatal(open) {
  const setup = () => {
    const get = () => {
      throw new DOMException("Bị cấm", "SecurityError");
    };
    Object.defineProperty(window, "localStorage", { get });
  };
  const page = await judge((address) => open(address, { setup }), "Dung");
  await page.click("a", "Về danh sách truy vấn");
  await page.until(() => document.querySelector("#annotator")?.value === "Dung");
}

/** Danh sách vừa tìm mà trình duyệt giữ bị hỏng thì trang vẫn mở, chỉ là không nhắc lại gì. */
export async function brokenMemoryIsForgotten(open) {
  for (const kept of ["{hỏng", '{"a": 1}', "null"]) {
    const page = await open("#/tim", { setup: `() => localStorage.setItem("visearch.recent", ${JSON.stringify(kept)})` });
    assert.equal(await page.text(".recent"), null, kept);
    assert.ok(await page.text(".examples"), kept);
  }
}

/** Trang nào cũng mở được, có tiêu đề đúng, và không ghi lỗi nào vào bảng điều khiển. */
export async function everyPageOpensCleanly(open) {
  const page = await open("");
  assert.equal(await page.text("[role=status]"), "", "vùng đọc cho trình đọc màn hình phải có sẵn từ đầu");
  const pages = {
    "#/tim": /^Gõ không dấu, tìm ra có dấu/,
    [search("lúa")]: /^10 tài liệu sát nhất, trả lời trong/,
    [search("lúa AND (gió OR nắng) AND NOT cối")]: /^\d+ tài liệu khớp/,
    [search("NOT lúa")]: /^\d+ tài liệu khớp/,
    "#/tai-lieu": /^Tài liệu trong kho/,
    "#/tai-lieu?trang=999": /^Tài liệu trong kho/,
    "#/tai-lieu/1": /^./,
    "#/danh-gia": /^Đánh giá chất lượng tìm kiếm/,
    "#/danh-gia/1": /^Gán nhãn cho/,
    "#/quan-tri": /^Quản trị/,
  };
  for (const [address, heading] of Object.entries(pages)) {
    await page.visit(address);
    assert.match(await page.text("h1"), heading, address);
    assert.equal(await page.text("[role=alert]"), null, address);
  }
}
