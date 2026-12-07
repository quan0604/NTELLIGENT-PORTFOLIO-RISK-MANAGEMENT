/** Mã danh mục đang chọn trong hash, dạng `#/danh-muc?p=<id>`. Không có thì trả về null. */
export function portfolioIdFromHash(hash: string): string | null {
  const query = hash.split("?")[1] ?? "";
  const id = new URLSearchParams(query).get("p");
  return id !== null && id.trim() !== "" ? id : null;
}

/** Trang trong hash, bỏ phần truy vấn. `#/danh-muc?p=x` -> `danh-muc`. */
export function pageIdFromHash(hash: string): string {
  return hash.replace(/^#\/?/, "").split("?")[0];
}
