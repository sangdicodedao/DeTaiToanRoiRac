// Gọi máy chủ. Mọi thất bại đều thành ApiError có thông điệp tiếng Việt để hiện thẳng cho người dùng.

export class ApiError extends Error {
  /** `position`: chỗ viết sai trong truy vấn. `passing`: lỗi nhất thời, thử lại thì có thể được. */
  constructor(message, { position = null, passing = false } = {}) {
    super(message);
    Object.assign(this, { position, passing });
  }
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(path, options);
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new ApiError("Không kết nối được tới máy chủ. Hãy kiểm tra ViSearch còn đang chạy.", { passing: true });
  }
  if (response.status === 204) return null;
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const passing = response.status >= 500;
    throw new ApiError(body?.message ?? "Máy chủ trả về lỗi.", { position: body?.position, passing });
  }
  return body;
}

export function get(path, params = {}, signal = undefined) {
  const query = new URLSearchParams(params).toString();
  return request(query ? `${path}?${query}` : path, { signal });
}

export function send(method, path, body = undefined) {
  const options = { method };
  if (body !== undefined) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(body);
  }
  return request(path, options);
}

export function upload(files) {
  const form = new FormData();
  for (const file of files) form.append("files", file);
  return request("/api/documents", { method: "POST", body: form });
}
