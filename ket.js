// Safari và Chrome. Chạy đúng worker.js của trang trong một luồng có gắn đồng hồ ở mỗi lượt tải, để biết lượt nào đứng và đứng ở khâu nào.
const done = arguments[arguments.length - 1];
(async () => {
  const SITE = "https://sangdicodedao.github.io/DeTaiToanRoiRac/";
  try {
    const root = SITE + /\d{14}\//.exec(await (await fetch(SITE, { cache: "reload" })).text())[0];
    const source = `
      const root = ${JSON.stringify(root)}, log = [];
      performance.setResourceTimingBufferSize(9000);
      const real = self.fetch.bind(self);
      self.fetch = async (name, options = {}) => {
        const url = new URL(name, root).href, at = performance.now();
        const one = { name: url.slice(root.length) + " " + (options.headers?.Range ?? ""), at };
        log.push(one);
        const response = await real(url, options).catch((error) => { one.whole = one.head = performance.now() - at; one.said = "bỏ"; throw error; });
        one.head = performance.now() - at;
        one.said = ["x-cache", "x-served-by", "age"].map((h) => response.headers.get(h)).join(" ");
        const read = response.arrayBuffer.bind(response);
        response.arrayBuffer = async () => {
          const found = await read();
          one.whole = performance.now() - at;
          const seen = performance.getEntriesByName(url).find((e) => Math.abs(e.startTime - at) < 8);
          if (seen) one.steps = [seen.requestStart - at, seen.responseStart - at, seen.responseEnd - at].map(Math.round).join("/") + " " + seen.nextHopProtocol;
          return found;
        };
        return response;
      };
      new BroadcastChannel("dong-ho").onmessage = ({ target }) => target.postMessage(log);
      import(root + "worker.js");
    `;
    const worker = new Worker(URL.createObjectURL(new Blob([source], { type: "text/javascript" })), { type: "module", name: "dong-ho" });
    const waiting = new Map();
    const opened = new Promise((resolve, reject) => {
      worker.onmessage = ({ data: [id, ...rest] }) => (id ? waiting.get(id)(rest) : rest[0] ? resolve() : reject(new Error(rest[1])));
      worker.onerror = (e) => reject(new Error(e.message));
    });
    await opened;
    const open = Math.round(performance.now());
    let id = 0;
    const ask = async (q) => {
      const began = performance.now();
      const [status] = await new Promise((resolve) => {
        waiting.set(++id, resolve);
        worker.postMessage([id, "GET", `/api/search?q=${encodeURIComponent(q)}`, [], new Uint8Array()]);
      });
      return `${Math.round(performance.now() - began)}${status === 200 ? "" : ` (${status})`}`;
    };
    const asked = [];
    for (const q of ["chien tranh the gioi", "Hồ Chí Minh", '"đại học quốc gia"', "sách AND (mượn OR trả)", "bai tho ve me", "truyen kieu", "vịnh hạ long", "nhà hậu lê", "bóng đá việt nam"]) asked.push(await ask(q));
    const channel = new BroadcastChannel("dong-ho");
    const settle = async () => {
      for (let i = 0; i < 300; i++) {
        const log = await new Promise((resolve) => { channel.onmessage = ({ data }) => resolve(data); channel.postMessage(0); });
        if (log.some((one) => one.name.startsWith("titles.npz")) && log.every((one) => one.whole || one.name.startsWith("pyodide/"))) return log;
        await new Promise((resolve) => setTimeout(resolve, 200));
      }
      return new Promise((resolve) => { channel.onmessage = ({ data }) => resolve(data); channel.postMessage(0); });
    };
    const log = await settle();
    const ranges = log.filter((one) => one.name.includes("bytes=") && one.said !== "bỏ");
    const again = log.filter((one) => /%[0-9a-f]{2}( |$)/.test(one.name));
    const heads = ranges.map((one) => one.head).sort((a, b) => a - b);
    const slow = log.filter((one) => !one.name.startsWith("pyodide/") && !(one.whole < 1000)).map((one) => `\n   chậm: ${one.name} lúc ${Math.round(one.at)} đầu ${Math.round(one.head)} đủ ${Math.round(one.whole)} bước ${one.steps} [${one.said}]`);
    done(`mở ${open}; các câu ${asked.join(" ")}; ${ranges.length} khoảng, trung vị ${Math.round(heads[heads.length >> 1])} p95 ${Math.round(heads[Math.floor(heads.length * 0.95)])} lớn nhất ${heads.slice(-3).map(Math.round).join(" ")}; hỏi thêm ${again.length}, thắng ${again.filter((one) => one.said !== "bỏ").length}${slow.join("")}`);
  } catch (error) { done("LỖI " + error); }
})();
