// Điều khiển Chrome hoặc Edge qua giao thức gỡ lỗi (CDP), chỉ bằng những thứ có sẵn trong Node 22.
// tests/test_browser.py chạy tệp này: node driver.mjs <trình duyệt> <thư mục hồ sơ> <địa chỉ ứng dụng> <tệp tình huống>.
// Trình duyệt mở xong thì ghi ra dòng "sẵn sàng". Từ đó mỗi dòng đọc vào là tên một tình huống trong tệp đã cho,
// và mỗi dòng ghi ra là JSON {"error": lời báo lỗi hoặc null}.

import { spawn } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { createInterface } from "node:readline";
import { setTimeout as sleep } from "node:timers/promises";

const [executable, profile, base, file] = process.argv.slice(2);
const { PATIENCE, ...scenarios } = await import(`./${file}`);
const LIMIT = 4 * PATIENCE; // cho cả một tình huống
const KEYS = { Enter: [13, "\r"], Tab: [9], Escape: [27], ArrowUp: [38], ArrowDown: [40], 1: [49, "1"], 2: [50, "2"] };

function within(limit, work, message) {
  let timer;
  const late = new Promise((_, reject) => (timer = setTimeout(reject, limit, new Error(message))));
  return Promise.race([work, late]).finally(() => clearTimeout(timer));
}

/** Đường nối tới trình duyệt: gửi lệnh, chờ trả lời, chuyển sự kiện cho thẻ của nó. */
class Connection {
  #socket;
  #waiting = new Map();
  #listeners = new Map();
  #last = 0;

  static async open(address) {
    const connection = new Connection();
    const socket = (connection.#socket = new WebSocket(address));
    await new Promise((resolve, reject) => Object.assign(socket, { onopen: resolve, onerror: reject }));
    socket.onmessage = ({ data }) => {
      const { id, error, result, sessionId, method, params } = JSON.parse(data);
      if (!id) return connection.#listeners.get(sessionId)?.(method, params);
      const { resolve, reject } = connection.#waiting.get(id);
      connection.#waiting.delete(id);
      if (error) reject(new Error(`${error.message} ${error.data ?? ""}`));
      else resolve(result);
    };
    return connection;
  }

  send(method, params = {}, sessionId = undefined) {
    const id = ++this.#last;
    this.#socket.send(JSON.stringify({ id, method, params, sessionId }));
    return new Promise((resolve, reject) => this.#waiting.set(id, { resolve, reject }));
  }

  listen(sessionId, listener) {
    this.#listeners.set(sessionId, listener);
  }
}

/** Một thẻ của trình duyệt đang mở ứng dụng. */
class Page {
  errors = []; // mọi lỗi và cảnh báo trong bảng điều khiển
  #flying = new Map(); // các yêu cầu chưa có trả lời: số hiệu -> địa chỉ
  #gate = null; // giữ hay thả một yêu cầu, xem hold()
  #workers = []; // với mỗi luồng riêng mà trang đã mở: hàm gửi lệnh tới nó

  static async open(connection, context, address, { width = 1280, height = 800, calm = false, dark = false, setup } = {}) {
    const page = new Page();
    const { targetId } = await connection.send("Target.createTarget", {
      url: "about:blank", browserContextId: context, newWindow: true,
    });
    const { sessionId } = await connection.send("Target.attachToTarget", { targetId, flatten: true });
    page.send = (method, params) => connection.send(method, params, sessionId);
    connection.listen(sessionId, (method, params) => {
      if (method === "Target.attachedToTarget") page.#adopt(connection, params.sessionId);
      else page.#notice(method, params);
    });
    for (const domain of ["Page", "Runtime", "Network", "Log"]) await page.send(`${domain}.enable`);
    await page.send("Target.setAutoAttach", { autoAttach: true, waitForDebuggerOnStart: true, flatten: true });
    await page.send("Emulation.setFocusEmulationEnabled", { enabled: true });
    await page.send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
    await page.send("Emulation.setEmulatedMedia", {
      features: [
        { name: "prefers-reduced-motion", value: calm ? "reduce" : "no-preference" },
        { name: "prefers-color-scheme", value: dark ? "dark" : "light" },
      ],
    });
    if (setup) await page.send("Page.addScriptToEvaluateOnNewDocument", { source: `(${setup})()` });
    await page.send("Page.navigate", { url: address });
    await page.quiet().catch(async (error) => {
      // Máy ảo của CI có lúc làm hỏng một lượt tải từ chính nó. Đó không phải điều cần kiểm ở đây, nên mở lại một lần.
      if (!page.errors.some((text) => text?.includes("net::ERR_"))) throw error;
      page.errors = [];
      await page.reload();
    });
    return page;
  }

  /** Lỗi trong một luồng riêng (Worker) cũng là lỗi của trang; luồng ấy đứng chờ tới khi đã có người nghe nó. */
  async #adopt(connection, sessionId) {
    const send = (method, params) => connection.send(method, params, sessionId);
    connection.listen(sessionId, (method, params) => method.startsWith("Network.") || this.#notice(method, params));
    this.#workers.push(send);
    for (const domain of ["Runtime", "Log", "Network"]) await send(`${domain}.enable`);
    await send("Runtime.runIfWaitingForDebugger");
  }

  #notice(method, params) {
    if (method === "Network.requestWillBeSent" && !params.request.url.endsWith("/worker.js")) { // không báo lúc tải xong
      this.#flying.set(params.requestId, params.request.url);
    }
    if (method === "Network.loadingFinished" || method === "Network.loadingFailed") this.#flying.delete(params.requestId);
    if (method === "Fetch.requestPaused") this.#gate(params);
    if (method === "Runtime.exceptionThrown") this.errors.push(params.exceptionDetails.exception?.description);
    if (method === "Runtime.consoleAPICalled" && ["error", "warning"].includes(params.type)) {
      this.errors.push(params.args.map((item) => item.value ?? item.description).join(" "));
    }
    if (method === "Log.entryAdded" && ["error", "warning"].includes(params.entry.level)) {
      this.errors.push(`${params.entry.text} ${params.entry.url ?? ""}`);
    }
  }

  /** Chạy một hàm ngay trong trang và trả về kết quả của nó. */
  async run(task, ...values) {
    const { result, exceptionDetails } = await this.send("Runtime.evaluate", {
      expression: `(${task})(...${JSON.stringify(values)})`, awaitPromise: true, returnByValue: true, userGesture: true,
    });
    if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text);
    return result.value;
  }

  /** Chờ tới khi hàm trả về một giá trị coi là đúng, rồi trả về giá trị đó. */
  async until(task, ...values) {
    for (const end = Date.now() + PATIENCE; ; await sleep(15)) {
      const value = await this.run(task, ...values);
      if (value) return value;
      if (Date.now() > end) throw new Error(`Chờ mãi không thấy: ${task} ${JSON.stringify(values)}`);
    }
  }

  /** Chờ trang yên: không còn yêu cầu nào đang chạy, không còn gì đang chuyển động hay đang cuộn. */
  async quiet() {
    const end = Date.now() + PATIENCE;
    let before;
    for (let still = 0; still < 3; await sleep(10)) {
      const now = await this.run(async () => {
        await new Promise((resolve) => requestAnimationFrame(() => setTimeout(resolve))); // việc đang chờ được làm trước
        const moving = document.getAnimations().filter((motion) => motion.animationName !== "fresh");
        if (moving.length) return `còn ${moving.length} thứ đang chuyển động`;
        if (document.querySelector(".waiting")) return "còn chờ trang mới";
        return document.querySelector("main") ? scrollY : "chưa có nội dung";
      }).catch((error) => error.message); // trang cũ vừa bị thay
      still = Number.isFinite(now) && now === before && !this.#flying.size ? still + 1 : 0;
      before = now;
      if (Date.now() > end) {
        throw new Error(`Trang không chịu yên: ${now}; đang tải: ${[...this.#flying.values()]}; lỗi: ${this.errors}`);
      }
    }
  }

  /** Đổi địa chỉ trong cùng thẻ, như khi bấm một đường dẫn. */
  async visit(hash) {
    await this.run((hash) => void (location.hash = hash), hash);
    await this.quiet();
  }

  async reload() {
    await this.send("Page.reload");
    await sleep(100);
    await this.quiet();
  }

  text(selector) {
    return this.run((selector) => document.querySelector(selector)?.innerText.replaceAll("\u00a0", " ") ?? null, selector);
  }

  /** Tâm của phần tử đầu tiên khớp `selector` và có chữ bắt đầu bằng `text`; cuộn tới nếu nó đang khuất. */
  place(selector, text = "") {
    return this.until((selector, text) => {
      const found = [...document.querySelectorAll(selector)].find((one) => one.textContent.trim().startsWith(text));
      if (!found) return null;
      found.scrollIntoViewIfNeeded();
      const { x, y, width, height } = found.getBoundingClientRect();
      return { x: x + width / 2, y: y + height / 2 };
    }, selector, text);
  }

  async clickAt({ x, y }) {
    for (const type of ["mousePressed", "mouseReleased"]) {
      await this.send("Input.dispatchMouseEvent", { type, x, y, button: "left", clickCount: 1 });
    }
  }

  async click(selector, text) {
    await this.clickAt(await this.place(selector, text));
  }

  async press(key) {
    const [windowsVirtualKeyCode, text] = KEYS[key];
    await this.send("Input.dispatchKeyEvent", { type: text ? "keyDown" : "rawKeyDown", key, text, windowsVirtualKeyCode });
    await this.send("Input.dispatchKeyEvent", { type: "keyUp", key, windowsVirtualKeyCode });
  }

  /** Gõ chữ vào ô đang giữ bàn phím. */
  type(text) {
    return this.send("Input.insertText", { text });
  }

  /**
   * Giữ các yêu cầu có phương thức này lại, như khi máy chủ trả lời chậm. `caught` xong khi đã giữ được cái đầu
   * tiên. `release` thả từng cái, cái tới sau đi trước, vì mạng không hứa giữ đúng thứ tự.
   */
  async hold(method, part = "") {
    const held = [];
    const { promise: caught, resolve } = Promise.withResolvers();
    const pass = ({ requestId }) => this.send("Fetch.continueRequest", { requestId }).catch(() => {}); // trang đã bỏ nó
    this.#gate = (one) => {
      if (one.request.method !== method || !one.request.url.includes(part)) return pass(one);
      held.unshift(one);
      resolve();
    };
    await this.send("Fetch.enable", { patterns: [{ urlPattern: "*/api/*" }] });
    const release = async () => {
      this.#gate = pass;
      for (const one of held) {
        await pass(one);
        while (this.#flying.has(one.networkId)) await sleep(5);
      }
    };
    return { caught, release };
  }

  /** Cắt hoặc nối lại đường tới máy chủ. */
  async offline(on) {
    await this.send("Network.emulateNetworkConditions", {
      offline: on, latency: 0, downloadThroughput: -1, uploadThroughput: -1,
    });
    for (const send of this.#workers) await send("Network.setBlockedURLs", { urls: on ? ["*"] : [] });
  }
}

async function launch(executable, profile) {
  const child = spawn(executable, [
    "--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--no-first-run",
    "--no-default-browser-check", "--disable-extensions", "--disable-sync", "--disable-background-networking",
    "--disable-component-update", "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1", "about:blank",
  ], { stdio: "ignore" });
  const note = path.join(profile, "DevToolsActivePort"); // trình duyệt ghi cổng gỡ lỗi vào đây khi đã sẵn sàng
  const ready = () => existsSync(note) && readFileSync(note, "utf8").includes("\n/devtools");
  for (const end = Date.now() + LIMIT; !ready(); await sleep(50)) {
    if (Date.now() > end) throw new Error("Trình duyệt không mở được cổng gỡ lỗi.");
  }
  const [port, route] = readFileSync(note, "utf8").split("\n");
  const connection = await Connection.open(`ws://127.0.0.1:${port}${route}`);
  return { child, connection };
}

/** Chạy một tình huống trong một hồ sơ riêng, trống trơn. Trả về lời báo lỗi, hoặc null khi đạt. */
async function play(connection, base, scenario) {
  const { browserContextId } = await connection.send("Target.createBrowserContext");
  const pages = [];
  const open = async (hash, options) => {
    const page = await Page.open(connection, browserContextId, `${base}/${hash}`, options);
    pages.push(page);
    return page;
  };
  const done = within(LIMIT, scenario(open), "Tình huống chạy quá lâu.");
  const report = await done.then(() => [], (error) => [error.stack]);
  const errors = pages.flatMap((page) => page.errors);
  if (errors.length) report.push("Bảng điều khiển có lỗi:", ...errors);
  await connection.send("Target.disposeBrowserContext", { browserContextId });
  return report.join("\n") || null;
}

const { child, connection } = await launch(executable, profile);
console.log("sẵn sàng");
for await (const name of createInterface({ input: process.stdin })) {
  console.log(JSON.stringify({ error: await play(connection, base, scenarios[name]) }));
}
const closed = new Promise((resolve) => child.once("exit", resolve));
connection.send("Browser.close").catch(() => {});
await within(5_000, closed, "").catch(() => child.kill());
process.exit();
