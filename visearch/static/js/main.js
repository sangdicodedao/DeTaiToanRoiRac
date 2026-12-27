import { createApp, watch, watchEffect } from "../vendor/vue.esm-browser.prod.js";
import { AdminPage } from "./admin.js";
import { DocumentPage, DocumentsPage } from "./documents.js";
import { EvaluationPage, JudgingPage } from "./evaluation.js";
import { link, refresh, route, start } from "./route.js";
import { SearchPage } from "./search.js";
import { say, scrolls, spoken } from "./shared.js";

const LOADING = "Đang tải";

const TABS = new Map([
  ["tim", ["Tìm kiếm", SearchPage]],
  ["tai-lieu", ["Tài liệu", DocumentsPage]],
  ["danh-gia", ["Đánh giá", EvaluationPage]],
  ["quan-tri", ["Quản trị", AdminPage]],
]);

/** Trang ứng với một địa chỉ; địa chỉ lạ thì về trang tìm. */
function findPage({ page, argument }) {
  if (argument && page === "tai-lieu") return DocumentPage;
  if (argument && page === "danh-gia") return JudgingPage;
  return (TABS.get(page) ?? TABS.get("tim"))[1];
}

createApp({
  setup() {
    watchEffect(() => {
      if (route.view) document.title = `${route.view.title(route)} | ViSearch`;
    });
    watch(() => route.waiting, (waiting) => {
      if (waiting) say(LOADING);
      else if (spoken.value === LOADING) spoken.value = ""; // trang đã hiện, lời báo ấy không còn đúng
    });
    const toContent = () => document.querySelector("main")?.focus();
    /** Bấm lại thẻ đang mở: địa chỉ không đổi nên phải tự tải lại. */
    const reopen = (page) => link(page) === location.hash && refresh();
    return { TABS, link, reopen, route, spoken, toContent };
  },
  template: `
    <button class="button skip" @click="toContent">Tới nội dung chính</button>
    <p class="visually-hidden" role="status">{{ spoken }}</p>
    <div v-if="route.waiting" class="waiting"></div>
    <header class="board top">
      <a class="wordmark" :href="link('tim')"><img src="favicon.svg" alt=""><span>ViSearch</span></a>
      <nav aria-label="Các trang">
        <a v-for="[page, [name]] in TABS" :key="page" :href="link(page)"
           :aria-current="route.page === page ? 'page' : undefined" @click="reopen(page)">{{ name
          }}<span v-if="route.page === page" class="here" data-moves="dang-xem"></span></a>
      </nav>
    </header>
    <component :is="route.view" v-if="route.view" :key="route.page + '/' + route.argument" :argument="route.argument"
               :query="route.query" :data="route.data" :error="route.error" :returning="route.returning" />
    <footer class="bottom">
      <span>ViSearch, bài tập lớn học phần Toán rời rạc, Trường Đại học Việt Nhật, Đại học Quốc gia Hà Nội</span>
      <a href="https://github.com/sangdicodedao/DeTaiToanRoiRac">Mã nguồn</a>
    </footer>`,
}).directive("scrolls", scrolls).mount("#app");

start(findPage);
