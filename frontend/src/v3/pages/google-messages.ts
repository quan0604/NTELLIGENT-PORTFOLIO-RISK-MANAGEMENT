export const GOOGLE_LINKED_SUCCESS_MESSAGE = "Đã liên kết tài khoản Google thành công.";

export function googleLoginErrorMessage(code: string | null | undefined): string | null {
  if (!code) return null;
  if (code === "cancelled") {
    return "Bạn đã hủy đăng nhập bằng Google.";
  }
  if (code === "email_registered_with_password") {
    return "Email này đã được đăng ký bằng mật khẩu. Vui lòng đăng nhập bằng email và mật khẩu, sau đó có thể liên kết Google trong trang Hồ sơ.";
  }
  return "Không thể đăng nhập bằng Google. Vui lòng thử lại.";
}

export function googleLinkErrorMessage(code: string | null | undefined): string | null {
  if (!code) return null;
  if (code === "cancelled") {
    return "Bạn đã hủy liên kết tài khoản Google.";
  }
  if (code === "email_mismatch") {
    return "Email Google phải trùng với email tài khoản IPRM hiện tại.";
  }
  if (code === "google_already_used") {
    return "Tài khoản Google này đã được liên kết với tài khoản khác.";
  }
  return "Không thể liên kết tài khoản Google. Vui lòng thử lại.";
}
