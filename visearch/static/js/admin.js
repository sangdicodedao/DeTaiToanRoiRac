import { computed, onUnmounted, watch } from "../vendor/vue.esm-browser.prod.js";
import { get, send } from "./api.js";
import { bytes, count, fixed, millis, percent } from "./format.js";
import { pageProps, refresh } from "./route.js";
import { Bars, Failure, useTask } from "./shared.js";

/** Tên một khoảng thời gian; hai đầu tính bằng mili giây, tới một giây trở lên thì đổi sang giây. */
function between(from, to) {
  const [size, unit] = (to ?? from) < 1000 ? [1, "ms"] : [1000, "giây"];
  return to === null ? `trên ${count(from / size)} ${unit}` : `${count(from / size)} đến ${count(to / size)} ${unit}`;
}

export const AdminPage = {
  components: { Bars, Failure },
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

    /** Mỗi thành phần: dung lượng đã nén so với dung lượng khi lưu mảng số 32 bit, trên cùng một thang đo. */
    const parts = computed(() => {
      const { bits, postings, occurrences, dictionary_bytes, n_terms } = props.data.index;
      const all = [
        ["Vị trí", bits.positions / 8, occurrences, "lần từ xuất hiện"],
        ["Danh sách tài liệu", bits.docs / 8, postings, "cặp từ và tài liệu"],
        ["Tần suất", bits.tfs / 8, postings, "cặp từ và tài liệu"],
        ["Từ điển", dictionary_bytes, n_terms, "từ"],
      ];
      const most = Math.max(...all.map(([, size, items]) => Math.max(size, items * 4)), 1);
      return all.map(([name, size, items, unit]) => {
        const plain = name === "Từ điển" ? size : items * 4; // từ điển chưa nén
        const each = `${fixed(items ? (size * 8) / items : 0, 2)} bit cho mỗi ${unit}`;
        const note = name === "Từ điển" ? `chưa nén, ${each}` : `thay cho ${bytes(plain)}, ${each}`;
        return { name, note, value: bytes(size), size: size / most, whole: plain / most };
      });
    });
    /** Số truy vấn trong từng khoảng thời gian, từ khoảng đầu tiên tới khoảng cuối cùng có truy vấn. */
    const spread = computed(() => {
      const { buckets, count: all } = props.data.timing;
      const counts = buckets.map((bucket) => bucket.count);
      const most = Math.max(...counts);
      return buckets
        .slice(counts.findIndex(Boolean), counts.findLastIndex(Boolean) + 1)
        .map(({ from, to, count: n }) => ({ name: between(from, to), value: percent(n / all), size: n / most }));
    });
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
    return { busy, bytes, compact, count, deleted, failure, millis, parts, spread };
  },
  template: `
    <main class="page" tabindex="-1">
      <h1>Quản trị</h1>
      <Failure :text="failure" :error="error" />
      <template v-if="data">
        <p v-if="!data.ready" class="notice">Đang chuẩn bị từ điển chịu lỗi gõ. Tìm kiếm vẫn dùng được, riêng tìm chịu lỗi phải đợi.</p>
        <dl class="board tiles">
          <div><dt>Tài liệu</dt><dd>{{ count(data.index.n_docs) }}</dd></div>
          <div><dt>Âm tiết</dt><dd>{{ count(data.index.n_tokens) }}</dd></div>
          <div><dt>Từ khác nhau</dt><dd>{{ count(data.index.n_terms) }}</dd></div>
          <div><dt>Tệp chỉ mục trên đĩa</dt><dd>{{ bytes(data.index.file_bytes) }}</dd></div>
        </dl>

        <div class="halves">
          <section>
            <h2>Dung lượng chỉ mục</h2>
            <p>Phần đậm là dung lượng đã nén, phần nhạt là dung lượng nếu mỗi mục chiếm một số 32 bit.</p>
            <Bars :rows="parts" />
            <p class="quiet">Tên bài có chỉ mục riêng, thêm {{ bytes(data.index.titles_file_bytes) }}.</p>
          </section>

          <section>
            <h2>Thời gian truy vấn</h2>
            <template v-if="data.timing.count">
              <p>
                Trung vị <strong>{{ millis(data.timing.median) }}</strong>, một nửa số truy vấn nằm trong khoảng
                {{ millis(data.timing.q1) }} đến {{ millis(data.timing.q3) }}, 95% xong trong {{ millis(data.timing.p95) }}.
              </p>
              <Bars class="lined" :rows="spread" />
              <p class="quiet">
                Tính cả lượt trả lời của {{ count(data.timing.count) }} truy vấn từ khi khởi
                động{{ data.timing.downloads ? ", gồm cả lúc tải phần chỉ mục mà truy vấn cần" : "" }}. Riêng phần tra chỉ
                mục có trung vị {{ millis(data.timing.index_median) }}.
              </p>
            </template>
            <p v-else>Chưa có truy vấn nào từ khi khởi động.</p>
          </section>
        </div>

        <h2>Các đoạn của chỉ mục</h2>
        <p>
          Chỉ mục đang gồm {{ data.index.segments.length }} đoạn<template v-if="data.index.segments.length">:
          {{ data.index.segments.map((s) => count(s.n_docs) + " tài liệu").join(", ") }}</template>.
          <template v-if="deleted > 0">Trong đó {{ count(deleted) }} tài liệu đã xóa, đang chờ dọn. </template>
          <span class="quiet">Tài liệu mới vào một đoạn nhỏ nên tìm được ngay, các đoạn cỡ gần nhau được gộp dần.</span>
        </p>
        <button v-if="data.index.mergeable" class="button" :disabled="busy" @click="compact">
          {{ busy ? "Đang gộp…" : "Gộp thành một đoạn" }}
        </button>
      </template>
    </main>`,
};
