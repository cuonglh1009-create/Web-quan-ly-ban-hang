# Hệ thống Quản lý Kho & Bán hàng (`kho_ban_hang`)

Ứng dụng web quản lý kho hàng và bán hàng xây dựng trên **Python 3 / Flask** và **SQLite (WAL mode)**.

---

## 1. Kiến trúc hệ thống

Hệ thống được tổ chức theo mô hình **Modular Monolith**, tách biệt phần dùng chung và hai phân hệ nghiệp vụ độc lập (`module_kho`, `module_ban_hang`):

```text
Web-quan-ly-ban-hang/
├── kho_ban_hang/
│   ├── app.py              # Điểm vào Flask, cấu hình middleware & lệnh CLI
│   ├── container.py        # Quản lý kết nối SQLite & khởi tạo các thành phần theo request
│   ├── kho_gia.py          # Kho giả lập phục vụ chạy thử / kiểm thử độc lập
│   ├── chung/              # Cấu hình, kết nối CSDL, ngoại lệ, xác thực & phân quyền
│   ├── module_kho/         # Nghiệp vụ Kho (sản phẩm, lô hàng, phiếu nhập, cảnh báo)
│   ├── module_ban_hang/    # Nghiệp vụ Bán hàng (đơn hàng, khuyến mãi, thanh toán, hóa đơn)
│   ├── templates/          # Giao diện HTML (Jinja2)
│   └── static/             # Tài nguyên CSS & JavaScript
├── tests/                  # Bộ kiểm thử hệ thống
├── .env.example            # Mẫu biến môi trường
└── requirements.txt        # Thư viện phụ thuộc
```

---

## 2. Hướng dẫn cài đặt & khởi chạy

### 2.1. Yêu cầu môi trường

- **Python**: 3.11+ (khuyến nghị 3.12 – 3.14)
- **pip** để cài đặt thư viện từ `requirements.txt`

### 2.2. Cài đặt phụ thuộc

```bash
# Tạo và kích hoạt môi trường ảo (khuyến nghị)
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

# Cài đặt thư viện
pip install -r requirements.txt
```

### 2.3. Cấu hình biến môi trường

Sao chép `.env.example` thành `.env` (hoặc thiết lập trực tiếp biến môi trường trước khi chạy):

| Biến môi trường | Bắt buộc | Mặc định | Ý nghĩa |
|---|---|---|---|
| `KBH_KHOA_BI_MAT` | **Có** | *(không)* | Chuỗi bí mật dùng băm mã phiên, **tối thiểu 16 ký tự** |
| `KBH_CSDL` | Không | `kho_ban_hang.db` | Đường dẫn file SQLite |
| `KBH_COOKIE_SECURE` | Không | `0` | Đặt `1` khi chạy HTTPS (production), `0` khi dev local |
| `KBH_DUNG_KHO_GIA` | Không | `0` | Đặt `1` để dùng `KhoGia` demo thay cho kho SQLite thật |

Ví dụ thiết lập nhanh trên PowerShell:

```powershell
$env:KBH_KHOA_BI_MAT = "dev-local-secret-key-123456"
$env:KBH_CSDL = "kho_ban_hang.db"
$env:KBH_COOKIE_SECURE = "0"
$env:KBH_DUNG_KHO_GIA = "0"
```

### 2.4. Khởi tạo cơ sở dữ liệu & dữ liệu mẫu

```bash
# 1. Tạo schema CSDL (nếu chỉ muốn tạo bảng trống)
flask --app kho_ban_hang.app tao-schema

# 2. Hoặc tạo schema + nạp tài khoản & dữ liệu mẫu (khuyến nghị cho lần đầu)
flask --app kho_ban_hang.app seed
```

Lệnh `seed` sẽ yêu cầu nhập mật khẩu (tối thiểu 8 ký tự) cho 2 tài khoản:
- `nv_kho` (Nhân viên kho)
- `nv_ban_hang` (Nhân viên bán hàng)

> Nếu nâng cấp file CSDL cũ để bổ sung chỉ mục mà không mất dữ liệu:
> ```bash
> flask --app kho_ban_hang.app nang-cap-csdl
> ```

### 2.5. Chạy server

```bash
flask --app kho_ban_hang.app run --port 5000
```

Hoặc chạy trực tiếp bằng Python:

```bash
python -m kho_ban_hang.app
```

Truy cập trình duyệt tại: `http://127.0.0.1:5000`
