// Các mảnh giao diện dùng ở nhiều trang.

import { computed, nextTick, onUnmounted, ref } from "../vendor/vue.esm-browser.prod.js";
import { refresh } from "./route.js";

/** Lời báo dành cho trình đọc màn hình; main.js giữ sẵn chỗ hiện, vì chỗ vừa mới dựng thì có thể không được đọc. */
export const spoken = ref("");
export async function say(text) {
  spoken.value = "";
  await nextTick(); // trùng lời báo trước thì vẫn đọc lại
  spoken.value = text;
}

/** Chạy lần lượt các việc theo lệnh người dùng: việc tới trong lúc bận thì chờ, thất bại thì giữ lời báo để hiện. */
export function useTask() {
  const busy = ref(false);
  const failure = ref("");
  let last = Promise.resolve();
  function run(task) {
    if (!busy.value) failure.value = "";
    busy.value = true;
    const mine = (last = last
      .then(() => task())
      .catch((problem) => (failure.value = problem.message))
      .finally(() => (busy.value = last !== mine)));
    return mine;
  }
  return { busy, failure, run };
}

/** Màn hình có khớp điều kiện `query` hay không, theo dõi cả khi người dùng đổi cỡ cửa sổ hay xoay máy. */
export function useMedia(query) {
  const media = matchMedia(query);
  const matches = ref(media.matches);
  const follow = () => (matches.value = media.matches);
  media.addEventListener("change", follow);
  onUnmounted(() => media.removeEventListener("change", follow));
  return matches;
}

/** Khung cuộn được thì phải cuộn được cả bằng bàn phím: nội dung tràn khung thì khung là một chỗ dừng của phím Tab. */
export const scrolls = {
  mounted(frame) {
    const resized = new ResizeObserver(() => {
      if (frame.scrollWidth > frame.clientWidth || frame.scrollHeight > frame.clientHeight) frame.tabIndex = 0;
      else frame.removeAttribute("tabindex");
    });
    for (const part of [frame, ...frame.children]) resized.observe(part);
  },
};

/** Chữ viết trên bảng với dấu tiếng Việt tô vàng: phần mà ViSearch tự hiểu khi người dùng gõ không dấu. */
export const Accents = {
  props: { text: { type: String, required: true } },
  setup(props) {
    const bare = (letter) => {
      const base = letter.normalize("NFD")[0].replace("đ", "d").replace("Đ", "D");
      return base === "i" && letter !== "ị" ? "ı" : base; // dấu thanh thế chỗ dấu chấm của chữ i
    };
    const letters = computed(() =>
      [...props.text].map((letter) => ({ letter, bare: /[đĐ]|\p{M}/u.test(letter.normalize("NFD")) ? bare(letter) : "" })),
    );
    return { letters };
  },
  template: `<span><template v-for="({ letter, bare }, i) in letters" :key="i"
    ><span v-if="bare" class="accent" :data-bare="bare" :style="{ '--i': i }">{{ letter }}</span
    ><template v-else>{{ letter }}</template
  ></template></span>`,
};

/** Văn bản đã chia thành mẩu, mẩu khớp được tô sáng. */
export const Marked = {
  props: { pieces: { type: Array, required: true } },
  template: `<template v-for="(piece, i) in pieces" :key="i"
    ><mark v-if="piece.hit">{{ piece.text }}</mark
    ><template v-else>{{ piece.text }}</template
  ></template>`,
};

/** Lời báo lỗi, đọc lên ngay cho người dùng trình đọc màn hình. `error` là lỗi làm cả trang không tải được. */
export const Failure = {
  props: { text: String, error: Object },
  setup: () => ({ refresh }),
  template: `
    <div v-if="text || error" class="notice bad" role="alert">
      <p>{{ text || error.message }}</p>
      <button v-if="error?.passing" class="button small" @click="refresh">Thử lại</button>
    </div>`,
};

/** Vài lựa chọn loại trừ nhau nằm cạnh nhau; nền của lựa chọn đang dùng trượt sang lựa chọn mới. */
export const Switch = {
  props: { options: { type: Array, required: true }, label: { type: String, required: true }, modelValue: null },
  emits: ["update:modelValue"],
  computed: {
    at() {
      return this.options.findIndex(([value]) => value === this.modelValue);
    },
  },
  template: `
    <div :class="['switch', { unset: at < 0 }]" role="group" :aria-label="label"
         :style="{ '--n': options.length, '--at': Math.max(at, 0) }">
      <button v-for="([value, text], i) in options" :key="i" type="button" :aria-pressed="i === at"
              @click="$emit('update:modelValue', value)">{{ text }}</button>
    </div>`,
};

/** Các thanh ngang cùng một thang đo. Mỗi dòng có tên, số, ghi chú và `size` từ 0 đến 1; nếu có `whole` thì phần nền
    nhạt dài tới đó, để so `size` với cỡ ban đầu. */
export const Bars = {
  props: { rows: { type: Array, required: true } },
  setup: () => ({ long: (part) => ({ width: `${part * 100}%` }) }),
  template: `
    <ul class="plain bars">
      <li v-for="row in rows" :key="row.name">
        <strong>{{ row.name }}</strong><span class="number">{{ row.value }}</span>
        <span class="bar">
          <span class="track" :style="long(row.whole ?? 1)"></span>
          <span v-if="row.size" class="fill" :style="long(row.size)"></span>
        </span>
        <span v-if="row.note" class="quiet">{{ row.note }}</span>
      </li>
    </ul>`,
};

/** Hộp hỏi lại trước khi làm việc không hoàn tác được. */
export const ConfirmDialog = {
  props: { title: String, action: String, keep: { type: String, default: "Giữ lại" } },
  emits: ["confirm"],
  setup(_, { expose }) {
    const dialog = ref(null);
    const open = () => {
      dialog.value.returnValue = "";
      dialog.value.showModal();
    };
    expose({ open });
    return { dialog };
  },
  template: `
    <dialog ref="dialog" class="dialog" aria-labelledby="dialog-title" aria-describedby="dialog-text"
            @close="$event.target.returnValue === 'yes' && $emit('confirm')">
      <form method="dialog">
        <h2 id="dialog-title">{{ title }}</h2>
        <p id="dialog-text"><slot /></p>
        <div class="actions">
          <button class="button" value="no">{{ keep }}</button>
          <button class="button danger" value="yes">{{ action }}</button>
        </div>
      </form>
    </dialog>`,
};

export const Pager = {
  props: { page: Number, hasMore: Boolean },
  emits: ["go"],
  template: `
    <nav v-if="page > 1 || hasMore" class="pager" aria-label="Chuyển trang">
      <button class="button" :disabled="page === 1" @click="$emit('go', page - 1)">Trang trước</button>
      <span>Trang {{ page }}</span>
      <button class="button" :disabled="!hasMore" @click="$emit('go', page + 1)">Trang sau</button>
    </nav>`,
};
