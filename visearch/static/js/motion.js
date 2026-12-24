// Chuyển động chỉ dùng để chỉ ra cái gì vừa đổi chỗ, vừa hiện ra hay vừa mất đi. Khi hiệu ứng tắt, hình
// không dời chỗ nữa mà chỉ mờ dần (lớp "calm" trong style.css).

import { computed, onUnmounted, ref, shallowRef, watch, watchEffect } from "../vendor/vue.esm-browser.prod.js";
import { storage } from "./storage.js";

const KEY = "visearch.motion";
const system = matchMedia("(prefers-reduced-motion: reduce)");
const systemOff = ref(system.matches);
const choice = ref(storage.getItem(KEY)); // "on", "off", hoặc null: theo hệ điều hành
system.addEventListener("change", () => (systemOff.value = system.matches));

/** Có cho hình dời chỗ hay không: theo người dùng nếu họ đã chọn, còn không thì theo cài đặt của máy. */
export const lively = computed({
  get: () => (choice.value ? choice.value === "on" : !systemOff.value),
  set: (on) => {
    choice.value = on ? "on" : "off";
    storage.setItem(KEY, choice.value);
  },
});
export const mutedBySystem = computed(() => !choice.value && systemOff.value);
watchEffect(() => document.documentElement.classList.toggle("calm", !lively.value));

/** Gọi `draw(t)` ở mỗi khung hình, t đi từ 0 đến 1, chậm ở hai đầu. Trả về hàm để dừng giữa chừng. */
function play(duration, draw) {
  let started;
  let frame = requestAnimationFrame(function step(now) {
    started ??= now;
    const t = Math.min((now - started) / duration, 1);
    if (t < 1) frame = requestAnimationFrame(step);
    draw(t < 0.5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2);
  });
  return () => cancelAnimationFrame(frame);
}

let stopGliding = () => {};
for (const kind of ["wheel", "touchstart", "keydown"]) {
  addEventListener(kind, () => stopGliding(), { capture: true, passive: true }); // người dùng tự cuộn thì thôi lướt
}

/** Đưa một phần tử vào giữa màn hình nếu nó chưa nằm gọn trong đó. Đích ở xa thì nhảy tới gần rồi mới lướt. */
export function glideTo(element, topMargin = 0) {
  stopGliding();
  const { top, bottom } = element.getBoundingClientRect();
  if (top >= topMargin && bottom <= innerHeight) return;
  const goal = () => {
    const box = element.getBoundingClientRect();
    const end = document.documentElement.scrollHeight - innerHeight;
    return Math.max(0, Math.min(scrollY + box.top + (box.height - innerHeight) / 2, end));
  };
  const distance = Math.max(-innerHeight, Math.min(goal() - scrollY, innerHeight));
  if (lively.value) stopGliding = play(400, (t) => scrollTo(0, goal() - distance * (1 - t)));
  else scrollTo(0, goal());
}

/** Chỗ đứng và cỡ chữ của những thứ có tên (data-moves) đang nằm trong màn hình. */
function standing() {
  const found = new Map();
  for (const element of document.querySelectorAll("[data-moves]")) {
    const { left, top, bottom } = element.getBoundingClientRect();
    const size = parseFloat(getComputedStyle(element).fontSize);
    if (bottom > 0 && top < innerHeight) found.set(element.dataset.moves, { element, left, top, size });
  }
  return found;
}

/** Mờ dần hiện lên, trừ những phần tử trong `kept`. */
function appear(element, kept) {
  if (kept.includes(element)) return;
  if (kept.some((one) => element.contains(one))) for (const child of element.children) appear(child, kept);
  else element.animate({ opacity: [0, 1] }, { duration: 150, easing: "ease-out" });
}

let moves = []; // những lượt dời chỗ của lần đổi gần nhất

/** Đổi trạng thái trang. Thứ gì có mặt trên màn hình cả trước lẫn sau thì dời từ chỗ cũ sang chỗ mới; nếu là
    trang mới (`fresh`) thì phần còn lại mờ dần hiện lên. Không dùng View Transitions của trình duyệt vì nó
    bỏ qua mọi cú bấm trong lúc chụp và thay hình. */
export async function change(update, fresh) {
  stopGliding();
  const before = standing();
  await update();
  moves.forEach((move) => move.cancel());
  moves = [];
  const kept = [];
  for (const [name, { element, left, top, size }] of standing()) {
    const old = before.get(name);
    if (!old || kept.some((one) => one.contains(element))) continue;
    const [x, y, zoom] = [old.left - left, old.top - top, Math.min(1, old.size / size)];
    const still = Math.hypot(x, y) < 1;
    if (!still && !lively.value) continue;
    kept.push(element);
    if (still) continue;
    const frames = { transform: [`translate(${x}px, ${y}px) scale(${zoom})`, "none"], transformOrigin: ["0 0", "0 0"] };
    moves.push(element.animate(frames, { duration: 240, easing: "cubic-bezier(0.2, 0, 0, 1)" }));
  }
  if (fresh) appear(document.querySelector("main"), kept);
}

/** Chờ trang mới vào chỗ: mọi thứ đã dời xong, và phông chữ đã về nên chữ không còn xô đi nữa. */
export async function settled() {
  await new Promise(requestAnimationFrame); // tới khung hình kế tiếp thì change() đã xong
  await Promise.allSettled(moves.map((move) => move.finished));
  await document.fonts.ready;
}

/** Giá trị đang hiện, đi dần tới `target` mỗi khi nó đổi; `blend(a, b, t)` trộn hai giá trị, t từ 0 đến 1. */
export function useTween(target, blend, duration = 360) {
  const shown = shallowRef(target.value);
  let stop = () => {};
  watch(target, (next) => {
    stop();
    if (!lively.value) {
      shown.value = next;
      return;
    }
    const from = shown.value;
    stop = play(duration, (t) => (shown.value = t < 1 ? blend(from, next, t) : next));
  });
  onUnmounted(() => stop());
  return shown;
}
