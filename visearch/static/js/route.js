// Địa chỉ dạng #/trang/đối-số?tham=số, nhờ vậy nút Quay lại và việc chép đường dẫn dùng được.
// Mỗi lần địa chỉ đổi: tải dữ liệu của trang mới trong lúc trang cũ vẫn dùng được, rồi đổi hình một lần.
// Mỗi trang là một thành phần Vue có thêm hai hàm: load(địa chỉ, signal) và title(route).

import { nextTick, shallowReactive } from "../vendor/vue.esm-browser.prod.js";
import { change } from "./motion.js";

const PATIENCE = 150; // chờ lâu hơn ngần này mili giây thì hiện thanh báo đang tải

/** Trang đang hiện. `returning`: người dùng quay lại một trang đã xem, nên giữ nguyên chỗ đang đọc. */
export const route = shallowReactive({
  view: null, page: "", argument: "", query: {}, data: null, error: null, returning: false, waiting: false,
});

/** Thuộc tính mà khung truyền cho mọi trang. */
export const pageProps = { argument: String, query: Object, data: null, error: null, returning: Boolean };

const places = new Map(); // địa chỉ → chỗ cuộn tới khi xem lần cuối
let shown = null; // địa chỉ của trang đang hiện
let findPage = null;
let loading = null;
let resuming = false;
let saving = 0;

function parse(hash) {
  const [path, search = ""] = hash.slice(1).split("?", 2);
  const [, page, argument = ""] = path.split("/");
  return { page: page || "tim", argument, query: Object.fromEntries(new URLSearchParams(search)) };
}

export function link(page, argument = "", query = {}) {
  const search = new URLSearchParams(query).toString();
  return `#/${page}${argument === "" ? "" : `/${argument}`}${search ? `?${search}` : ""}`;
}

export function go(page, argument = "", query = {}) {
  const address = link(page, argument, query);
  if (address === location.hash) return refresh();
  location.hash = address;
}

/** Tải lại dữ liệu của trang đang xem, không đổi chỗ đang đọc. Đang trên đường sang trang khác thì thôi. */
export const refresh = () => (location.hash === shown ? show(scrollY) : undefined);

/** Lượt đổi trang kế tiếp trả người dùng về đúng chỗ đang đọc dở, như nút Quay lại của trình duyệt. */
export const resume = () => {
  resuming = true;
};

/** Ghi thêm vào mục hiện tại của lịch sử, để tải lại hay quay lại trang thì đọc ra được từ history.state. */
export const remember = (more) => history.replaceState({ ...history.state, ...more }, "");

function savePlace() {
  if (location.hash !== shown) return; // đang chờ trang khác, chỗ cuộn này là của trang cũ
  places.set(shown, scrollY);
  remember({ y: scrollY });
}

/** Phần tử đang giữ bàn phím vừa biến mất, hoặc là nút lật trang nằm lại ở cuối trang cũ: chuyển tới đường
    dẫn vừa mở (khi quay lại) hoặc đầu trang mới. */
function refocus(fresh) {
  const main = document.querySelector("main");
  const holder = document.activeElement;
  const left = fresh && main.contains(holder) && !holder.closest("form");
  if (holder !== document.body && !left) return;
  const opened = route.returning && [...main.querySelectorAll("a")].find((a) => a.hash === shown);
  (opened || main).focus({ preventScroll: true });
}

async function show(place) {
  loading?.abort();
  const { signal } = (loading = new AbortController());
  const { hash } = location;
  const address = parse(hash);
  const view = findPage(address);
  const slow = setTimeout(() => (route.waiting = true), PATIENCE);
  let data = null;
  let error = null;
  try {
    data = await view.load(address, signal);
  } catch (problem) {
    error = problem;
  } finally {
    clearTimeout(slow);
  }
  if (signal.aborted) return; // người dùng đã đi tiếp sang trang khác
  await change(async () => {
    Object.assign(route, address, { view, data, error, returning: place !== undefined, waiting: false });
    await nextTick();
    scrollTo(0, place ?? 0);
    if (shown !== null) refocus(place === undefined);
    shown = hash;
  }, hash !== shown);
  savePlace();
}

export function start(find) {
  findPage = find;
  history.scrollRestoration = "manual";
  addEventListener("scroll", () => {
    clearTimeout(saving);
    saving = setTimeout(savePlace, 120);
  }, { passive: true });
  addEventListener("hashchange", () => {
    clearTimeout(saving);
    places.set(shown, scrollY); // lúc này trang cũ vẫn đang hiện
    const known = resuming || history.state !== null; // mục mới trong lịch sử chưa có trạng thái
    resuming = false;
    show(known ? places.get(location.hash) ?? history.state?.y : undefined);
  });
  return show(history.state?.y);
}
