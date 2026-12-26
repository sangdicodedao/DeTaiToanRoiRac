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
  return `${Math.round(performance.now() - began)} ms (${/[\d,.]+ \S+$/.exec(one(".results h1").innerText)?.[0]})`;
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
        probes.push(`${Math.round(began - opened)}+${Math.round(performance.now() - began)}`);
        await sleep(200);
      }
    })();
    const first = await ask("chien tranh the gioi");
    over = true; await watching;
    const others = [];
    for (const q of ["Hồ Chí Minh", '"đại học quốc gia"', "sách AND (mượn OR trả)", "bai tho ve me"]) others.push(await ask(q));
    await until(async () => (await (await fetch("/api/stats")).json()).ready);
    done(`mở ${Math.round(opened)}; câu đầu ${first}; dò ${probes.slice(0, 14).join(" ")}; các câu sau ${others.join(", ")}; đủ phần nền ${Math.round(performance.now())}`);
  } catch (error) { done(`HỎNG ${error}`); }
})();
