import { computed, ref, watch } from "../vendor/vue.esm-browser.prod.js";
import { get } from "./api.js";
import { AskForm, compact, complete } from "./ask.js";
import { count, fixed, isLink, millis, origin } from "./format.js";
import { Insight } from "./insight.js";
import { go, link, pageProps, route } from "./route.js";
import { Bars, Failure, Marked, Pager, say, useMedia } from "./shared.js";
import { storage } from "./storage.js";

const BESIDE = "(min-width: 64rem)"; // đủ rộng để đặt bảng cạnh kết quả, khớp với style.css
const RECENT_KEY = "visearch.recent";
const RECENT = 6; // số truy vấn gần đây được nhớ

// Ví dụ nào cũng phải có kết quả trên bộ tài liệu mẫu. Phần đứng giữa hai dấu _ là chỗ khớp.
const EXAMPLES = [
  ["toan roi rac", "Gõ không dấu vẫn ra _toán rời rạc_. Đã gõ dấu thì tìm đúng dấu đó."],
  ['"thư viện"', "Trong ngoặc kép: hai tiếng phải đứng liền nhau, như trong thẻ _thư viện_."],
  ["sách AND (mượn OR trả)", "Phải có _sách_, và có _mượn_ hoặc _trả_."],
  ['thư AND NOT "thư viện"', "Có _thư_ nhưng không có cụm “thư viện”."],
  ["kiễm~1", "Thêm ~1 để chấp nhận sai một chữ: ra _kiểm_, _kiếm_."],
  ["th*ng", "Dấu * thay cho những chữ không nhớ: ra _tháng_, _thông_, _thống_."],
].map(([query, meaning]) => [query, meaning.split("_").map((text, i) => ({ text, hit: i % 2 === 1 }))]);

/** Mỗi từ góp bao nhiêu điểm cho bài này. Tên bài thỏa trọn truy vấn thì có thêm một dòng. */
function shares({ reasons, same_title: same }) {
  const bonus = reasons.reduce((sum, reason) => sum + reason.title_score, 0);
  const most = Math.max(bonus, ...reasons.map((reason) => reason.score));
  const row = (name, score, note) => ({ name, note, value: fixed(score, 2), size: score / most });
  return [
    ...reasons.map(({ label, score, tf, df, idf }) =>
      row(label, score, `${count(tf)} lần trong bài, ${count(df)} bài có từ này, idf ${fixed(idf, 2)}`)),
    ...(bonus > 0 && same ? [row("Tên bài trùng khít truy vấn", bonus, "tính như một bài chỉ gồm tên, nhân đôi")] : []),
    ...(bonus > 0 && !same ? [row("Tên bài khớp trọn truy vấn", bonus, "tính như một bài chỉ gồm tên")] : []),
  ];
}

/** Có từ viết gần giống, chỉ được tính một phần của một lần gặp. */
const partial = (hit) => hit.reasons.some(({ tf, df }) => tf % 1 || df % 1);

const quoted = (items) => items.map((item) => `“${item.term}”`).join(", ");

/** Những truy vấn đã nhớ từ lần trước; dữ liệu cũ đọc không ra thì coi như chưa nhớ gì. */
function remembered() {
  try {
    return JSON.parse(storage.getItem(RECENT_KEY)).filter((query) => typeof query === "string").slice(0, RECENT);
  } catch {
    return [];
  }
}

const recent = ref(remembered());
function keep(queries) {
  recent.value = queries;
  storage.setItem(RECENT_KEY, JSON.stringify(queries));
}

export const SearchPage = {
  components: { AskForm, Bars, Failure, Insight, Marked, Pager },
  props: pageProps,
  title: ({ query }) => query.q?.trim() || "Tìm kiếm",
  load: ({ query }, signal) =>
    query.q?.trim() ? get("/api/search", complete(query), signal) : get("/api/documents", { size: 1 }, signal),
  setup(props) {
    const suggestion = ref("");
    const beside = useMedia(BESIDE);
    const params = computed(() => complete(props.query));
    const searched = computed(() => params.value.q.trim() !== "");
    const answer = computed(() => (searched.value ? props.data : null));
    const total = computed(() => (searched.value ? props.data?.n_docs : props.data?.total));
    /** Địa chỉ của lượt tìm này sau khi đổi vài tham số. */
    const again = (more) => link("tim", "", compact({ ...params.value, ...more }));
    const turn = (page) => go("tim", "", compact({ ...params.value, page: String(page) }));

    const headline = computed(() => {
      const { total: all, results, page } = answer.value;
      if (all !== null) return `${count(all)} tài liệu khớp`;
      if (page > 1) return `Trang ${page}`;
      return results.length ? `${results.length} tài liệu sát nhất` : "Không có tài liệu nào";
    });
    const explained = computed(() => answer.value.query_tree || answer.value.postings);
    const unscored = computed(() => answer.value.results.every((hit) => !hit.reasons.length)); // chỉ có vế NOT
    const missing = computed(() => answer.value.expansions.filter((item) => !item.count));
    const absent = computed(() => (missing.value.length ? `Không tài liệu nào có từ ${quoted(missing.value)}.` : ""));

    /** Ghi nhớ truy vấn, đọc số kết quả cho trình đọc màn hình, rồi hỏi máy chủ xem có chữ nào gõ sai không. */
    async function report(found) {
      suggestion.value = "";
      if (!found) return;
      const { q, fold } = params.value;
      if (found.results.length) keep([q, ...recent.value.filter((old) => old !== q)].slice(0, RECENT));
      say(`${headline.value}. ${absent.value}`);
      if (found.mode !== "ranked" || found.page > 1) return;
      const reply = await get("/api/suggest", { q, fold }).catch(() => null); // thiếu gợi ý thì vẫn dùng được
      if (!reply?.suggestion || answer.value !== found) return;
      suggestion.value = reply.suggestion;
      say(`Có phải bạn muốn tìm ${reply.suggestion}?`);
    }
    watch(answer, report, { immediate: true });

    return {
      EXAMPLES, absent, again, answer, beside, compact, count, explained, fixed, headline, isLink, keep, link, millis, origin,
      params, partial, recent, route, searched, shares, suggestion, total, turn, unscored,
    };
  },
  template: `
    <AskForm :query="query" :home="!searched" :total="total" :error="error" />

    <main class="page" tabindex="-1" :aria-busy="route.waiting">
      <h1 v-if="error && searched" class="visually-hidden">Chưa tìm được</h1>
      <Failure :error="error" />

      <section v-if="!searched && data?.total === 0" class="empty">
        <h2>Kho chưa có tài liệu nào</h2>
        <p>Thêm tệp TXT, DOCX, PDF của bạn, hoặc nạp bộ tài liệu mẫu để dùng thử.</p>
        <a class="button primary" :href="link('tai-lieu')">Tới trang Tài liệu</a>
      </section>

      <div v-else-if="!answer" class="start">
        <section>
          <h2>Cách viết truy vấn</h2>
          <ul class="plain examples">
            <li v-for="[example, meaning] in EXAMPLES" :key="example">
              <a class="example" :href="link('tim', '', { q: example })">{{ example }}</a>
              <span><Marked :pieces="meaning" /></span>
            </li>
          </ul>
          <p class="quiet small">AND, OR, NOT viết hoa. Khi có toán tử hoặc dấu *, hai từ đứng cạnh nhau được hiểu là AND.</p>
        </section>
        <section v-if="recent.length" class="recent">
          <h2>Bạn vừa tìm</h2>
          <ul class="plain">
            <li v-for="old in recent" :key="old"><a :href="link('tim', '', { q: old })">{{ old }}</a></li>
          </ul>
          <button class="button small" @click="keep([])">Xóa danh sách này</button>
        </section>
      </div>

      <div v-else class="columns">
        <section class="results">
          <div>
            <h1>{{ headline }}, <span class="quiet">trả lời trong {{ millis(answer.total_millis) }}</span></h1>
            <p v-if="suggestion">Có phải bạn muốn tìm <a class="strong" :href="again({ q: suggestion, page: '1' })">{{ suggestion }}</a>?</p>
            <p v-if="unscored && answer.results.length" class="quiet">Truy vấn chỉ nêu những từ phải tránh, không có từ nào để tính điểm, nên bài thêm vào kho trước đứng trước.</p>
            <p v-if="absent">{{ absent }}</p>
          </div>
          <details v-if="!beside && explained" class="fold">
            <summary>{{ answer.query_tree ? "Xem cây truy vấn" : "Xem khối lượng tính toán" }}</summary>
            <Insight :answer="answer" :model="params.model" />
          </details>

          <div v-if="!answer.results.length && answer.page > 1" class="empty">
            <p>Danh sách kết quả không dài tới trang {{ answer.page }}.</p>
            <button class="button" @click="turn(1)">Về trang đầu</button>
          </div>
          <div v-else-if="!answer.results.length" class="empty">
            <p>Thử bớt từ, bỏ ngoặc kép, hoặc tìm cả những từ viết gần giống.</p>
            <a v-if="params.delta === '0'" class="button" :href="again({ delta: '1' })">Chấp nhận gõ sai 1 chữ</a>
          </div>
          <ol v-else class="hits">
            <li v-for="hit in answer.results" :key="hit.id" class="hit" :data-moves="'bai-' + hit.id">
              <h2 class="name" :data-moves="'ten-' + hit.id">
                <a :href="link('tai-lieu', hit.id, compact(params))"><Marked :pieces="hit.title" /></a>
              </h2>
              <p class="snippet"><Marked :pieces="hit.snippet" /></p>
              <div class="hit-foot">
                <details v-if="hit.reasons.length" class="why">
                  <summary>Vì sao {{ fixed(hit.score, 2) }} điểm</summary>
                  <Bars :rows="shares(hit)" />
                  <p>
                    Bài dài {{ count(hit.reasons[0].length) }} âm tiết, trung bình của kho là {{ count(Math.round(answer.avgdl)) }}.
                    Chỉ số idf đo độ hiếm: càng ít bài có từ này thì càng lớn.
                    <template v-if="params.model === 'bm25'">BM25 cho điểm cao khi từ hiếm xuất hiện nhiều lần trong một bài ngắn.</template>
                    <template v-else>TF-IDF lấy số lần nhân với idf, không xét độ dài bài.</template>
                    <template v-if="partial(hit)"> Từ viết gần giống chỉ được tính một phần: sai dấu tính 1/2 lần, lệch một chữ tính 1/4 lần, nên số đếm có thể lẻ.</template>
                  </p>
                </details>
                <p class="origin">
                  <a v-if="isLink(hit.source)" :href="hit.source" target="_blank" rel="noopener noreferrer">{{ origin(hit.source) }}</a>
                  <template v-else>{{ hit.source }}</template>
                </p>
              </div>
            </li>
          </ol>
          <Pager v-if="answer.results.length" :page="answer.page" :has-more="answer.has_more" @go="turn" />
        </section>
        <Insight v-if="beside && explained" :answer="answer" :model="params.model" />
      </div>
    </main>`,
};
