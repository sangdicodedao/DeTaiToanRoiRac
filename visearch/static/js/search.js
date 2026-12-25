import { computed, nextTick, onMounted, ref, watch } from "../vendor/vue.esm-browser.prod.js";
import { get } from "./api.js";
import { count, fixed, isLink, millis, percent, readable } from "./format.js";
import { go, link, pageProps, route } from "./route.js";
import { Failure, Marked, Pager, Switch, say, useFold } from "./shared.js";
import { QueryTree } from "./tree.js";

const DEFAULTS = { q: "", mode: "auto", model: "bm25", fold: "true", delta: "0", page: "1" };
const FORMULAS = { bm25: "BM25", tfidf: "TF-IDF" };
const OPTIONS = ["mode", "delta", "model", "fold"];
// Hai mốc này khớp với style.css.
const BESIDE = "(min-width: 60rem)"; // đủ rộng để đặt cây bên cạnh kết quả
const ONE_LINE = "(min-width: 40rem)"; // đủ rộng để các tùy chọn nằm trên một dòng

// Ví dụ nào cũng phải có kết quả trên bộ tài liệu mẫu.
const EXAMPLES = [
  ["toan roi rac", "Gõ không dấu vẫn tìm được “toán rời rạc”. Đã gõ dấu thì tìm đúng dấu đó."],
  ['"thư viện"', "Trong ngoặc kép: các tiếng đứng liền nhau, đúng thứ tự."],
  ["sách AND (mượn OR trả)", "Phải có “sách”, và có “mượn” hoặc “trả”."],
  ['thư AND NOT "thư viện"', "Có “thư” nhưng không có cụm “thư viện”."],
  ["kiễm~1", "Thêm ~1 sau một từ để chấp nhận gõ sai một chữ: tìm được “kiểm”, “kiếm”."],
];

/** Chỉ giữ các tham số khác mặc định để đường dẫn gọn. */
const compact = (form) => Object.fromEntries(Object.entries(form).filter(([key, value]) => value !== DEFAULTS[key]));

/** Các bước của kế hoạch theo thứ tự thực hiện: con trước, cha sau. */
const steps = (node) => [...node.children.flatMap(steps), node];

/** Bài được cộng điểm vì riêng tên bài đã thỏa truy vấn. */
const named = (hit) => hit.reasons.some((reason) => reason.title_score > 0);

/** Có từ viết gần giống, chỉ được tính một phần của một lần gặp. */
const partial = (hit) => hit.reasons.some(({ tf, df }) => tf % 1 || df % 1);

const quoted = (items) => items.map((item) => `“${item.term}”`).join(", ");

export const SearchPage = {
  components: { Failure, Marked, Pager, QueryTree, Switch },
  props: pageProps,
  title: ({ query }) => query.q?.trim() || "Tìm kiếm",
  load: ({ query }, signal) =>
    query.q?.trim() ? get("/api/search", { ...DEFAULTS, ...query }, signal) : get("/api/documents", { size: 1 }, signal),
  setup(props) {
    const input = ref(null);
    const suggestion = ref("");
    const optimized = ref(false);
    const pointed = ref(null); // bước đang được trỏ tới, trong cây hoặc trong bảng
    const working = useFold(BESIDE);
    const tuning = useFold(ONE_LINE);
    let sent = JSON.stringify(props.query);

    const params = computed(() => ({ ...DEFAULTS, ...props.query }));
    const searched = computed(() => params.value.q.trim() !== "");
    const answer = computed(() => (searched.value ? props.data : null));
    const form = ref({ ...params.value });
    const changed = computed(() => OPTIONS.filter((key) => form.value[key] !== DEFAULTS[key]).length);

    /** Trang tìm còn trống thì đặt sẵn con trỏ vào ô, trừ màn hình chạm vì bàn phím ảo sẽ che mất trang. */
    function invite() {
      if (!searched.value && !matchMedia("(pointer: coarse)").matches) input.value.focus();
    }
    // Địa chỉ đổi vì lượt tìm vừa gửi thì giữ những gì người dùng đang gõ tiếp trong ô.
    watch(() => props.query, (query) => {
      const arrived = JSON.stringify(query);
      if (arrived !== sent) form.value = { ...params.value };
      sent = arrived;
      invite();
    });

    function submit() {
      if (!form.value.q.trim()) input.value.focus();
      const query = compact({ ...form.value, page: "1" });
      sent = JSON.stringify(query);
      go("tim", "", query);
    }
    const retry = () => searched.value && submit();
    function ask(q) {
      form.value.q = q;
      submit();
    }
    function loosen() {
      form.value.delta = "1";
      submit();
    }
    const turn = (page) => go("tim", "", compact({ ...params.value, page: String(page) }));

    /** Truy vấn viết sai: bôi đen đúng ký tự sai. Máy chủ đếm theo ký tự, ô nhập đếm theo đơn vị UTF-16. */
    async function showMistake(error) {
      if ((error?.position ?? null) === null) return;
      await nextTick();
      if (form.value.q !== params.value.q) return; // đang gõ sang truy vấn khác
      const letters = [...form.value.q];
      const start = letters.slice(0, error.position).join("").length;
      input.value.focus();
      input.value.setSelectionRange(start, start + (letters[error.position]?.length ?? 0));
    }
    watch(() => props.error, showMistake);
    onMounted(() => {
      showMistake(props.error);
      invite();
    });

    const headline = computed(() => {
      const { total, results, page } = answer.value;
      if (total !== null) return `${count(total)} tài liệu khớp`;
      if (page > 1) return `Trang ${page}`;
      return results.length ? `${results.length} tài liệu sát nhất` : "Không có tài liệu nào";
    });
    const unscored = computed(() => answer.value.results.every((hit) => !hit.reasons.length)); // chỉ có vế NOT
    const expanded = computed(() => answer.value.expansions.filter((item) => item.count));
    const missing = computed(() => answer.value.expansions.filter((item) => !item.count));
    const absent = computed(() => (missing.value.length ? `Không tài liệu nào có từ ${quoted(missing.value)}.` : ""));

    /** Đọc số kết quả cho trình đọc màn hình, rồi hỏi máy chủ xem có chữ nào gõ sai không. */
    async function report(found) {
      suggestion.value = "";
      if (!found) return;
      say(`${headline.value}. ${absent.value}`);
      if (found.mode !== "ranked" || found.page > 1) return;
      const { q, fold } = params.value;
      const reply = await get("/api/suggest", { q, fold }).catch(() => null); // thiếu gợi ý thì vẫn dùng được
      if (!reply?.suggestion || answer.value !== found) return;
      suggestion.value = reply.suggestion;
      say(`Có phải bạn muốn tìm ${reply.suggestion}?`);
    }
    watch(answer, report, { immediate: true });
    const tree = computed(() => (optimized.value ? answer.value.plan_tree : answer.value.query_tree));
    const treeText = computed(() => (optimized.value ? answer.value.plan_text : answer.value.query_text));
    /** Phần tài liệu có từ cần tìm mà WAND phải chấm trọn điểm. */
    const share = computed(() => answer.value.scored / Math.max(1, answer.value.matched));

    return {
      EXAMPLES, FORMULAS, absent, answer, ask, changed, compact, count, expanded, fixed, form, headline, input, isLink, link,
      loosen, millis, named, optimized, params, partial, percent, pointed, quoted, readable, retry, route, searched, share,
      steps, submit, suggestion, tree, treeText, tuning, turn, unscored, working,
    };
  },
  template: `
    <form class="ask" role="search" @submit.prevent="submit">
      <div class="ask-line">
        <label class="visually-hidden" for="q">Nội dung cần tìm</label>
        <input id="q" ref="input" v-model="form.q" type="search" maxlength="1000" autocomplete="off" spellcheck="false"
               enterkeyhint="search" placeholder="Gõ có dấu hoặc không dấu">
        <button class="button primary">Tìm</button>
      </div>
      <details class="tune" :open="tuning" @toggle="tuning = $event.currentTarget.open">
        <summary>Tùy chọn{{ changed ? ", đã đổi " + changed + " mục" : "" }}</summary>
        <div class="options">
          <label><span>Cách tìm</span>
            <select v-model="form.mode" @change="retry">
              <option value="auto">Tự nhận biết</option>
              <option value="ranked">Sát truy vấn nhất trước</option>
              <option value="boolean">Phép AND, OR, NOT</option>
            </select>
          </label>
          <label><span>Chịu lỗi gõ</span>
            <select v-model="form.delta" @change="retry">
              <option value="0">Không</option>
              <option value="1">Sai 1 chữ</option>
              <option value="2">Sai 2 chữ</option>
            </select>
          </label>
          <label><span>Tính điểm</span>
            <select v-model="form.model" @change="retry">
              <option v-for="(name, model) in FORMULAS" :key="model" :value="model">{{ name }}</option>
            </select>
          </label>
          <label class="tick">
            <input v-model="form.fold" type="checkbox" true-value="true" false-value="false" @change="retry">
            <span>Gõ không dấu thì tìm cả từ có dấu</span>
          </label>
        </div>
      </details>
    </form>

    <main class="page" tabindex="-1" :aria-busy="route.waiting">
      <Failure :error="error" />

      <section v-if="!searched && data?.total === 0" class="empty">
        <h1>Kho chưa có tài liệu nào</h1>
        <p>Thêm tệp TXT, DOCX, PDF của bạn, hoặc nạp bộ tài liệu mẫu để dùng thử.</p>
        <a class="button primary" :href="link('tai-lieu')">Tới trang Tài liệu</a>
      </section>

      <section v-else-if="!searched" class="guide">
        <h1>Cách viết truy vấn</h1>
        <dl>
          <template v-for="[query, meaning] in EXAMPLES" :key="query">
            <dt><button type="button" class="example" @click="ask(query)">{{ query }}</button></dt>
            <dd>{{ meaning }}</dd>
          </template>
        </dl>
        <p class="quiet">AND, OR, NOT viết hoa. Hai từ đứng cạnh nhau trong truy vấn có toán tử được hiểu là AND.</p>
        <p v-if="data" class="quiet">Đang tìm trong {{ count(data.total) }} tài liệu.</p>
      </section>

      <div v-else-if="answer" class="columns">
        <section class="results">
          <div>
            <h1>{{ headline }}, <span class="quiet">trả lời trong {{ millis(answer.total_millis) }}</span></h1>
            <Transition name="fade" mode="out-in">
              <p v-if="suggestion">
                Có phải bạn muốn tìm <a class="strong" :href="link('tim', '', compact({ ...params, q: suggestion }))">{{ suggestion }}</a>?
              </p>
              <p v-else class="quiet">
                <template v-if="!answer.results.length">Đã tìm trong {{ count(answer.n_docs) }} tài liệu.</template>
                <template v-else-if="unscored">Truy vấn chỉ nêu những từ phải tránh, không có từ nào để tính điểm, nên bài thêm vào kho trước đứng trước.</template>
                <template v-else>Xếp theo điểm {{ FORMULAS[params.model] }}, trong kho {{ count(answer.n_docs) }} tài liệu.</template>
                Riêng tra chỉ mục mất {{ millis(answer.millis) }}.
              </p>
            </Transition>
            <p v-if="absent">{{ absent }}</p>
          </div>
          <details v-if="expanded.length" class="small">
            <summary>Đã tìm cả các dạng gần giống của {{ quoted(expanded) }}</summary>
            <ul class="plain">
              <li v-for="item in expanded" :key="item.term">
                <strong>{{ item.term }}</strong>: {{ item.variants.map((variant) => variant.text).join(", ") }}
                <template v-if="item.count > item.variants.length">và {{ count(item.count - item.variants.length) }} từ khác</template>
              </li>
            </ul>
          </details>

          <div v-if="!answer.results.length && answer.page > 1" class="empty">
            <p>Danh sách kết quả không dài tới trang {{ answer.page }}.</p>
            <button class="button" @click="turn(1)">Về trang đầu</button>
          </div>
          <div v-else-if="!answer.results.length" class="empty">
            <p>Thử bớt từ, bỏ ngoặc kép, hoặc tìm cả những từ viết gần giống.</p>
            <button v-if="params.delta === '0'" class="button" @click="loosen">Chấp nhận gõ sai 1 chữ</button>
          </div>
          <ol v-else class="hits">
            <li v-for="hit in answer.results" :key="hit.id" class="hit" :data-moves="'bai-' + hit.id">
              <h2 class="name" :data-moves="'ten-' + hit.id">
                <a :href="link('tai-lieu', hit.id, compact(params))"><Marked :pieces="hit.title" /></a>
              </h2>
              <p class="snippet"><Marked :pieces="hit.snippet" /></p>
              <div class="hit-foot">
                <p class="origin">
                  <a v-if="isLink(hit.source)" :href="hit.source" target="_blank" rel="noopener noreferrer">{{ readable(hit.source) }}</a>
                  <template v-else>{{ hit.source }}</template>
                </p>
                <details v-if="hit.reasons.length" class="why">
                  <summary>Điểm {{ fixed(hit.score, 2) }}, vì sao?</summary>
                  <div class="scroll">
                    <table>
                      <thead>
                        <tr>
                          <th>Từ</th><th>Số lần trong bài</th><th>Số bài có từ</th><th>Độ hiếm (idf)</th><th>Điểm góp</th>
                          <th v-if="named(hit)">Cộng vì tên bài</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr v-for="reason in hit.reasons" :key="reason.label">
                          <th scope="row">{{ reason.label }}</th>
                          <td>{{ count(reason.tf) }}</td>
                          <td>{{ count(reason.df) }}</td>
                          <td>{{ fixed(reason.idf, 2) }}</td>
                          <td>{{ fixed(reason.score, 2) }}</td>
                          <td v-if="named(hit)">{{ fixed(reason.title_score, 2) }}</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                  <p>
                    <template v-if="named(hit)">Tên bài khớp trọn truy vấn nên được cộng điểm, tính như một bài chỉ gồm tên. </template>
                    Bài dài {{ count(hit.reasons[0].length) }} âm tiết, trung bình của kho là {{ count(Math.round(answer.avgdl)) }}.
                    <template v-if="params.model === 'bm25'">Từ càng hiếm, xuất hiện càng nhiều trong bài càng ngắn thì điểm càng cao.</template>
                    <template v-else>TF-IDF lấy số lần nhân độ hiếm, không xét độ dài bài.</template>
                    <template v-if="partial(hit)"> Từ viết gần giống chỉ được tính một phần: sai dấu tính 1/2 lần, lệch một chữ tính 1/4 lần, nên số đếm có thể lẻ.</template>
                  </p>
                </details>
              </div>
            </li>
          </ol>
          <Pager v-if="answer.results.length" :page="answer.page" :has-more="answer.has_more" @go="turn" />
        </section>

        <details v-if="answer.query_tree || answer.postings" class="work" :open="working"
                 @toggle="working = $event.currentTarget.open">
          <summary><h2>{{ answer.query_tree ? "Cây truy vấn" : "Khối lượng tính toán" }}</h2></summary>
          <div v-if="answer.query_tree" class="work-body">
            <Switch v-model="optimized" label="Chọn cây" :options="[[false, 'Như bạn viết'], [true, 'Sau khi tối ưu']]" />
            <QueryTree v-model:pointed="pointed" :tree="tree" :label="(optimized ? 'Cây sau khi tối ưu: ' : 'Cây truy vấn: ') + treeText" />
            <p class="formula">{{ treeText }}</p>
            <template v-if="optimized">
              <p class="quiet">
                Số cạnh mỗi nút là số tài liệu. Vế ít tài liệu được tính trước; phép NOT được đổi thành hiệu để không phải duyệt cả {{ count(answer.n_docs) }} tài liệu.
              </p>
              <details>
                <summary>Từng bước tính</summary>
                <div class="scroll">
                  <table>
                    <thead><tr><th>Bước</th><th>Cách tính</th><th class="number">Kết quả</th><th class="number">Thời gian</th></tr></thead>
                    <tbody>
                      <tr v-for="(step, i) in steps(answer.plan_tree)" :key="i" :class="{ pointed: pointed === step }"
                          @pointerenter="pointed = step" @pointerleave="pointed = null">
                        <th scope="row">{{ step.op.toLowerCase() }} {{ step.label }}</th>
                        <td>{{ step.method }}</td>
                        <td class="number">{{ count(step.size) }}</td>
                        <td class="number">{{ millis(step.micros / 1000) }}</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </details>
            </template>
          </div>
          <div v-else class="work-body">
            <div class="meter" role="img" :aria-label="'Đã chấm ' + percent(share)">
              <span :style="{ width: share * 100 + '%' }"></span>
            </div>
            <p>
              Các từ này có {{ count(answer.postings) }} mục trong chỉ mục, {{ count(answer.matched) }} tài liệu có ít nhất một từ.
              <template v-if="share < 1">Thuật toán WAND chỉ chấm trọn điểm {{ count(answer.scored) }} tài liệu trong số đó ({{ percent(share) }}),
              phần còn lại chắc chắn không đủ điểm vào danh sách nên được bỏ qua.</template>
              <template v-else>Lần này thuật toán WAND phải chấm hết, không bỏ qua được tài liệu nào.</template>
            </p>
          </div>
        </details>
      </div>
    </main>`,
};
