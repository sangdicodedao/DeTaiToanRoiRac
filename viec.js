// Chạy ngay trong trang, làm các việc chính như người dùng, trả về từng dòng kết quả.
const done = arguments[arguments.length - 1];
const lines = [];
const errors = [];
addEventListener("error", (event) => errors.push(String(event.message)));
addEventListener("unhandledrejection", (event) => errors.push(String(event.reason)));
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const until = async (what, test, limit = 60000) => {
  for (const start = Date.now(); Date.now() - start < limit; await sleep(50)) {
    const value = test();
    if (value) return value;
  }
  throw new Error(`chờ quá lâu: ${what}; trang đang có: ${document.body.innerText.slice(0, 300)}`);
};
const one = (selector) => document.querySelector(selector);
const flat = (text) => text.replace(/\s+/g, " ").trim();
const step = async (name, work) => {
  const start = Date.now();
  let result;
  try {
    result = flat(String(await work())).slice(0, 230);
  } catch (error) {
    result = `HỎNG ${error}`.slice(0, 700);
  }
  const wide = document.documentElement.scrollWidth - document.documentElement.clientWidth;
  lines.push(`${name}: ${result} [${Date.now() - start} ms]${wide > 0 ? ` TRÀN NGANG ${wide} px` : ""}`);
};
const go = async (route) => {
  location.hash = route;
  await sleep(400);
};
const search = async (text) => {
  await until("ô tìm kiếm", () => one("#q"));
  const box = one("#q");
  box.value = text;
  box.dispatchEvent(new Event("input", { bubbles: true }));
  await sleep(50);
  box.form.requestSubmit();
  await until(`kết quả của ${text}`, () => document.title.startsWith(text) && one("h1"));
  await sleep(300);
  return `${flat(one("h1").innerText)}; đầu tiên: ${flat(one(".hit h2, .hit h3, .hit a")?.innerText ?? "không có")}`;
};
(async () => {
  await step("mở trang", async () => {
    await until("màn hình tìm kiếm", () => one("#q") || one('[role="alert"]'), 150000);
    if (!one("#q")) throw new Error(one('[role="alert"]').innerText);
    return `xong, sau ${Math.round(performance.now() / 100) / 10} giây kể từ lúc vào trang`;
  });
  for (const text of ["toan roi rac", '"thư viện"', "sách AND (mượn OR trả)", 'thư AND NOT "thư viện"', "kiễm~1", "chien tranh the gioi"])
    await step(text, () => search(text));
  await step("thêm tệp", async () => {
    await go("#/tai-lieu");
    const input = await until("ô chọn tệp", () => one("input[type=file]"));
    const files = new DataTransfer();
    files.items.add(new File(["Gieo mạ ngày mồng ba, zirconitoba."], "Sổ gieo mạ.txt", { type: "text/plain" }));
    files.items.add(new File(["không phải tệp Word"], "hong.docx"));
    input.files = files.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
    return (await until("lời báo đã thêm", () => /Đã thêm/.test(one(".reports")?.innerText) && one(".reports"))).innerText;
  });
  await step("tìm tệp vừa thêm", async () => {
    await go("#/tim");
    return search("zirconitoba");
  });
  await step("xóa", async () => {
    await go("#/tai-lieu?ten=" + encodeURIComponent("gieo mạ"));
    (await until("nút xóa", () => one("tbody button"))).click();
    (await until("hộp xác nhận", () => [...document.querySelectorAll("dialog button")].find((b) => /Xóa tài liệu/.test(b.innerText)))).click();
    return (await until("lời báo đã xóa", () => /Đã xóa/.test(one(".reports")?.innerText) && one(".reports"))).innerText;
  });
  await step("đánh giá", async () => {
    await go("#/danh-gia");
    return (await until("trang đánh giá", () => /Đánh giá/.test(one("h1")?.innerText) && one("main"))).innerText.slice(0, 120);
  });
  await step("quản trị", async () => {
    await go("#/quan-tri");
    return (await until("số liệu chỉ mục", () => /âm tiết/.test(one("main")?.innerText) && one("main"))).innerText.slice(0, 160);
  });
  lines.push(`lỗi: ${errors.length ? errors.join(" | ").slice(0, 900) : "không có"}`);
  done(lines.join("\n"));
})();
