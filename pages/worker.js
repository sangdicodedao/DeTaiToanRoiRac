// Luồng riêng chạy phần Python của ViSearch, để giao diện không khựng trong lúc tìm. Tin đầu tiên gửi đi là lời báo lỗi,
// hoặc null khi đã mở xong. Từ đó mỗi tin nhận vào là một yêu cầu HTTP, mỗi tin gửi đi là câu trả lời của nó.

import { loadPyodide } from "./pyodide/pyodide.mjs";

const fail = (error) => postMessage(String(error));

// Trình duyệt không nạp được mã máy của Python thì Pyodide chỉ ghi một cảnh báo rồi chờ mãi, nên phải báo lỗi từ đây.
const { instantiateStreaming } = WebAssembly;
WebAssembly.instantiateStreaming = (...given) => {
  const made = instantiateStreaming(...given);
  made.catch(fail);
  return made;
};

async function download(name) {
  const response = await fetch(name);
  if (!response.ok) throw new Error(`Không tải được ${name}, mã lỗi ${response.status}.`);
  return response.arrayBuffer();
}

async function open() {
  const [python, code, library] = await Promise.all([loadPyodide(), download("code.zip"), download("library.zip")]);
  python.unpackArchive(code, "zip", { extractDir: "/code" });
  python.unpackArchive(library, "zip", { extractDir: "/library" });
  python.runPython("import sys; sys.path.insert(0, '/code')");
  const answer = python.pyimport("server").start("/library");

  onmessage = async ({ data }) => {
    const request = python.toPy(data);
    let reply = [500, [], null];
    try {
      const made = await answer(request);
      reply = made.toJs();
      made.destroy();
    } catch (error) {
      console.error(error);
    }
    request.destroy(); // bản sao của tệp vừa gửi nằm trong bộ nhớ của Python, nơi JavaScript không tự dọn
    postMessage(reply);
  };
}

open().then(() => postMessage(null), fail);
