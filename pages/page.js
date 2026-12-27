// Bản trực tuyến không có máy chủ: mọi lời gọi fetch của giao diện được chuyển cho worker.js, nơi ViSearch chạy ngay
// trong trình duyệt. Giao diện hiện ra trước, câu hỏi gửi sớm thì chờ tới khi kho mở xong.

import { storage } from "./js/storage.js";

const COUNT = "/api/documents?size=1"; // trang đầu chỉ cần biết kho có bao nhiêu tài liệu
const { total } = document.body.dataset; // số tài liệu có sẵn
const name = `visearch-${total}`;
const strip = document.querySelector(".strip");
const worker = new Worker(new URL("worker.js", import.meta.url), { type: "module", name });
const answers = new Map(); // số hiệu yêu cầu → hàm nhận câu trả lời
let asked = 0;
let ready = false;

const opened = new Promise((resolve, reject) => {
  const tell = ([isOpen, text]) => {
    strip.textContent = text;
    strip.classList.toggle("bad", !isOpen);
    if (isOpen) resolve((ready = true));
    else reject(new Error(text));
  };
  const broken = () => tell([false, "Không mở được ViSearch. Hãy tải lại trang, hoặc dùng bản mới của trình duyệt."]);
  answers.set(0, tell);
  worker.onerror = broken;
  worker.onmessage = ({ data: [id, ...answer] }) => {
    answers.get(id)(answer);
    if (id) answers.delete(id);
  };
  import("./js/main.js").catch(broken);
});
opened.catch(() => {});

/** Hỏi worker một yêu cầu; trả về mã trạng thái, các tiêu đề và nội dung. */
function ask(method, target, headers, content) {
  worker.postMessage([++asked, method, target, headers, content], [content]);
  return new Promise((resolve) => answers.set(asked, resolve));
}

/** Kho vừa đổi: xin trình duyệt đừng tự dọn nó khi ổ đĩa đầy, và nhớ số tài liệu để lần sau trang đầu hiện đúng ngay. */
async function remember() {
  navigator.storage.persist();
  const [, , body] = await ask("GET", COUNT, [], new ArrayBuffer(0));
  storage.setItem(name, JSON.parse(new TextDecoder().decode(body)).total);
}

globalThis.fetch = async (address, options) => {
  const request = new Request(address, options);
  const { pathname, search } = new URL(request.url);
  const target = pathname + search;
  if (!ready && target === COUNT) return Response.json({ total: Number(storage.getItem(name) ?? total) });
  const content = await request.arrayBuffer();
  try {
    await opened;
  } catch ({ message }) {
    return Response.json({ message }, { status: 503 });
  }
  request.signal.throwIfAborted(); // người dùng đã sang trang khác trong lúc chờ mở kho
  const [status, headers, body] = await ask(request.method, target, [...request.headers], content);
  if (request.method !== "GET" && status < 400) remember();
  return new Response(status === 204 ? null : body, { status, headers });
};

/** Đường dẫn tải tệp cũng trỏ vào /api/, nơi không có máy chủ nào: xin nội dung từ worker rồi đưa trình duyệt lưu. */
addEventListener("click", async (event) => {
  const link = event.target.closest('a[href^="/api/"]');
  if (!link) return;
  event.preventDefault();
  const response = await fetch(link.href);
  const file = document.createElement("a");
  file.href = URL.createObjectURL(await response.blob());
  file.download = response.headers.get("Content-Disposition").match(/filename="(.+)"/)[1];
  file.click();
  setTimeout(() => URL.revokeObjectURL(file.href), 60_000);
});

// Trang được trình duyệt cất đi để dành cho nút Quay lại thì vẫn giữ quyền ghi vào kho, làm trang mở sau không ghi được.
addEventListener("pagehide", () => worker.terminate());
addEventListener("pageshow", ({ persisted }) => persisted && location.reload());
