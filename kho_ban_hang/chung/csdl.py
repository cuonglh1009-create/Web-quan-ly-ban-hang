# === repositories/giao_dich.py ===
import sqlite3


def ket_noi(duong_dan: str) -> sqlite3.Connection:
    conn = sqlite3.connect(duong_dan, timeout=5, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.create_function("chuan_hoa", 1, chuan_hoa, deterministic=True)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


class GiaoDich:
    def __init__(self, ket_noi_db: sqlite3.Connection):
        self.ket_noi_db = ket_noi_db

    def __enter__(self):
        self.ket_noi_db.execute("BEGIN IMMEDIATE")
        return self.ket_noi_db

    def __exit__(self, loai_loi, loi, vet_loi):
        try:
            if loai_loi is None:
                self.ket_noi_db.commit()
            else:
                self.ket_noi_db.rollback()
        except Exception:
            self.ket_noi_db.rollback()
            raise


# === repositories/migrations.py ===
"""Nâng chỉ mục an toàn, chạy trên CSDL mới hoặc qua CLI có sao lưu."""

CHI_MUC = [
    "CREATE INDEX IF NOT EXISTS idx_don_nhan_vien_ngay ON don_hang(ma_nv,ngay_lap DESC,ma_don DESC)",
    "CREATE INDEX IF NOT EXISTS idx_don_ngay ON don_hang(ngay_lap DESC,ma_don DESC)",
    "CREATE INDEX IF NOT EXISTS idx_don_trang_thai_ngay ON don_hang(trang_thai,ngay_lap DESC,ma_don DESC)",
    "CREATE INDEX IF NOT EXISTS idx_don_khach_ngay ON don_hang(ma_kh,ngay_lap DESC,ma_don DESC)",
    "CREATE INDEX IF NOT EXISTS idx_phieu_trang_thai_ngay ON phieu_nhap(trang_thai,ngay_nhap DESC,ma_phieu DESC)",
    "CREATE INDEX IF NOT EXISTS idx_ct_phieu_lo ON chi_tiet_phieu_nhap(ma_lo,ma_phieu)",
]


def nang_cap_chi_muc(db):
    with GiaoDich(db):
        db.execute("CREATE TABLE IF NOT EXISTS kbh_migrations (ma TEXT PRIMARY KEY, thoi_diem TEXT NOT NULL)")
        for sql in CHI_MUC:
            db.execute(sql)
        db.execute("INSERT OR IGNORE INTO kbh_migrations VALUES ('20261121_read_indexes',datetime('now'))")


# === repositories/phan_trang.py ===
"""Contract phân trang tùy chọn; lời gọi cũ vẫn nhận danh sách."""
from math import ceil
from .loi_va_enum import DuLieuKhongHopLeError


def doc_phan_trang(args):
    if "page" not in args and "page_size" not in args:
        return None, 20
    try:
        page = int(args.get("page", 1))
        size = int(args.get("page_size", 20))
        if page < 1 or not 1 <= size <= 100:
            raise ValueError
    except (TypeError, ValueError):
        raise DuLieuKhongHopLeError("Trang phải từ 1; số dòng mỗi trang từ 1 đến 100.", "page")
    return page, size


def lay_trang(db, sql, params=(), page=1, page_size=20):
    if type(page) is not int or page < 1 or type(page_size) is not int or not 1 <= page_size <= 100:
        raise DuLieuKhongHopLeError("Thông tin phân trang không hợp lệ.", "page")
    # SQL là câu đọc cố định do repository xây dựng, không nhận SQL từ người dùng.
    count_sql = sql.rsplit("ORDER BY", 1)[0] if "ORDER BY" in sql else sql
    with_snapshot = not db.in_transaction
    if with_snapshot:
        db.execute("BEGIN")
    try:
        total = db.execute("SELECT COUNT(*) FROM (" + count_sql + ") AS ds", params).fetchone()[0]
        pages = max(1, ceil(total / page_size))
        page = min(page, pages)
        rows = db.execute(sql + " LIMIT ? OFFSET ?", [*params, page_size, (page-1)*page_size]).fetchall()
        return {"items": [dict(row) for row in rows], "total": total, "page": page,
                "page_size": page_size, "pages": pages}
    finally:
        if with_snapshot:
            db.rollback()  # Kết thúc snapshot chỉ đọc, không tác động giao dịch của caller.


# === repositories/tim_kiem.py ===
import unicodedata


def chuan_hoa(value):
    value = unicodedata.normalize("NFD", str(value or "").casefold().replace("đ", "d"))
    return " ".join("".join(c for c in value if not unicodedata.combining(c)).split())
