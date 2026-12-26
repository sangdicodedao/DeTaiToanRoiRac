// Khung tìm ở đầu trang Tìm kiếm: ô nhập, gợi ý tên tài liệu, ghép điều kiện và các tùy chọn.

import { computed, nextTick, onMounted, onUnmounted, ref, watch } from "../vendor/vue.esm-browser.prod.js";
import { get } from "./api.js";
import { count } from "./format.js";
import { go } from "./route.js";
import { Accents, Switch } from "./shared.js";

const DEFAULTS = { q: "", mode: "auto", model: "bm25", fold: "true", delta: "0", page: "1" };
const OPTIONS = [
  ["mode", "Cách tìm", [["auto", "Tự nhận biết"], ["ranked", "Theo điểm"], ["boolean", "Theo điều kiện"]]],
  ["delta", "Chấp nhận gõ sai", [["0", "Không"], ["1", "1 chữ"], ["2", "2 chữ"]]],
  ["model", "Công thức điểm", [["bm25", "BM25"], ["tfidf", "TF-IDF"]]],
  ["fold", "Khi gõ không dấu", [["true", "Tìm cả từ có dấu"], ["false", "Tìm đúng như gõ"]]],
];
const CONDITIONS = [
  ["all", "Phải có", "Ví dụ: Hà Nội, hồ"],
  ["any", "Có ít nhất một", "Ví dụ: mượn, trả"],
  ["none", "Không được có", "Ví dụ: Trung Quốc"],
];
const NO_CONDITIONS = { all: "", any: "", none: "" };
const PAUSE = 120; // ngừng gõ ngần này mili giây thì mới hỏi gợi ý

/** Các tham số của một lượt tìm, điền đủ giá trị mặc định. */
export const complete = (query) => ({ ...DEFAULTS, ...query });
/** Chỉ giữ các tham số khác mặc định để đường dẫn gọn. */
export const compact = (form) => Object.fromEntries(Object.entries(form).filter(([key, value]) => value !== DEFAULTS[key]));

/** Các từ hoặc cụm từ người dùng tách bằng dấu phẩy; cụm nhiều tiếng thì đặt trong ngoặc kép. */
const items = (text) =>
  text.split(",")
    .map((part) => part.replace(/["“”()~]/g, " ").trim().replace(/\s+/g, " "))
    .filter((part) => /[\p{L}\p{N}]/u.test(part))
    .map((part) => (part.includes(" ") || ["AND", "OR", "NOT"].includes(part) ? `"${part}"` : part));

/** Viết ba ô điều kiện thành một truy vấn: phép giao của ô đầu, phép hợp của ô giữa, rồi trừ đi ô cuối. */
export function compose({ all, any, none }) {
  const either = items(any);
  const union = either.length > 1 ? [`(${either.join(" OR ")})`] : either;
  return [...items(all), ...union, ...items(none).map((item) => `NOT ${item}`)].join(" AND ");
}

const greeting = ref(true); // dấu ở tiêu đề chỉ được điền dần trong lần đầu thấy trang

export const AskForm = {
  components: { Accents, Switch },
  props: { query: Object, home: Boolean, total: Number, error: Object },
  setup(props) {
    const input = ref(null);
    const form = ref(complete(props.query));
    const opened = ref(""); // khung đang mở dưới ô tìm: "conditions", "options" hoặc không khung nào
    const conditions = ref(NO_CONDITIONS);
    const names = ref([]); // tài liệu có tên gần giống chữ đang gõ
    const pointed = ref(-1); // dòng gợi ý đang được chọn bằng phím mũi tên
    const changed = computed(() => OPTIONS.filter(([key]) => form.value[key] !== DEFAULTS[key]).length);
    const hint = computed(() => (props.total ? `Tìm trong ${count(props.total)} tài liệu` : "Gõ có dấu hoặc không dấu"));
    let sent = JSON.stringify(props.query);
    let waiting = 0;
    let asking = new AbortController();

    function forget() {
      clearTimeout(waiting);
      asking.abort();
      names.value = [];
      pointed.value = -1;
    }
    /** Phím Esc: khép gợi ý mà giữ nguyên chữ đang gõ. Không có gợi ý thì để trình duyệt xóa trắng ô như thường lệ. */
    function dismiss(event) {
      if (!names.value.length) return;
      event.preventDefault();
      forget();
    }
    /** Chữ vừa đổi. Đọc thẳng từ ô nhập vì v-model bỏ qua những chữ mà bộ gõ tiếng Việt còn đang ghép dở. */
    function type(event) {
      const q = (form.value.q = event.target.value);
      forget();
      if (q.trim().length < 2) return;
      waiting = setTimeout(async () => {
        asking = new AbortController();
        const found = await get("/api/titles", { q }, asking.signal).catch(() => []); // thiếu gợi ý thì vẫn tìm được
        if (form.value.q === q && document.activeElement === input.value) names.value = found;
      }, PAUSE);
    }
    const open = (name) => go("tai-lieu", name.id, { q: form.value.q.trim() });

    function submit() {
      const chosen = names.value[pointed.value];
      forget();
      if (chosen) return open(chosen);
      if (!form.value.q.trim()) input.value.focus();
      const query = compact({ ...form.value, page: "1" });
      sent = JSON.stringify(query);
      go("tim", "", query);
    }
    function point(step) {
      const n = names.value.length + 1; // dòng -1 là chính ô nhập
      pointed.value = ((pointed.value + 1 + step + n) % n) - 1;
    }
    function set(key, value) {
      form.value[key] = value;
      if (!props.home) submit();
    }
    const toggle = (name) => (opened.value = opened.value === name ? "" : name);
    /** Một ô điều kiện vừa đổi thì viết lại câu trong ô tìm. */
    function describe(key, text) {
      conditions.value = { ...conditions.value, [key]: text };
      form.value.q = compose(conditions.value);
    }
    // Câu trong ô tìm không còn là câu mà ba ô điều kiện viết ra thì ba ô ấy để trắng, khỏi nói hai điều khác nhau.
    watch(() => form.value.q, (q) => {
      if (q !== compose(conditions.value)) conditions.value = NO_CONDITIONS;
    });

    /** Trang tìm còn trống thì đặt sẵn con trỏ vào ô, trừ màn hình chạm vì bàn phím ảo sẽ che mất trang. */
    function invite() {
      if (props.home && !matchMedia("(pointer: coarse)").matches) input.value.focus();
    }
    // Địa chỉ đổi vì lượt tìm vừa gửi thì giữ những gì người dùng đang gõ tiếp trong ô.
    watch(() => props.query, (query) => {
      const arrived = JSON.stringify(query);
      if (arrived !== sent) form.value = complete(query);
      sent = arrived;
      forget();
      invite();
    });

    /** Truy vấn viết sai: bôi đen đúng ký tự sai. Máy chủ đếm theo ký tự, ô nhập đếm theo đơn vị UTF-16. */
    async function showMistake(error) {
      if ((error?.position ?? null) === null) return;
      await nextTick();
      if (form.value.q !== complete(props.query).q) return; // đang gõ sang truy vấn khác
      const letters = [...form.value.q];
      const start = letters.slice(0, error.position).join("").length;
      input.value.focus();
      input.value.setSelectionRange(start, start + (letters[error.position]?.length ?? 0));
    }
    watch(() => props.error, showMistake);

    // Rời trang đầu rồi quay lại thì tiêu đề hiện ra ngay với đủ dấu.
    const leave = () => (greeting.value = false);
    watch(() => props.home, (home) => home || leave());
    onUnmounted(() => props.home && leave());
    onMounted(() => {
      showMistake(props.error);
      invite();
    });

    return {
      CONDITIONS, OPTIONS, changed, conditions, describe, dismiss, forget, form, greeting, hint, input, names, open, opened, point,
      pointed, set, submit, toggle, type,
    };
  },
  template: `
    <form class="board ask" role="search" @submit.prevent="submit">
      <h1 v-if="home" :class="['motto', { greeting }]" aria-label="Gõ không dấu, tìm ra có dấu"><Accents text="Gõ không dấu, tìm ra có dấu" /></h1>
      <div class="ask-field">
        <div class="paper ask-line">
          <label class="visually-hidden" for="q">Nội dung cần tìm</label>
          <input id="q" ref="input" :value="form.q" type="search" maxlength="1000" autocomplete="off" spellcheck="false"
                 enterkeyhint="search" :placeholder="hint" role="combobox" aria-autocomplete="list" aria-controls="names"
                 :aria-expanded="names.length > 0" :aria-activedescendant="pointed < 0 ? undefined : 'name-' + pointed"
                 @input="type" @blur="forget" @keydown.esc="dismiss" @keydown.down.prevent="point(1)" @keydown.up.prevent="point(-1)">
          <button class="button primary">Tìm</button>
        </div>
        <div v-show="names.length" class="paper names">
          <p id="names-title" class="quiet small">Mở thẳng tài liệu có tên này</p>
          <ul id="names" class="plain" role="listbox" aria-labelledby="names-title">
            <li v-for="(name, i) in names" :id="'name-' + i" :key="name.id" role="option" :aria-selected="i === pointed"
                @mousedown.prevent @click="open(name)">{{ name.title }}</li>
          </ul>
        </div>
      </div>
      <div class="tools">
        <button type="button" class="toggle" :aria-expanded="opened === 'conditions'" @click="toggle('conditions')">Ghép điều kiện</button>
        <button type="button" class="toggle" :aria-expanded="opened === 'options'" @click="toggle('options')">Tùy chọn{{
          changed ? ", đã đổi " + changed + " mục" : "" }}</button>
      </div>
      <template v-if="opened === 'conditions'">
        <div class="panel">
          <label v-for="[key, name, example] in CONDITIONS" :key="key">{{ name }}
            <input :value="conditions[key]" class="paper" maxlength="300" autocomplete="off" :placeholder="example"
                   @input="describe(key, $event.target.value)">
          </label>
        </div>
        <p class="quiet small">Tách các từ bằng dấu phẩy. Truy vấn được viết dần vào ô tìm ở trên, xong thì bấm Tìm.</p>
      </template>
      <div v-if="opened === 'options'" class="panel">
        <div v-for="[key, name, values] in OPTIONS" :key="key">{{ name }}
          <Switch :label="name" :options="values" :model-value="form[key]" @update:model-value="set(key, $event)" />
        </div>
      </div>
    </form>`,
};
