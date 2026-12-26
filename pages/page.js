// Bản trực tuyến không có máy chủ: mọi lời gọi fetch của giao diện được chuyển cho worker.js, nơi ViSearch chạy ngay
// trong trình duyệt. Kho mở xong mới nạp giao diện.

const worker = new Worker("worker.js", { type: "module" });
const nextMessage = () =>
  new Promise((resolve, reject) => {
    worker.onmessage = ({ data }) => resolve(data);
    worker.onerror = reject;
  });

const opened = nextMessage().then((failure) => {
  if (failure) throw new Error(failure);
});
let queue = opened;

/** Worker làm từng việc một. Yêu cầu bị hủy khi chưa tới lượt, vì người dùng đã sang trang khác, thì bỏ luôn. */
globalThis.fetch = (address, options) => {
  const request = new Request(address, options);
  const reply = queue.then(async () => {
    request.signal.throwIfAborted();
    const { pathname, search } = new URL(request.url);
    const content = await request.arrayBuffer();
    worker.postMessage([request.method, pathname + search, [...request.headers], content], [content]);
    const [status, headers, body] = await nextMessage();
    request.signal.throwIfAborted();
    return new Response(status === 204 ? null : body, { status, headers });
  });
  queue = reply.catch(() => {});
  return reply;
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

try {
  await opened;
  await import("./js/main.js");
} catch (error) {
  console.error(error);
  document.querySelector(".waiting").remove();
  document.querySelector("main").innerHTML = `
    <p class="notice bad" role="alert">Không mở được ViSearch. Hãy kiểm tra mạng rồi tải lại trang, hoặc dùng bản mới của
      Chrome, Edge, Firefox hay Safari.</p>`;
}
