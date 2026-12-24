import { computed, onMounted, onUnmounted, ref, watch } from "../vendor/vue.esm-browser.prod.js";
import { get, send, upload } from "./api.js";
import { count, day, isLink, origin, readable } from "./format.js";
import { glideTo, settled } from "./motion.js";
import { go, link, pageProps, remember, resume } from "./route.js";
import { ConfirmDialog, Failure, Marked, Pager, say, useTask } from "./shared.js";

const BATCH = 50; // máy chủ nhận tối đa ngần này tệp mỗi lượt
const LAST_PAGE = 1e6; // máy chủ không nhận số trang lớn hơn

let lastList = {}; // trang và bộ lọc của danh sách xem gần nhất, để đọc xong một bài thì về đúng chỗ

/** Số trang ghi trong địa chỉ; gõ tay không ra số thì coi là trang đầu. */
const pageOf = ({ trang }) => Math.min(Math.max(1, Math.trunc(Number(trang)) || 1), LAST_PAGE);

// Nạp và xóa vẫn chạy tiếp khi người dùng đã sang trang khác, nên việc đang làm và lời báo nằm ngoài trang.
const { busy, failure, run } = useTask();
const nothing = () => ({ added: [], notes: [], problems: [], removed: "" });
const report = ref(nothing()); // added: số hiệu các tài liệu vừa nạp; notes, problems: câu trả lời cho từng tệp
const doing = ref("");
let files = []; // mọi tệp của đợt nạp đang chạy
let sent = 0; // đã gửi tới tệp thứ mấy, gồm cả lượt đang gửi

function begin(text) {
  doing.value = text;
  say(text);
}

/** Bỏ lời báo cũ, trừ khi việc vẫn đang chạy. */
function forget() {
  if (busy.value) return;
  report.value = nothing();
  failure.value = "";
}

function record(answers) {
  const { added, notes, problems } = report.value;
  for (const answer of answers) {
    if (answer.ok) added.push(answer.id);
    else problems.push(answer);
    if (answer.ok && answer.note) notes.push(answer);
  }
}

/** Nạp xong: về đầu danh sách, nơi có tài liệu mới. Người dùng đã rời chỗ bấm nạp thì không kéo họ về. */
async function finish(from) {
  const { added, problems } = report.value;
  const good = added.length ? `Đã thêm ${count(added.length)} tài liệu. ` : "";
  say(good + (problems.length ? `${count(problems.length)} tệp không nạp được.` : ""));
  if (added.length && location.hash === from) await go("tai-lieu");
}

const progress = () =>
  sent === files.length && sent <= BATCH
    ? `Đang nạp ${count(sent)} tệp…`
    : `Đang nạp ${count(sent)} trên ${count(files.length)} tệp…`;

async function sendAll() {
  let done = 0;
  try {
    while (done < files.length) {
      const batch = files.slice(done, done + BATCH);
      sent = done + batch.length;
      begin(progress());
      record(await upload(batch));
      done = sent;
    }
  } catch (problem) {
    const left = files.length - done;
    throw new Error(`${problem.message} Còn ${count(left)} tệp chưa nạp, hãy chọn lại những tệp đó.`);
  } finally {
    files = [];
    sent = 0;
  }
}

/** Nạp các tệp vừa chọn hay vừa thả. Đang nạp dở thì chúng xếp vào cuối hàng. */
function take(chosen) {
  const queued = files.length > 0;
  files.push(...chosen);
  if (sent) doing.value = progress();
  if (queued || !chosen.length) return;
  const from = location.hash;
  run(async () => {
    await sendAll();
    await finish(from);
  });
}

export const DocumentsPage = {
  components: { ConfirmDialog, Failure, Pager },
  props: pageProps,
  title: () => "Tài liệu",
  load: ({ query }, signal) => {
    lastList = query;
    return get("/api/documents", { page: pageOf(query), title: query.ten ?? "" }, signal);
  },
  setup(props) {
    const name = ref("");
    const dragging = ref(false);
    const doomed = ref(null);
    const dialog = ref(null);
    const page = computed(() => pageOf(props.query));
    const tally = computed(() => {
      const { ten } = props.query;
      return `${count(props.data.total)} tài liệu${ten ? ` có tên chứa “${ten}”` : ""}`;
    });
    watch(() => props.query.ten, (ten) => (name.value = ten ?? ""), { immediate: true });
    watch(() => props.data, (data) => data && props.query.ten && say(tally.value));

    /** Địa chỉ của trang thứ `to`, giữ nguyên bộ lọc. */
    const listAt = (to, { ten } = props.query) => ({ ...(ten && { ten }), ...(to > 1 && { trang: String(to) }) });
    function filter() {
      forget();
      go("tai-lieu", "", listAt(1, { ten: name.value.trim() }));
    }
    function turn(to) {
      forget();
      go("tai-lieu", "", listAt(to));
    }

    const choose = (event) => {
      forget();
      take([...event.target.files]);
      event.target.value = "";
    };
    const holdsFiles = (event) => event.dataTransfer.types.includes("Files");
    // Nghe trên cả cửa sổ: thả trượt ra ngoài khung thì trình duyệt cũng không bỏ trang này để mở tệp.
    const onDrag = {
      dragover(event) {
        if (!holdsFiles(event)) return;
        event.preventDefault();
        dragging.value = true;
      },
      dragleave(event) {
        if (!event.relatedTarget) dragging.value = false; // ra hẳn khỏi cửa sổ
      },
      drop(event) {
        if (!holdsFiles(event)) return;
        event.preventDefault();
        dragging.value = false;
        forget();
        const chosen = [];
        for (const item of event.dataTransfer.items) {
          const entry = item.webkitGetAsEntry?.();
          if (entry?.isDirectory) {
            const message = "là một thư mục. Hãy mở ra rồi chọn các tệp bên trong.";
            report.value.problems.push({ name: entry.name, message });
          } else if (item.kind === "file") chosen.push(item.getAsFile());
        }
        take(chosen);
      },
    };
    onMounted(() => Object.entries(onDrag).forEach(([kind, react]) => addEventListener(kind, react)));
    onUnmounted(() => {
      Object.entries(onDrag).forEach(([kind, react]) => removeEventListener(kind, react));
      forget();
    });

    function samples() {
      forget();
      const from = location.hash;
      run(async () => {
        begin("Đang nạp bộ tài liệu mẫu…");
        record(await send("POST", "/api/documents/samples"));
        await finish(from);
      });
    }

    function askDelete(row) {
      if (busy.value) return;
      doomed.value = row;
      dialog.value.open();
    }
    function remove() {
      forget();
      const { id, title } = doomed.value;
      const from = location.hash;
      const next = props.data.documents.length > 1 ? page.value : page.value - 1; // trang vừa hết bài thì lùi lại
      run(async () => {
        begin("Đang xóa…");
        await send("DELETE", `/api/documents/${id}`);
        report.value.removed = title;
        say(`Đã xóa “${title}” khỏi kho.`);
        if (location.hash === from) await go("tai-lieu", "", listAt(next));
      });
    }

    return {
      askDelete, busy, choose, count, day, dialog, doing, doomed, dragging, failure, filter, link, name, origin, page, remove,
      report, samples, tally, turn,
    };
  },
  template: `
    <main class="page" tabindex="-1">
      <h1>Tài liệu trong kho<span v-if="data" class="quiet">, {{ tally }}</span></h1>
      <label :class="['drop', { over: dragging, busy }]" data-moves="cho-tha">
        <input class="visually-hidden" type="file" multiple accept=".txt,.docx,.pdf" @change="choose">
        <strong>{{ dragging ? "Thả tệp vào đây" : busy ? doing : "Chọn tệp để thêm" }}</strong>
        <span v-if="busy" class="quiet">Chọn hay thả thêm tệp thì chúng được nạp tiếp sau đó.</span>
        <span v-else class="quiet">hoặc kéo tệp vào đây. Nhận TXT, DOCX và PDF chọn được chữ, không phải ảnh quét. Mỗi tệp tối đa 50 MB.</span>
      </label>
      <Failure :text="failure" :error="error" />
      <div class="reports">
        <p v-if="report.added.length">Đã thêm {{ count(report.added.length) }} tài liệu, tìm được ngay.</p>
        <p v-for="item in report.notes" :key="item.id"><strong>{{ item.name }}</strong> {{ item.note }}</p>
        <p v-if="report.removed">Đã xóa “{{ report.removed }}” khỏi kho.</p>
        <p v-for="(item, i) in report.problems" :key="i" class="bad">
          <strong>{{ item.name }}</strong> {{ item.message }}
          <a v-if="item.id" :href="link('tai-lieu', item.id)">Mở bản đã có</a>
        </p>
      </div>

      <template v-if="data && (data.total || query.ten)">
        <form class="inline" role="search" data-moves="o-loc" @submit.prevent="filter">
          <label for="filter">Lọc theo tên</label>
          <input id="filter" v-model="name" class="grow" type="search">
          <button class="button">Lọc</button>
        </form>
        <p v-if="!data.total">Thử gõ ngắn hơn, có dấu hay không dấu đều được.</p>
        <div v-else-if="!data.documents.length" class="empty">
          <p>Danh sách không dài tới trang {{ count(page) }}.</p>
          <button class="button" @click="turn(1)">Về trang đầu</button>
        </div>
        <template v-else>
          <table class="wide">
            <thead><tr><th>Tên</th><th class="extra">Nguồn</th><th class="extra">Ngày thêm</th><th class="number extra">Số ký tự</th><th></th></tr></thead>
            <tbody>
              <tr v-for="row in data.documents" :key="row.id" :class="{ fresh: report.added.includes(row.id) }" :data-moves="'dong-' + row.id">
                <th scope="row"><a class="name" :href="link('tai-lieu', row.id)" :data-moves="'ten-' + row.id">{{ row.title }}</a></th>
                <td class="origin extra">{{ origin(row.source) }}</td>
                <td class="extra">{{ day(row.added_at) }}</td>
                <td class="number extra">{{ count(row.n_chars) }}</td>
                <td class="number"><button class="button small" :aria-disabled="busy" @click="askDelete(row)">Xóa<span class="visually-hidden"> {{ row.title }}</span></button></td>
              </tr>
            </tbody>
          </table>
          <Pager :page="page" :has-more="data.has_more" @go="turn" />
        </template>
      </template>
      <div v-else-if="data" class="empty">
        <p>Kho chưa có tài liệu nào. Thêm tệp của bạn ở trên, hoặc nạp bộ tài liệu mẫu để dùng thử.</p>
        <button class="button primary" :disabled="busy" @click="samples">Nạp tài liệu mẫu</button>
      </div>

      <ConfirmDialog ref="dialog" title="Xóa tài liệu này?" action="Xóa tài liệu" @confirm="remove">
        “{{ doomed?.title }}” sẽ bị bỏ khỏi kho và khỏi kết quả tìm kiếm. Việc này không hoàn tác được.
      </ConfirmDialog>
    </main>`,
};

const BAR = 80; // chiều cao thanh nút dính ở đầu trang đọc, thêm một dòng chữ

/** Toàn văn một tài liệu, tô sáng các chỗ khớp; lề phải ghi vị trí của từng chỗ trong bài. */
export const DocumentPage = {
  components: { Failure, Marked },
  props: pageProps,
  title: ({ data }) => data?.title ?? "Tài liệu",
  load: ({ argument, query }, signal) => get(`/api/documents/${argument}`, query, signal),
  setup(props) {
    const heading = ref(null);
    const text = ref(null);
    const current = ref(0);
    const places = ref([]); // chỗ khớp thứ i nằm ở phần nào của bài, từ 0 đến 1
    const tall = ref(false); // bài dài hơn một màn hình thì mới cần vạch lề
    const scrolled = ref(false); // tên bài đã cuộn khuất nên thanh nút phải nhắc lại
    const marks = () => [...text.value.querySelectorAll("mark")];

    function measure() {
      const { top, height } = text.value.getBoundingClientRect();
      tall.value = height > innerHeight;
      places.value = marks().map((mark) => (mark.getBoundingClientRect().top - top) / height);
    }
    /** Đánh dấu chỗ khớp đang xem, và ghi lại để tải lại hay quay lại trang thì vẫn ở chỗ đó. */
    function point(index) {
      const all = marks();
      all[current.value].classList.remove("current");
      current.value = (index + all.length) % all.length;
      all[current.value].classList.add("current");
      remember({ match: current.value });
      return all[current.value];
    }
    const select = (index) => glideTo(point(index), BAR);
    /** Bấm vào lề: tới chỗ khớp gần điểm bấm nhất. */
    function pick(event) {
      const { top, height } = event.currentTarget.getBoundingClientRect();
      const wanted = (event.clientY - top) / height;
      const distances = places.value.map((place) => Math.abs(place - wanted));
      select(distances.indexOf(Math.min(...distances)));
    }

    const resized = new ResizeObserver(measure);
    const passed = new IntersectionObserver(([{ isIntersecting }]) => (scrolled.value = !isIntersecting), {
      rootMargin: `-${BAR}px 0px 0px`,
    });
    watch(text, async (element) => {
      if (!element) return;
      resized.observe(element);
      passed.observe(heading.value);
      if (!marks().length) return;
      const seen = props.returning ? history.state?.match : undefined;
      if (seen !== undefined) return point(seen);
      await settled(); // để tên bài về tới đầu trang rồi mới lướt xuống chỗ khớp
      if (text.value) select(0);
    });
    onUnmounted(() => {
      resized.disconnect();
      passed.disconnect();
    });

    const back = computed(() =>
      props.query.q
        ? { text: "Về kết quả", address: link("tim", "", props.query) }
        : { text: "Về danh sách", address: link("tai-lieu", "", lastList) },
    );
    return { back, current, day, heading, isLink, pick, places, readable, resume, scrolled, select, tall, text };
  },
  template: `
    <main class="page reading" tabindex="-1">
      <div :class="['reading-bar', { scrolled }]">
        <a class="button" :href="back.address" @click="resume">{{ back.text }}</a>
        <span class="reminder extra" aria-hidden="true">{{ data?.title }}</span>
        <div v-if="places.length" class="steps">
          <span class="quiet" role="status"><span class="extra">Chỗ khớp </span>{{ current + 1 }} trên {{ places.length }}</span>
          <button class="button" @click="select(current - 1)">Trước</button>
          <button class="button" @click="select(current + 1)">Sau</button>
        </div>
      </div>
      <Failure :error="error" />
      <article v-if="data">
        <h1 ref="heading" class="name" :data-moves="'ten-' + argument">{{ data.title }}</h1>
        <p class="origin">
          <a v-if="isLink(data.source)" :href="data.source" target="_blank" rel="noopener noreferrer">{{ readable(data.source) }}</a>
          <template v-else>{{ data.source }}</template>, thêm ngày {{ day(data.added_at) }}
        </p>
        <div ref="text" class="full-text"><Marked :pieces="data.text" /></div>
      </article>
      <div v-if="tall && places.length > 1" class="margin" title="Vị trí các chỗ khớp trong bài" @click="pick">
        <span v-for="(place, i) in places" :key="i" :class="{ current: i === current }" :style="{ top: place * 100 + '%' }"></span>
      </div>
    </main>`,
};
