// So hai kiểu tải khoảng byte trên link thật: qua bộ nhớ đệm (default) và không qua (no-store), xen kẽ nhau.
const done = arguments[arguments.length - 1];
(async () => {
  let root = "";
  const middle = (list) => [...list].sort((a, b) => a - b)[list.length >> 1];
  const lines = [];
  const round = async (cache, file, first) => {
    const began = performance.now(), ends = [];
    await Promise.all([...Array(8).keys()].map(async (k) => {
      const start = first + 60000 * k;
      const reply = await fetch(`${root}words/${String(file).padStart(3, "0")}.bin`, { cache, headers: { Range: `bytes=${start}-${start + 4095}` } });
      if (reply.status !== 206 || (await reply.arrayBuffer()).byteLength !== 4096) throw new Error(`trả về ${reply.status}`);
      ends.push(performance.now() - began);
    }));
    return Math.round(Math.max(...ends));
  };
  try {
    root = "/DeTaiToanRoiRac/" + /\d{14}\//.exec(await (await fetch("/DeTaiToanRoiRac/")).text())[0];
    await round("no-store", 0, 0); // mở sẵn đường nối
    const found = { default: [], "no-store": [] };
    for (let k = 1; k <= 12; k++)
      for (const cache of k % 2 ? ["default", "no-store"] : ["no-store", "default"]) found[cache].push(await round(cache, k, cache === "default" ? 0 : 20000));
    for (const [cache, times] of Object.entries(found)) lines.push(`${cache}: trung vị ${middle(times)} ms; ${times.join(" ")}`);
    const began = performance.now();
    let sum = 0;
    for (let k = 0; k < 3e8; k++) sum = (sum + k * 7) | 0;
    lines.push(`vòng lặp đo máy: ${Math.round(performance.now() - began)} ms (${sum})`);
  } catch (error) { lines.push(`HỎNG ${error}`); }
  done(lines.join("\n"));
})();
