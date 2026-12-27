import { computed, ref, watch } from "../vendor/vue.esm-browser.prod.js";
import { ApiError, get, send } from "./api.js";
import { count, fixed, percent } from "./format.js";
import { glideTo } from "./motion.js";
import { go, link, pageProps, refresh, resume } from "./route.js";
import { ConfirmDialog, Failure, Marked, Switch, say, useTask } from "./shared.js";
import { storage } from "./storage.js";

const GRADES = [
  [0, "0. Không liên quan"],
  [1, "1. Có liên quan"],
  [2, "2. Rất liên quan"],
];
const ENOUGH = 50; // ít truy vấn hơn thì điểm trung bình còn dao động nhiều
const NAME_KEY = "visearch.annotator";
const savedName = () => (storage.getItem(NAME_KEY) ?? "").trim();

/** Các truy vấn mà người này chưa gán nhãn nào, tìm vòng từ sau truy vấn ở vị trí `at`. */
const untouched = (topics, person, at) =>
  [...topics.slice(at + 1), ...topics.slice(0, Math.max(at, 0))].filter((topic) => !(person in topic.judged));

function verdict(kappa) {
  if (kappa >= 0.8) return "rất cao";
  if (kappa >= 0.6) return "khá cao";
  if (kappa >= 0.4) return "trung bình";
  return "thấp, nên thống nhất lại tiêu chí";
}

/** Mỗi dòng một truy vấn, phần sau dấu | là mô tả. */
function parseTopics(text) {
  return text.split("\n").flatMap((line, i) => {
    const [query, ...rest] = line.split("|").map((part) => part.trim());
    const description = rest.join(" | ");
    if ([...query].length > 500) throw new Error(`Dòng ${i + 1} dài quá 500 ký tự.`);
    if ([...description].length > 2000) throw new Error(`Mô tả ở dòng ${i + 1} dài quá 2.000 ký tự.`);
    return query ? [{ query, description }] : [];
  });
}

const draft = ref(""); // truy vấn đang soạn, vẫn còn đó khi qua trang Tìm kiếm thử rồi quay lại

export const EvaluationPage = {
  components: { ConfirmDialog, Failure },
  props: pageProps,
  title: () => "Đánh giá",
  load: async (_, signal) => {
    const [topics, report] = await Promise.all([
      get("/api/topics", {}, signal),
      get("/api/evaluation", { k: 10 }, signal),
    ]);
    return { topics, report };
  },
  setup(props) {
    const name = ref(savedName());
    const nameField = ref(null);
    const draftField = ref(null);
    const outcome = ref("");
    const doomed = ref(null);
    const dialog = ref(null);
    const { busy, failure, run } = useTask();
    watch(name, (value) => storage.setItem(NAME_KEY, value));

    const person = computed(() => name.value.trim());
    // Truy vấn đang gán dở đứng trước, rồi tới những truy vấn chưa động tới, kể từ sau truy vấn xa nhất đã gán.
    const left = computed(() => {
      const { topics, report } = props.data;
      const furthest = topics.map((topic) => person.value in topic.judged).lastIndexOf(true);
      return [
        ...report.unfinished.filter((row) => row.annotator === person.value).map((row) => row.topic_id),
        ...untouched(topics, person.value, furthest).map((topic) => topic.id),
      ];
    });
    function progress(topic, annotator, n) {
      const { unfinished } = props.data.report;
      const row = unfinished.find((row) => row.topic_id === topic.id && row.annotator === annotator);
      return `${annotator}: ${count(n)} nhãn${row ? `, còn thiếu ${count(row.left)}` : ""}`;
    }
    function begin() {
      if (!person.value) nameField.value.focus();
      else if (left.value.length) go("danh-gia", left.value[0]);
    }

    function add() {
      if (busy.value) return;
      outcome.value = "";
      run(async () => {
        const topics = parseTopics(draft.value);
        if (!topics.length) return draftField.value.focus();
        const { added, existing } = await send("POST", "/api/topics", topics);
        draft.value = "";
        const told = [added && `Đã thêm ${count(added)} truy vấn`, existing && `${count(existing)} truy vấn đã có sẵn`];
        outcome.value = `${told.filter(Boolean).join(", ")}.`;
        say(outcome.value);
        await refresh();
      });
    }
    const askDelete = (topic) => {
      doomed.value = topic;
      dialog.value.open();
    };
    const remove = () =>
      run(async () => {
        outcome.value = "";
        await send("DELETE", `/api/topics/${doomed.value.id}`);
        say(`Đã xóa truy vấn “${doomed.value.query}”.`);
        await refresh();
      });
    return {
      ENOUGH, add, askDelete, begin, busy, count, dialog, doomed, draft, draftField, failure, fixed, left, link, name, nameField,
      outcome, percent, person, progress, remove, verdict,
    };
  },
  template: `
    <main class="page" tabindex="-1">
      <h1>Đánh giá chất lượng tìm kiếm</h1>
      <p>
        Hai người gán nhãn độc lập cho cùng một bộ truy vấn, mỗi người chỉ thấy nhãn của chính mình. Với mỗi truy vấn, danh sách
        cần gán gồm 10 kết quả đầu của mọi hệ thống, đã xáo trộn.
      </p>
      <Failure :text="failure" :error="error" />
      <div v-if="data" class="columns">
        <form v-if="data.topics.length" class="board side sheet" @submit.prevent="begin">
          <h2>Gán nhãn</h2>
          <label for="annotator">Tên người gán nhãn</label>
          <input id="annotator" ref="nameField" v-model="name" class="paper" maxlength="50" autocomplete="off" placeholder="Ví dụ: An">
          <button v-if="left.length" class="button primary">Bắt đầu gán nhãn</button>
          <p v-if="person" class="quiet">{{
            left.length ? "Còn " + count(left.length) + " truy vấn " + person + " chưa gán xong." : person + " đã gán đủ các truy vấn."
          }}</p>
        </form>

        <div class="list">
          <section>
            <h2>Kết quả</h2>
            <p v-if="!data.report.n_topics">Chưa truy vấn nào có tài liệu được gán là liên quan, nên chưa tính được độ đo.</p>
            <template v-else>
              <div v-scrolls class="scroll" role="group" aria-label="Bảng kết quả">
                <table class="wide">
                  <thead>
                    <tr><th>Hệ thống</th><th class="number">Precision<wbr>@10</th><th class="number">MAP</th>
                        <th class="number">nDCG<wbr>@10</th><th class="number">Top 10 đã có nhãn</th></tr>
                  </thead>
                  <tbody>
                    <tr v-for="row in data.report.systems" :key="row.system">
                      <th scope="row">{{ row.system }}<small v-if="row.missing" class="bad">Thiếu kết quả của {{ count(row.missing) }} truy vấn nên bị tính 0 điểm ở đó. Hãy chạy lại trên đủ bộ truy vấn.</small></th>
                      <td class="number">{{ fixed(row.precision, 3) }}</td>
                      <td class="number">{{ fixed(row.map, 3) }}</td>
                      <td class="number">{{ fixed(row.ndcg, 3) }}</td>
                      <td class="number">{{ percent(row.judged_ratio) }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <p class="quiet">
                Trung bình trên {{ data.report.n_topics }} truy vấn, {{ count(data.report.n_judgments) }} nhãn. Tài liệu chưa có nhãn bị tính là không liên quan.
              </p>
              <p v-for="pair in data.report.agreement" :key="pair.a + pair.b">
                Kappa của {{ pair.a }} và {{ pair.b }}: <strong>{{ fixed(pair.kappa, 3) }}</strong>
                trên {{ count(pair.count) }} tài liệu cùng gán, mức đồng thuận {{ verdict(pair.kappa) }}.
              </p>
              <p v-if="!data.report.agreement.length" class="quiet">Cần nhãn của người thứ hai để tính kappa.</p>
              <a class="button" href="/api/judgments.csv" download>Tải bảng nhãn (CSV)</a>
            </template>
          </section>

          <section>
            <div>
              <h2>Truy vấn</h2>
              <p class="quiet">Đang có {{ count(data.topics.length) }}{{ data.topics.length < ENOUGH ? ", nên có ít nhất " + ENOUGH + " để điểm trung bình ổn định" : "" }}.</p>
            </div>
            <ul v-if="data.topics.length" class="plain rows">
              <li v-for="topic in data.topics" :key="topic.id">
                <a class="name" :href="link('danh-gia', topic.id)">{{ topic.query }}</a>
                <p class="origin facts">
                  <span v-for="(n, person) in topic.judged" :key="person">{{ progress(topic, person, n) }}</span>
                  <span v-if="!Object.keys(topic.judged).length">chưa có nhãn</span>
                </p>
                <button class="button small bare" @click="askDelete(topic)">Xóa<span class="visually-hidden"> {{ topic.query }}</span></button>
              </li>
            </ul>
            <form class="field add-topics" @submit.prevent="add">
              <label for="draft">Thêm truy vấn, mỗi dòng một truy vấn. Có thể thêm mô tả sau dấu gạch đứng ( | ).</label>
              <textarea id="draft" ref="draftField" v-model="draft" rows="3" placeholder="cách trồng lúa nước | Bài phải nói về kỹ thuật trồng, không chỉ nhắc tên cây lúa"></textarea>
              <button class="button" :aria-disabled="busy">Thêm truy vấn</button>
              <p v-if="outcome">{{ outcome }}</p>
            </form>
          </section>
        </div>
      </div>

      <ConfirmDialog ref="dialog" title="Xóa truy vấn này?" action="Xóa truy vấn" @confirm="remove">
        “{{ doomed?.query }}” và mọi nhãn đã gán cho nó sẽ mất. Việc này không hoàn tác được.
      </ConfirmDialog>
    </main>`,
};

/** Gán mức liên quan cho các tài liệu của một truy vấn. */
export const JudgingPage = {
  components: { Failure, Marked, Switch },
  props: pageProps,
  title: ({ data }) => (data ? `Gán nhãn “${data.topic.query}”` : "Gán nhãn"),
  load: async ({ argument }, signal) => {
    const topics = await get("/api/topics", {}, signal);
    const at = topics.findIndex((topic) => String(topic.id) === argument);
    if (at < 0) throw new ApiError("Truy vấn này không còn trong danh sách.");
    const annotator = savedName();
    const pool = annotator ? await get(`/api/topics/${argument}/pool`, { annotator }, signal) : [];
    return { topic: topics[at], annotator, pool, next: untouched(topics, annotator, at)[0] };
  },
  setup(props) {
    const name = ref("");
    const pool = ref([]);
    watch(() => props.data, (data) => {
      // `saved`: nhãn máy chủ đang giữ, `sending`: các lượt gửi còn dở, `problem`: vì sao nhãn chưa lưu được
      pool.value = (data?.pool ?? []).map((item) => ({ ...item, saved: item.grade, sending: Promise.resolve(), problem: "" }));
    }, { immediate: true });
    const graded = computed(() => pool.value.filter((item) => item.grade !== null).length);
    const failure = computed(() => {
      const unsaved = pool.value.filter((item) => item.problem);
      return unsaved.length ? `Nhãn của ${count(unsaved.length)} tài liệu chưa được lưu. ${unsaved[0].problem}` : "";
    });

    const begin = () => {
      storage.setItem(NAME_KEY, name.value.trim());
      refresh();
    };
    /** Hiện nhãn ngay. Các lượt gửi của một tài liệu nối đuôi nhau để máy chủ giữ đúng nhãn bấm sau cùng; máy
        chủ không nhận thì trả lại nhãn mà nó đang giữ. */
    function grade(item, value) {
      const { topic, annotator } = props.data;
      item.grade = value;
      item.problem = "";
      const mine = (item.sending = item.sending.then(async () => {
        try {
          await send("PUT", `/api/topics/${topic.id}/judgments`, { doc_id: item.id, annotator, grade: value });
          item.saved = value;
        } catch (problem) {
          item.problem = problem.message;
        }
        if (item.sending === mine) item.grade = item.saved;
      }));
    }
    /** Phím 0, 1, 2 gán nhãn cho tài liệu đang chọn rồi chuyển sang tài liệu kế tiếp. */
    function shortcut(event, item) {
      if (!["0", "1", "2"].includes(event.key) || event.ctrlKey || event.metaKey || event.altKey) return;
      event.preventDefault();
      const next = event.currentTarget.nextElementSibling;
      grade(item, Number(event.key));
      if (!next) return;
      next.focus({ preventScroll: true });
      glideTo(next);
    }
    return { GRADES, begin, count, failure, grade, graded, link, name, pool, resume, shortcut };
  },
  template: `
    <main class="page" tabindex="-1">
      <a class="button" :href="link('danh-gia')" @click="resume">Về danh sách truy vấn</a>
      <h1 v-if="error" class="visually-hidden">Không mở được truy vấn</h1>
      <Failure :text="failure" :error="error" />
      <template v-if="data">
        <h1>Gán nhãn cho “{{ data.topic.query }}”</h1>
        <p v-if="data.topic.description">{{ data.topic.description }}</p>
        <form v-if="!data.annotator" class="inline" @submit.prevent="begin">
          <label for="annotator">Tên người gán nhãn</label>
          <input id="annotator" v-model="name" class="grow" maxlength="50" pattern=".*\\S.*" required autocomplete="off">
          <button class="button primary">Bắt đầu gán nhãn</button>
        </form>
        <p v-else-if="!pool.length">Không hệ thống nào tìm được tài liệu cho truy vấn này.</p>
        <template v-else>
          <div class="field judging-progress">
            <span role="status">{{ data.annotator }} đã gán {{ graded }} trên {{ pool.length }} tài liệu.</span>
            <div class="meter"><span :style="{ width: (graded / pool.length) * 100 + '%', minWidth: graded ? '' : 0 }"></span></div>
          </div>
          <p class="quiet">Thứ tự đã được xáo trộn.<span class="extra"> Khi một tài liệu đang được chọn, có thể bấm phím 0, 1, 2.</span></p>
          <ol class="plain pool">
            <li v-for="item in pool" :key="item.id" tabindex="0" @keydown="shortcut($event, item)">
              <h2 class="name"><a :href="link('tai-lieu', item.id, { q: data.topic.query, mode: 'ranked' })" target="_blank">{{ item.title }}</a></h2>
              <p class="snippet"><Marked :pieces="item.snippet" /></p>
              <Switch :options="GRADES" :label="'Mức liên quan của ' + item.title" :model-value="item.grade"
                      @update:model-value="grade(item, $event)" />
              <p v-if="item.problem" class="bad">Nhãn vừa bấm chưa được lưu, hãy gán lại.</p>
            </li>
          </ol>
          <p class="quiet">{{ graded < pool.length ? "Còn " + count(pool.length - graded) + " tài liệu chưa gán." : "Đã gán đủ." }}</p>
          <a v-if="data.next" :class="['button', { primary: graded === pool.length }]" :href="link('danh-gia', data.next.id)">Truy vấn kế tiếp: “{{ data.next.query }}”</a>
          <a v-else class="button primary" :href="link('danh-gia')">Về danh sách truy vấn</a>
        </template>
      </template>
    </main>`,
};
