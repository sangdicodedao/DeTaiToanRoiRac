// Nơi nhớ lựa chọn của người dùng. Trình duyệt cấm lưu trữ thì chỉ nhớ được tới lúc đóng trang.

function open() {
  try {
    return localStorage; // bị cấm thì đọc tới tên này là ném lỗi
  } catch {
    const kept = new Map();
    return { getItem: (key) => kept.get(key) ?? null, setItem: (key, value) => kept.set(key, value) };
  }
}

export const storage = open();
