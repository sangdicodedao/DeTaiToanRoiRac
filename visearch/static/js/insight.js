// Tấm bảng cạnh kết quả, nơi máy trình bày cách nó vừa tính: cây truy vấn với các phép tập hợp, hoặc phần việc
// mà thuật toán WAND bỏ qua được.

import { computed, ref, watch } from "../vendor/vue.esm-browser.prod.js";
import { count, millis, percent } from "./format.js";
import { Accents, Switch } from "./shared.js";
import { QueryTree } from "./tree.js";

export const FORMULAS = { bm25: "BM25", tfidf: "TF-IDF" };

/** Các bước của kế hoạch theo thứ tự thực hiện: con trước, cha sau. */
const steps = (node) => [...node.children.flatMap(steps), node];

export const Insight = {
  components: { Accents, QueryTree, Switch },
  props: { answer: { type: Object, required: true }, model: String },
  setup(props) {
    const optimized = ref(false);
    const pointed = ref(null); // bước đang được trỏ tới, trong cây hoặc trong bảng
    watch(() => props.answer, () => (pointed.value = null));
    const tree = computed(() => (optimized.value ? props.answer.plan_tree : props.answer.query_tree));
    const text = computed(() => (optimized.value ? props.answer.plan_text : props.answer.query_text));
    /** Phần tài liệu có từ cần tìm mà WAND phải chấm trọn điểm. */
    const share = computed(() => props.answer.scored / Math.max(1, props.answer.matched));
    const variants = computed(() => props.answer.expansions.filter((item) => item.count));
    return { FORMULAS, count, millis, optimized, percent, pointed, share, steps, text, tree, variants };
  },
  template: `
    <section v-scrolls class="board work" aria-labelledby="work-title">
      <h2 id="work-title">{{ answer.query_tree ? "Cây truy vấn" : "Khối lượng tính toán" }}</h2>
      <template v-if="answer.query_tree">
        <Switch v-model="optimized" label="Chọn cây" :options="[[false, 'Như bạn viết'], [true, 'Sau khi tối ưu']]" />
        <QueryTree v-model:pointed="pointed" :tree="tree" :label="(optimized ? 'Cây sau khi tối ưu: ' : 'Cây truy vấn: ') + text" />
        <p class="formula">{{ text }}</p>
        <template v-if="optimized">
          <p class="quiet">
            Số cạnh mỗi nút là số tài liệu. Vế ít tài liệu được tính trước; phép NOT được đổi thành hiệu để không phải duyệt
            cả {{ count(answer.n_docs) }} tài liệu.
          </p>
          <details>
            <summary>Từng bước tính</summary>
            <div v-scrolls class="scroll" role="group" aria-label="Bảng từng bước tính">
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
      </template>
      <template v-else>
        <dl class="figures">
          <dt>Mục trong chỉ mục</dt><dd class="number">{{ count(answer.postings) }}</dd>
          <dt>Tài liệu có ít nhất một từ</dt><dd class="number">{{ count(answer.matched) }}</dd>
          <dt>Tài liệu phải chấm trọn điểm</dt><dd class="number">{{ count(answer.scored) }}</dd>
          <dd class="meter" aria-hidden="true"><span :style="{ width: share * 100 + '%' }"></span></dd>
        </dl>
        <p>
          <template v-if="share < 1">Thuật toán WAND chỉ chấm trọn điểm {{ percent(share) }} số tài liệu, phần còn lại chắc
            chắn không đủ điểm vào danh sách nên được bỏ qua.</template>
          <template v-else>Lần này thuật toán WAND phải chấm hết, không bỏ qua được tài liệu nào.</template>
        </p>
      </template>
      <div v-if="variants.length" class="variants">
        <h3>Đã tìm những từ này</h3>
        <dl class="variants">
          <template v-for="item in variants" :key="item.term">
            <dt>{{ item.term }}</dt>
            <dd>
              <template v-for="(variant, i) in item.variants" :key="i">{{ i ? ", " : "" }}<Accents :text="variant.text" /></template>
              <template v-if="item.count > item.variants.length"> và {{ count(item.count - item.variants.length) }} từ khác</template>
            </dd>
          </template>
        </dl>
      </div>
      <p class="quiet">
        <template v-if="answer.results.some((hit) => hit.reasons.length)">Xếp theo điểm {{ FORMULAS[model] }}. </template>Riêng
        tra chỉ mục mất {{ millis(answer.millis) }}.
      </p>
    </section>`,
};
