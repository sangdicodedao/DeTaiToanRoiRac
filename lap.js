// Một phiên trắng: chờ kho mở, hỏi ngay câu đầu, vừa chờ vừa tải dò một khoảng byte để biết mạng có nghẽn không.
const done = arguments[arguments.length - 1];
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const one = (selector) => document.querySelector(selector);
const until = async (test, limit = 120000) => {
  for (const start = Date.now(); Date.now() - start < limit; await sleep(15)) if (await test()) return;
  throw new Error("chờ quá lâu");
};
const root = one('link[href$="style.css"]').getAttribute("href").replace("style.css", "");
const probe = (k) => new Promise((resolve) => {
  const x = new XMLHttpRequest();
  x.open("GET", `${root}words/${String(k % 90).padStart(3, "0")}.bin`);
  x.setRequestHeader("Range", `bytes=${k * 8192}-${k * 8192 + 4095}`);
  x.onloadend = resolve; x.send();
});
const ask = async (q) => {
  const began = performance.now();
  location.hash = "#/tim?" + new URLSearchParams({ q });
  await until(() => document.title.startsWith(q) && !one(".waiting") && one(".results h1"));
  return [Math.round(began), Math.round(performance.now() - began)];
};
(async () => {
  try {
    await until(() => one(".strip") && !one(".strip").innerText.trim());
    const opened = performance.now(), probes = [];
    let over = false;
    const watching = (async () => {
      for (let k = Math.floor(Math.random() * 60); !over; k++) {
        const began = performance.now();
        await probe(k);
        probes.push([Math.round(began), Math.round(performance.now() - began)]);
        await sleep(120);
      }
    })();
    const asked = [];
    for (const q of ["chien tranh the gioi", "Hồ Chí Minh", '"đại học quốc gia"', "sách AND (mượn OR trả)", "bai tho ve me", "truyen kieu", "vịnh hạ long", "nhà hậu lê", "bóng đá việt nam"]) asked.push(await ask(q));
    await until(async () => (await (await fetch("/api/stats")).json()).ready);
    const ready = Math.round(performance.now());
    over = true; await watching;
    const slow = asked.filter(([, took]) => took > 3000);
    // Có câu kẹt thì ghi mọi lượt dò trong lúc ấy, để thấy mạng có đứng cùng không.
    const during = slow.map(([start, took]) => `câu kẹt ${start}+${took}, dò lúc ấy: ${probes.filter(([at, length]) => at + length > start && at < start + took).map(([at, length]) => `${at}+${length}`).join(" ")}`);
    const lengths = probes.map(([, length]) => length).sort((a, b) => a - b);
    done(`mở ${Math.round(opened)}; các câu ${asked.map(([, took]) => took).join(" ")}; đủ phần nền ${ready}; dò ${lengths.length} lượt, trung vị ${lengths[lengths.length >> 1]}, lớn nhất ${lengths.slice(-3).join(" ")}${during.length ? "; " + during.join("; ") : ""}`);
  } catch (error) { done(`HỎNG ${error}`); }
})();
// Lần chạy trên bản có lượt hỏi thêm. Máy macOS 15.
