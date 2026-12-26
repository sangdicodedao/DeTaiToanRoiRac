// Chạy ngay trong trang, làm các việc chính như người dùng, trả về từng dòng kết quả. arguments[0]: "đầu" hoặc "sau khi tải lại".
const [phase, done] = [arguments[0], arguments[arguments.length - 1]];
const lines = (globalThis.lines = []);
const errors = [];
addEventListener("error", (event) => errors.push(String(event.message)));
addEventListener("unhandledrejection", (event) => errors.push(String(event.reason)));
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const until = async (what, test, limit = 90000) => {
  for (const start = Date.now(); Date.now() - start < limit; await sleep(20)) {
    const value = await test();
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
    result = flat(String(await work())).slice(0, 260);
  } catch (error) {
    result = `HỎNG ${error}`.slice(0, 700);
  }
  const wide = document.documentElement.scrollWidth - document.documentElement.clientWidth;
  lines.push(`${name}: ${result} [${Date.now() - start} ms]${wide > 0 ? ` TRÀN NGANG ${wide} px` : ""}`);
};
const go = async (route, title) => {
  location.hash = route;
  await until(route, () => document.title.startsWith(title) && !one(".waiting"));
};
const search = async (q) => {
  await go("#/tim?" + new URLSearchParams({ q }), q);
  const first = one(".hit a, .hit h2, .hit h3");
  return `${flat((one(".results h1") ?? one(".results p") ?? one("main")).innerText).slice(0, 90)}; đầu tiên: ${first ? flat(first.innerText) : "không có"}`;
};
const PDF = (() => {
  const stream = "BT /F1 18 Tf 20 100 Td (Zirconitoba trong tep PDF) Tj ET";
  const objects = [
    "<</Type/Catalog/Pages 2 0 R>>",
    "<</Type/Pages/Kids[3 0 R]/Count 1>>",
    "<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 144]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
    `<</Length ${stream.length}>>\nstream\n${stream}\nendstream`,
    "<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>",
  ];
  let text = "%PDF-1.4\n";
  const at = objects.map((body, i) => {
    const start = text.length;
    text += `${i + 1} 0 obj\n${body}\nendobj\n`;
    return `${String(start).padStart(10, "0")} 00000 n \n`;
  });
  return `${text}xref\n0 6\n0000000000 65535 f \n${at.join("")}trailer\n<</Size 6/Root 1 0 R>>\nstartxref\n${text.length}\n%%EOF\n`;
})();
(async () => {
  await step(phase === "đầu" ? "mở trang lần đầu" : "mở lại trang", async () => {
    await until("kho mở xong", () => one(".strip") && !one(".strip").innerText.trim(), 180000);
    if (one(".strip").classList.contains("bad")) throw new Error(one(".strip").innerText);
    return `kho mở xong ${Math.round(performance.now() / 100) / 10} giây sau khi vào trang; ${one("#q")?.placeholder ?? ""}`;
  });
  if (phase === "đầu") {
    for (const q of ["chien tranh the gioi", "Hồ Chí Minh", '"đại học quốc gia"', "sách AND (mượn OR trả)", 'thư AND NOT "thư viện"', "kiễm~1 AND toán", "bai tho ve me"])
      await step(q, () => search(q));
    await step("sẵn sàng phần chịu lỗi", async () => {
      await until("hai cây BK", async () => (await (await fetch("/api/stats")).json()).ready, 180000);
      return `${Math.round(performance.now() / 100) / 10} giây sau khi vào trang`;
    });
    for (const q of ["Hồ Chí Minh", "nguyễn trải", "quang~1 AND trung"]) await step(q, () => search(q));
    await step("gõ vào ô tìm", async () => {
      location.hash = "#/tim"; await sleep(500);
      const box = one("#q");
      box.focus();
      box.value = "truyen kieu";
      box.dispatchEvent(new Event("input", { bubbles: true }));
      await sleep(900);
      const offered = document.querySelectorAll('[role="option"]').length;
      box.form.requestSubmit();
      await until("kết quả", () => document.title.startsWith("truyen kieu") && !one(".waiting") && one(".hit"));
      return `${offered} gợi ý tên bài; đầu tiên: ${flat(one(".hit a").innerText)}`;
    });
    await step("thêm tệp", async () => {
      await go("#/tai-lieu", "Tài liệu");
      const input = await until("ô chọn tệp", () => one("input[type=file]"));
      const files = new DataTransfer();
      files.items.add(new File(["Gieo mạ ngày mồng ba, zirconitoba."], "Sổ gieo mạ.txt", { type: "text/plain" }));
      files.items.add(new File([PDF], "Tệp nhỏ.pdf", { type: "application/pdf" }));
      files.items.add(new File(["không phải tệp Word"], "hong.docx"));
      input.files = files.files;
      input.dispatchEvent(new Event("change", { bubbles: true }));
      return (await until("lời báo đã thêm", () => /Đã thêm/.test(one(".reports")?.innerText) && one(".reports"))).innerText;
    });
    await step("tìm tệp vừa thêm", () => search("zirconitoba"));
    await step("gán nhãn", async () => {
      location.hash = "#/danh-gia/1";
      const box = await until("ô tên", () => one("#annotator"));
      box.value = "Thử";
      box.dispatchEvent(new Event("input", { bubbles: true }));
      await sleep(50);
      box.form.requestSubmit();
      const row = await until("danh sách cần gán", () => one(".pool li"));
      row.focus();
      row.dispatchEvent(new KeyboardEvent("keydown", { key: "2", bubbles: true }));
      await until("nhãn đã lưu", async () => /Thử,2/.test(await (await fetch("/api/judgments.csv")).text()));
      return `${document.querySelectorAll(".pool li").length} tài liệu cần gán; ${flat(one(".pool")?.previousElementSibling?.innerText ?? "")}`;
    });
    await step("quản trị", async () => {
      await go("#/quan-tri", "Quản trị");
      return one("main").innerText.slice(0, 200);
    });
  } else {
    await step("tệp đã thêm còn nguyên", () => search("zirconitoba"));
    await step("nhãn đã gán còn nguyên", async () => (await (await fetch("/api/judgments.csv")).text()).slice(-120));
    await step("xóa", async () => {
      for (const { id } of (await (await fetch("/api/documents?title=" + encodeURIComponent("gieo mạ"))).json()).documents) await fetch(`/api/documents/${id}`, { method: "DELETE" });
      location.hash = "#/tim"; await sleep(500);
      return search("zirconitoba");
    });
  }
  lines.push(`lỗi: ${errors.length ? errors.join(" | ").slice(0, 900) : "không có"}`);
  done(lines.join("\n"));
})();
// Lần chạy trên bản có lượt hỏi thêm. Máy macOS 15.
