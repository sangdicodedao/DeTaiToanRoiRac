// Luồng riêng chạy phần Python của ViSearch, để giao diện không khựng trong lúc tìm. Mỗi tin nhận vào là một yêu cầu HTTP
// kèm số hiệu, mỗi tin gửi đi là câu trả lời của nó. Tin gửi đi mang số 0 thì nói về chính kho: đã mở được hay chưa, và
// điều người dùng cần biết.

import { loadPyodide } from "./pyodide/pyodide.mjs";

const BROKEN =
  "Không mở được ViSearch. Hãy kiểm tra mạng rồi tải lại trang, hoặc dùng bản mới của Chrome, Edge, Firefox hay Safari.";
const OUTDATED = "Trang này đã có bản mới. Hãy tải lại trang.";
const UNREACHABLE = "Không tải được dữ liệu của kho. Hãy kiểm tra mạng rồi thử lại.";
const UNSAVED = "Trình duyệt không cho lưu, nên những gì bạn thêm hay sửa sẽ mất khi đóng trang.";
const BUSY =
  "Kho đang mở ở một thẻ khác của trình duyệt nên thẻ này chỉ tìm và xem được. Hãy đóng thẻ kia rồi tải lại trang này.";
const PAUSES = [300, 1500, 0]; // nghỉ bao nhiêu mili giây sau mỗi lần tải hỏng
const LATE = 1000; // chừng này mili giây mà không byte nào về thì hỏi thêm một lần
const STACK = 1 << 16; // số byte ngăn xếp dành cho các hạt nhân

// Trình duyệt không nạp được mã máy của Python thì Pyodide chỉ ghi một cảnh báo rồi chờ mãi, nên phải báo lỗi từ đây.
const { instantiateStreaming } = WebAssembly;
WebAssembly.instantiateStreaming = (...given) => {
  const made = instantiateStreaming(...given);
  made.catch(fail);
  return made;
};

function fail(error) {
  console.error(error);
  postMessage([0, false, error.message === OUTDATED ? OUTDATED : BROKEN]);
}

// ---- Tải tệp: cho ra các byte, hoặc một câu nói vì sao không tải được ----

const range = (start, stop) => (stop === undefined ? {} : { Range: `bytes=${start}-${stop - 1}` });

/** Máy chủ không biết cắt thì gửi cả tệp với mã 200, phải tự cắt. */
function received(status, content, start, stop) {
  if (status === 404) return OUTDATED;
  if (status !== 200 && status !== 206) return UNREACHABLE;
  return status === 200 ? new Uint8Array(content).subarray(start, stop) : new Uint8Array(content);
}

let heard = 0; // lúc nhận được byte gần đây nhất, của bất cứ lượt tải nào

/** Vẫn tệp ấy, vài chữ cuối viết bằng mã số: theo chuẩn là cùng địa chỉ, nhưng bộ đệm của máy chủ coi là khác. */
const respelled = (name, count) =>
  name.replace(new RegExp(`.{${count}}$`), (end) => end.replace(/./g, (sign) => `%${sign.charCodeAt(0).toString(16)}`));

/**
 * Tải một tệp hay một khoảng của nó. Lượt tải đứng im thì hỏi thêm lượt nữa, lượt nào nhận đủ trước thì dùng.
 *
 * Máy chủ gần người dùng chưa có tệp thì phải lấy từ gốc về; có lượt mất vài giây, có lượt gửi tiêu đề rồi đứng cả chục
 * giây. Hỏi lại đúng địa chỉ cũ chỉ là chờ chung lượt ấy. Còn byte nào đang về, dù là của lượt khác, thì chưa phải đứng
 * im: mạng chậm mà hỏi lại thì càng chậm.
 */
async function quickest(name, options) {
  const others = new AbortController();
  const ask = async (address) => {
    const response = await fetch(address, { ...options, signal: others.signal });
    const reader = response.body.getReader();
    const pieces = [];
    for (;;) {
      heard = performance.now();
      const { done, value } = await reader.read();
      if (done) return [response.status, await new Blob(pieces).arrayBuffer()];
      pieces.push(value);
    }
  };
  const stalled = async () => {
    const began = performance.now();
    for (let left = LATE; left > 0; left = Math.max(began, heard) + LATE - performance.now()) {
      await new Promise((resolve) => setTimeout(resolve, left));
    }
  };
  const asked = [];
  let answer;
  for (let count = 0; count < 3 && !answer; count++) {
    asked.push(ask(respelled(name, count)));
    answer = await Promise.race([Promise.any(asked), stalled()]);
  }
  answer ??= await Promise.any(asked);
  others.abort();
  return answer;
}

async function download(name, start = 0, stop = undefined) {
  // Trình duyệt chỉ cho một lượt tải của mỗi tệp đi qua bộ nhớ đệm một lúc, nên các khoảng byte phải tránh nơi đó.
  const cache = stop === undefined ? "default" : "no-store";
  for (const pause of PAUSES) {
    try {
      const [status, content] = await quickest(name, { headers: range(start, stop), cache });
      const found = received(status, content, start, stop);
      if (found !== UNREACHABLE) return found;
    } catch {
      // mất mạng giữa chừng
    }
    await new Promise((resolve) => setTimeout(resolve, pause));
  }
  return UNREACHABLE;
}

/** Như `download`, nhưng cả luồng đứng chờ. */
function read(name, start, stop) {
  const request = new XMLHttpRequest();
  request.open("GET", name, false);
  request.responseType = "arraybuffer";
  for (const [key, value] of Object.entries(range(start, stop))) request.setRequestHeader(key, value);
  try {
    request.send();
  } catch {
    return UNREACHABLE;
  }
  return received(request.status, request.response, start, stop);
}

async function required(name) {
  const found = await download(name);
  if (typeof found === "string") throw new Error(found);
  return found;
}

// ---- Mở kho ----

/** Đặt các hạt nhân đã dịch sẵn vào chung vùng nhớ với Python; numba_stub.py gọi chúng thay cho Numba. */
function attachKernels(python, code) {
  const { memory, _malloc: malloc, _free: free } = python._module;
  const top = malloc(STACK) + STACK;
  const stack = new WebAssembly.Global({ value: "i32", mutable: true }, top & ~15);
  const given = { __linear_memory: memory, __stack_pointer: stack, malloc, free };
  const { exports } = new WebAssembly.Instance(new WebAssembly.Module(code), { env: given });
  python.pyimport("numba").load(exports, Object.keys(exports), free);
}

/** Giành quyền ghi cho tới khi thẻ này đóng: hai thẻ cùng ghi thì thẻ lưu sau xóa mất phần của thẻ lưu trước. */
const own = (name) =>
  new Promise((resolve) => {
    navigator.locks.request(name, { ifAvailable: true }, (lock) => {
      resolve(lock !== null);
      return lock && new Promise(() => {});
    });
  });

async function open() {
  const early = new Map(["base.npz", "titles.idx"].map((name) => [name, download(name)])); // Python cần ngay khi mở kho
  const files = { read, download: (name, ...part) => early.get(name) ?? download(name, ...part) };
  const [python, code, kernels] = await Promise.all([loadPyodide(), required("code.zip"), required("kernels.wasm")]);
  python.unpackArchive(code, "zip", { extractDir: "/code" });
  python.runPython("import sys; sys.path.insert(0, '/code')");
  attachKernels(python, kernels);
  const server = python.pyimport("server");

  // Tài liệu, truy vấn và nhãn của người dùng nằm trong một thư mục được chép ra IndexedDB sau mỗi lần ghi.
  const { FS } = python;
  const folder = `/${self.name}`;
  const copy = (fromDisk) =>
    new Promise((resolve, reject) => FS.syncfs(fromDisk, (error) => (error ? reject(error) : resolve())));
  FS.mkdir(folder);
  FS.mount(FS.filesystems.IDBFS, {}, folder);
  const mine = await own(self.name);
  let saving = copy(true);
  const kept = await saving.then(() => true, () => false);
  const answer = await server.start(server.Files(files), folder);

  onmessage = async ({ data: [id, ...asked] }) => {
    const writes = asked[0] !== "GET";
    if (writes && !mine) {
      const explained = new TextEncoder().encode(JSON.stringify({ message: BUSY }));
      return postMessage([id, 409, [["content-type", "application/json"]], explained]);
    }
    const request = python.toPy(asked);
    let reply = [500, [], null];
    try {
      const made = await answer(request);
      reply = made.toJs();
      made.destroy();
    } catch (error) {
      console.error(error);
    }
    request.destroy(); // bản sao của tệp vừa gửi nằm trong bộ nhớ của Python, nơi JavaScript không tự dọn
    if (writes && kept) {
      saving = saving.then(() => copy(false)).catch(() => postMessage([0, true, UNSAVED]));
      await saving;
    }
    postMessage([id, ...reply]);
  };
  postMessage([0, true, kept ? "" : UNSAVED]);
}

open().catch(fail);
