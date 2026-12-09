document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("form-dang-nhap");
  const error = document.getElementById("loi");
  const submit = form.querySelector(".submit");
  const retry = document.getElementById("thu-lai");
  const passwordInput = document.getElementById("mat-khau");
  const passwordToggle = document.getElementById("hien-mat-khau");
  let ready = false;
  let busy = false;

  if (passwordToggle && passwordInput) {
    passwordToggle.addEventListener("click", () => {
      const show = passwordInput.type === "password";
      passwordInput.type = show ? "text" : "password";
      passwordToggle.textContent = show ? "Ẩn" : "Hiện";
      passwordToggle.setAttribute("aria-label", show ? "Ẩn mật khẩu" : "Hiện mật khẩu");
    });
  }

  function showError(text) {
    error.textContent = text;
    error.hidden = !text;
  }

  async function connect() {
    ready = false;
    submit.disabled = true;
    retry.hidden = true;
    showError("");
    submit.firstElementChild.textContent = "Đang kết nối…";
    try {
      const phien = await Api.get('/api/xac-thuc/phien');
      Api.csrf = phien.csrf_token;
      Api.phien = phien;
      ready = true;
      submit.disabled = false;
      submit.firstElementChild.textContent = "Đăng nhập";
    } catch (_) {
      showError("Chưa kết nối được hệ thống. Vui lòng thử lại.");
      retry.hidden = false;
    }
  }

  retry.addEventListener("click", connect);
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (!ready || busy) return;
    busy = true;
    submit.disabled = true;
    submit.firstElementChild.textContent = "Đang đăng nhập…";
    showError("");
    try {
      const result = await Api.post("/api/xac-thuc/dang-nhap", {
        ten_dang_nhap: form.elements.ten_dang_nhap.value.trim(),
        mat_khau: form.elements.mat_khau.value,
      });
      location.assign(result.trang_chu);
    } catch (e) {
      showError(e.thong_bao || "Không kết nối được máy chủ. Vui lòng thử lại.");
    } finally {
      busy = false;
      submit.disabled = false;
      submit.firstElementChild.textContent = "Đăng nhập";
    }
  });
  connect();
});
