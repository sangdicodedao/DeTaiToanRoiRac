// Định dạng số, dung lượng, thời gian theo kiểu Việt Nam.

const whole = new Intl.NumberFormat("vi-VN");
const decimals = [1, 2, 3].map(
  (digits) => new Intl.NumberFormat("vi-VN", { minimumFractionDigits: digits, maximumFractionDigits: digits }),
);

export const count = (value) => whole.format(value);
export const fixed = (value, digits) => decimals[digits - 1].format(value);
export const percent = (value) => (value > 0 && value < 0.0005 ? "dưới 0,1%" : `${fixed(value * 100, 1)}%`);

/** Số và đơn vị không bị tách ra hai dòng. */
const measured = (text, unit) => `${text}\u00a0${unit}`;

export function millis(value) {
  if (value >= 1000) return measured(fixed(value / 1000, 1), "giây");
  if (value >= 100) return measured(count(Math.round(value)), "ms");
  return measured(fixed(value, value < 1 ? 2 : 1), "ms");
}

export function bytes(value) {
  if (value < 1000) return measured(count(Math.round(value)), "byte");
  if (value < 1e6) return measured(fixed(value / 1e3, 1), "KB");
  return measured(fixed(value / 1e6, 1), "MB");
}

export function day(iso) {
  return new Date(iso).toLocaleDateString("vi-VN");
}

export const isLink = (source) => /^https?:\/\//.test(source);

/** Địa chỉ web viết lại cho dễ đọc: %C4%90 thành Đ, %2C thành dấu phẩy. Chỉ để hiện ra, không dùng làm đường dẫn. */
export function readable(source) {
  try {
    return decodeURIComponent(source);
  } catch {
    return source;
  }
}

/** Loại nguồn, đọc lướt danh sách là phân biệt được: WEB, hoặc đuôi tệp như PDF. */
export const kind = (source) => (isLink(source) ? "WEB" : source.split(".").at(-1).toUpperCase());

/** Nguồn viết gọn cho danh sách: tên máy chủ của địa chỉ web, hoặc tên tệp. */
export const origin = (source) => (isLink(source) ? new URL(source).hostname : source);
