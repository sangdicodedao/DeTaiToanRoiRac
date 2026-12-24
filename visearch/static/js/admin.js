import { computed, onUnmounted, watch } from "../vendor/vue.esm-browser.prod.js";
import { get, send } from "./api.js";
import { bytes, count, fixed, millis, percent } from "./format.js";
import { pageProps, refresh } from "./route.js";
import { Failure, useTask } from "./shared.js";

export const AdminPage = {
  components: { Failure },
  props: pageProps,
  title: () => "Quản trị",
  load: (_, signal) => get("/api/stats", {}, signal),
  setup(props) {
    const { busy, failure, run } = useTask();
    const compact = () =>
      run(async () => {
        await send("POST", "/api/compact");
        await refresh();
      });

    /** Mỗi thành phần: dung lượng nén, số bit mỗi mục, và dung lượng nếu lưu mảng số 32 bit. */
    const parts = computed(() => {
      const { bits, postings, occurrences, dictionary_bytes, n_terms } = props.data.index;
      const row = (name, meaning, size, items, plain) => ({
        name, meaning, size, plain, perItem: items ? (size * 8) / items : 0,
      });
      return [
        row("Vị trí", "một mục là một lần từ xuất hiện", bits.positions / 8, occurrences, occurrences * 4),
        row("Danh sách tài liệu", "một mục là một cặp từ và tài liệu", bits.docs / 8, postings, postings * 4),
        row("Tần suất", "một mục là một cặp từ và tài liệu", bits.tfs / 8, postings, postings * 4),
        row("Từ điển", "một mục là một từ, chưa nén", dictionary_bytes, n_terms, null),
      ];
    });
    const largest = computed(() => Math.max(...parts.value.map((part) => part.size), 1));
    const busiest = computed(() => Math.max(...props.data.timing.buckets.map((bucket) => bucket.count)));
    /** Tài liệu đã xóa còn nằm trong các đoạn cho tới lần gộp kế tiếp. */
    const deleted = computed(() => {
      const { segments, n_docs } = props.data.index;
      return segments.reduce((sum, segment) => sum + segment.n_docs, 0) - n_docs;
    });

    // Từ điển đang dựng thì hai giây sau hỏi lại, tính từ lúc câu trả lời trước đã về.
    let timer = 0;
    watch(() => props.data, (data) => {
      clearTimeout(timer);
      if (data?.ready === false) timer = setTimeout(refresh, 2000);
    }, { immediate: true });
    onUnmounted(() => clearTimeout(timer));
    return { busiest, busy, bytes, compact, count, deleted, failure, fixed, largest, millis, parts, percent };
  },
  template: `
    <main class="page" tabindex="-1">
      <h1>Quản trị</h1>
      <Failure :text="failure" :error="error" />
      <template v-if="data">
        <p v-if="!data.ready" class="notice">Đang chuẩn bị từ điển chịu lỗi gõ. Tìm kiếm vẫn dùng được, riêng tìm chịu lỗi phải đợi.</p>

        <h2>Chỉ mục</h2>
        <p>
          {{ count(data.index.n_docs) }} tài liệu, {{ count(data.index.n_tokens) }} âm tiết,
          {{ count(data.index.n_terms) }} từ khác nhau. Tệp chỉ mục trên đĩa: <strong>{{ bytes(data.index.file_bytes) }}</strong>,
          thêm {{ bytes(data.index.titles_file_bytes) }} cho chỉ mục riêng của tên bài.
        </p>
        <div class="scroll">
          <table class="wide bars">
            <thead>
              <tr><th>Thành phần</th><th class="extra"></th><th class="number">Dung lượng</th><th class="number">Bit mỗi mục</th><th class="number">Nếu không nén</th></tr>
            </thead>
            <tbody>
              <tr v-for="part in parts" :key="part.name">
                <th scope="row">{{ part.name }}<small class="quiet">{{ part.meaning }}</small></th>
                <td class="bar extra"><span :style="{ width: (part.size / largest) * 100 + '%' }"></span></td>
                <td class="number">{{ bytes(part.size) }}</td>
                <td class="number">{{ fixed(part.perItem, 2) }}</td>
                <td class="number">{{ part.plain === null ? "" : bytes(part.plain) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p>
          Chỉ mục đang gồm {{ data.index.segments.length }} đoạn<template v-if="data.index.segments.length">:
          {{ data.index.segments.map((s) => count(s.n_docs) + " tài liệu").join(", ") }}</template>.
          <template v-if="deleted > 0">Trong đó {{ count(deleted) }} tài liệu đã xóa, đang chờ dọn. </template>
          <span class="quiet">Tài liệu mới vào một đoạn nhỏ, các đoạn cỡ gần nhau được gộp dần. Không nén nghĩa là mỗi mục chiếm một số 32 bit.</span>
        </p>
        <button v-if="data.index.segments.length > 1" class="button" :disabled="busy" @click="compact">
          {{ busy ? "Đang gộp…" : "Gộp thành một đoạn" }}
        </button>

        <h2>Thời gian truy vấn</h2>
        <template v-if="data.timing.count">
          <p>
            Trung vị <strong>{{ millis(data.timing.median) }}</strong>, một nửa số truy vấn nằm trong khoảng
            {{ millis(data.timing.q1) }} đến {{ millis(data.timing.q3) }}, 95% xong trong {{ millis(data.timing.p95) }}.
            <span class="quiet">Tính cả lượt trả lời của {{ count(data.timing.count) }} truy vấn từ khi khởi động. Riêng phần tra chỉ mục có trung vị {{ millis(data.timing.index_median) }}.</span>
          </p>
          <table class="wide bars">
            <thead><tr><th>Mili giây</th><th></th><th class="number">Số truy vấn</th><th class="number">Tỷ lệ</th></tr></thead>
            <tbody>
              <tr v-for="{ from, to, count: n } in data.timing.buckets" :key="from">
                <th scope="row">{{ to === null ? "trên " + from : from + " đến " + to }}</th>
                <td class="bar"><span v-if="n" :style="{ width: (n / busiest) * 100 + '%' }"></span></td>
                <td class="number">{{ count(n) }}</td>
                <td class="number">{{ percent(n / data.timing.count) }}</td>
              </tr>
            </tbody>
          </table>
        </template>
        <p v-else>Chưa có truy vấn nào từ khi khởi động.</p>
      </template>
    </main>`,
};
