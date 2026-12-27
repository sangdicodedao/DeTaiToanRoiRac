// Cây truy vấn. Mỗi nút giữ nguyên danh tính khi cây đổi, nên khi chuyển từ cây như người dùng viết sang cây
// đã tối ưu, người xem thấy từng vế dời chỗ: đó chính là các phép biến đổi mà bộ tối ưu đã làm.

import { computed } from "../vendor/vue.esm-browser.prod.js";
import { count } from "./format.js";
import { useTween } from "./motion.js";

const CELL = 8; // mọi kích thước là bội của nửa ô lưới trong style.css
const LEVEL = 9 * CELL; // khoảng cách giữa hai tầng
const NODE = 4 * CELL; // chiều cao nút
const GAP = 3 * CELL;

const SYMBOLS = { GIAO: "∩", HỢP: "∪", HIỆU: "∖", BÙ: "D ∖" };
const NAMES = { GIAO: "giao", HỢP: "hợp", HIỆU: "hiệu", BÙ: "phần bù trong D" };
// Nút của hai cây được coi là một khi cùng loại phép toán: AND thành giao, OR thành hợp, NOT thành hiệu.
const KINDS = { AND: "giao", GIAO: "giao", OR: "hợp", HỢP: "hợp", NOT: "trừ", HIỆU: "trừ", BÙ: "trừ" };

const pen = document.createElement("canvas").getContext("2d");
const snap = (value) => Math.ceil(value / (2 * CELL)) * 2 * CELL;

function textWidth(text) {
  pen.font = '600 14px "Be Vietnam Pro", "Segoe UI", sans-serif';
  return pen.measureText(text).width;
}

/** Đo một cây con: bề rộng nút, bề rộng cả cây con. */
function measure(node) {
  const children = node.children.map(measure);
  const leaf = !children.length;
  const text = SYMBOLS[node.op] ?? (leaf ? node.label : node.op);
  const tally = node.size === undefined || node.op === "BỎ QUA" ? "" : count(node.size);
  const width = snap(Math.max(textWidth(text) + 2 * CELL, NODE + CELL));
  // Số tài liệu của lá nằm dưới nút; của phép toán nằm bên phải, nên chừa đều hai bên.
  const own = leaf ? Math.max(width, snap(textWidth(tally))) : width + 2 * (tally && snap(textWidth(tally) + CELL));
  const below = children.reduce((sum, child) => sum + child.span, 0) + GAP * Math.max(children.length - 1, 0);
  return { node, children, leaf, text, tally, width, own, below, span: Math.max(own, below) };
}

/** Tọa độ các nút và các cạnh; cha nằm giữa con đầu và con cuối. */
function arrange(tree) {
  const nodes = [];
  const edges = [];
  const seen = {};
  function place(part, left, depth) {
    const kind = KINDS[part.node.op] ?? part.text;
    seen[kind] = (seen[kind] ?? 0) + 1;
    const box = {
      key: `${kind} ${seen[kind]}`, node: part.node, text: part.text, tally: part.tally, leaf: part.leaf,
      symbol: part.node.op in SYMBOLS, width: part.width, y: depth * LEVEL + NODE / 2 + CELL, opacity: 1,
    };
    nodes.push(box);
    let x = left + (part.span - part.below) / 2;
    const children = part.children.map((child) => {
      const placed = place(child, x, depth + 1);
      x += child.span + GAP;
      return placed;
    });
    const middle = children.length ? (children[0].x + children.at(-1).x) / 2 : left + part.span / 2;
    box.x = Math.min(Math.max(middle, left + part.own / 2), left + part.span - part.own / 2);
    for (const child of children) {
      edges.push({
        key: child.key, x1: box.x, y1: box.y + NODE / 2, x2: child.x, y2: child.y - NODE / 2, opacity: 1,
      });
    }
    return box;
  }
  const whole = measure(tree);
  place(whole, CELL, 0);
  return {
    nodes, edges, width: snap(whole.span + 2 * CELL), height: Math.max(...nodes.map((n) => n.y)) + NODE / 2 + 3 * CELL,
  };
}

const POSITIONS = ["x", "y", "width", "x1", "y1", "x2", "y2"];
const mix = (from, to, t) => from + (to - from) * t;

/** Trộn hai danh sách theo khóa: phần tử chung dời chỗ, phần tử mới hiện dần, phần tử cũ mờ dần. */
function blendItems(before, after, t) {
  const old = new Map(before.map((item) => [item.key, item]));
  const next = after.map((item) => {
    const was = old.get(item.key);
    old.delete(item.key);
    if (!was) return { ...item, opacity: t };
    const moved = { ...item, opacity: mix(was.opacity, 1, t) };
    for (const name of POSITIONS) if (name in item) moved[name] = mix(was[name], item[name], t);
    return moved;
  });
  const gone = [...old.values()].map((item) => ({ ...item, opacity: item.opacity * (1 - t) }));
  return [...gone, ...next];
}

const blend = (before, after, t) => ({
  nodes: blendItems(before.nodes, after.nodes, t),
  edges: blendItems(before.edges, after.edges, t),
  width: mix(before.width, after.width, t),
  height: mix(before.height, after.height, t),
});

export const QueryTree = {
  props: { tree: { type: Object, required: true }, label: { type: String, required: true }, pointed: null },
  emits: ["update:pointed"],
  setup(props) {
    const shown = useTween(computed(() => arrange(props.tree)), blend);
    const describe = (node) =>
      node.size === undefined ? "" : `${NAMES[node.op] ?? node.label}: ${count(node.size)} tài liệu`;
    return { NODE, describe, shown };
  },
  template: `
    <div v-scrolls class="tree" role="group" aria-label="Hình vẽ cây">
      <svg :style="{ width: shown.width + 'px', minWidth: shown.width * 0.7 + 'px' }"
           :viewBox="\`0 0 \${shown.width} \${shown.height}\`" role="img" :aria-label="label">
        <line v-for="edge in shown.edges" :key="edge.key" class="edge" :opacity="edge.opacity"
              :x1="edge.x1" :y1="edge.y1" :x2="edge.x2" :y2="edge.y2" />
        <g v-for="box in shown.nodes" :key="box.key" :transform="\`translate(\${box.x} \${box.y})\`" :opacity="box.opacity"
           :class="['node', { leaf: box.leaf, skipped: box.node.op === 'BỎ QUA', pointed: pointed === box.node }]"
           @pointerenter="$emit('update:pointed', box.node)" @pointerleave="$emit('update:pointed', null)">
          <title v-if="describe(box.node)">{{ describe(box.node) }}</title>
          <rect :x="-box.width / 2" :y="-NODE / 2" :width="box.width" :height="NODE" :rx="box.leaf ? 4 : NODE / 2" />
          <text dy=".35em" :class="{ symbol: box.symbol }">{{ box.text }}</text>
          <text v-if="box.leaf" class="tally" :y="NODE / 2 + 14">{{ box.tally }}</text>
          <text v-else class="tally side" :x="box.width / 2 + 6" dy=".35em">{{ box.tally }}</text>
        </g>
      </svg>
    </div>`,
};
