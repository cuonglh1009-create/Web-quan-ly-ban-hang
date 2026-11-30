# === repositories/ban_hang/khach_hang_repository.py ===
from datetime import date
from ..chung.csdl import lay_trang
from ..chung.csdl import chuan_hoa

from kho_ban_hang.module_ban_hang.domain import KhachHang, KhachThuong, KhachVIP


class KhachHangRepository:
    def __init__(self, ket_noi_db):
        self.db = ket_noi_db

    def tim_theo_ma(self, ma_kh) -> KhachHang | None:
        r = self.db.execute("SELECT * FROM khach_hang WHERE ma_kh=?", (ma_kh,)).fetchone()
        if r is None:
            return None
        args = (r["ma_kh"], r["ho_ten"], r["so_dien_thoai"], r["dia_chi"], r["diem_tich_luy"])
        if r["hang"] == "VIP":
            return KhachVIP(*args, ngay_len_hang=date.fromisoformat(r["ngay_len_hang"])
                            if r["ngay_len_hang"] else None)
        return KhachThuong(*args)

    def luu(self, kh: KhachHang) -> None:
        vip = kh.la_vip
        self.db.execute(
            """INSERT INTO khach_hang(ma_kh,ho_ten,so_dien_thoai,dia_chi,diem_tich_luy,hang,ngay_len_hang)
               VALUES (?,?,?,?,?,?,?)
               ON CONFLICT(ma_kh) DO UPDATE SET ho_ten=excluded.ho_ten,
                 so_dien_thoai=excluded.so_dien_thoai, dia_chi=excluded.dia_chi,
                 diem_tich_luy=excluded.diem_tich_luy""",   # hạng chỉ đổi qua nang_hang_vip
            (kh.ma_kh, kh.ho_ten, kh.so_dien_thoai, kh.dia_chi, kh.diem_tich_luy,
             "VIP" if vip else "THUONG",
             kh.ngay_len_hang.isoformat() if vip and kh.ngay_len_hang else None))

    def nang_hang_vip(self, ma_kh: str, ngay: date) -> None:
        self.db.execute("UPDATE khach_hang SET hang='VIP', ngay_len_hang=? WHERE ma_kh=?",
                        (ngay.isoformat(), ma_kh))

    def cap_ma_moi(self) -> str:
        self.db.execute("INSERT OR IGNORE INTO bo_dem_ma VALUES ('khach_hang', 0)")
        row = self.db.execute(
            "SELECT MAX(CAST(SUBSTR(ma_kh, 3) AS INTEGER)) FROM khach_hang WHERE ma_kh LIKE 'KH%'"
        ).fetchone()
        max_hien_tai = row[0] if (row and row[0] is not None) else 0
        dem_hien_tai = self.db.execute(
            "SELECT gia_tri FROM bo_dem_ma WHERE ten='khach_hang'"
        ).fetchone()[0]
        if max_hien_tai > dem_hien_tai:
            self.db.execute("UPDATE bo_dem_ma SET gia_tri = ? WHERE ten='khach_hang'", (max_hien_tai,))
        self.db.execute("UPDATE bo_dem_ma SET gia_tri = gia_tri + 1 WHERE ten='khach_hang'")
        n = self.db.execute("SELECT gia_tri FROM bo_dem_ma WHERE ten='khach_hang'").fetchone()[0]
        return f"KH{n:03d}"

    def tim_tat_ca(self, page=None, page_size=20) -> list[dict]:
        sql = """
            SELECT kh.ma_kh, kh.ho_ten, kh.so_dien_thoai, kh.dia_chi,
                   kh.diem_tich_luy, kh.hang, kh.ngay_len_hang,
                   COALESCE(SUM(CASE WHEN dh.trang_thai = 'DA_THANH_TOAN' THEN hd.tong_thanh_toan ELSE 0 END), 0) AS tong_chi_tieu,
                   COUNT(CASE WHEN dh.trang_thai = 'DA_THANH_TOAN' THEN 1 END) AS so_don_thanh_cong
            FROM khach_hang kh
            LEFT JOIN don_hang dh ON kh.ma_kh = dh.ma_kh
            LEFT JOIN hoa_don hd ON dh.ma_don = hd.ma_don
            GROUP BY kh.ma_kh
            ORDER BY kh.ma_kh
        """
        if page is not None:
            return lay_trang(self.db, sql, (), page, page_size)
        rows = self.db.execute(sql).fetchall()
        return [dict(r) for r in rows]

    def tra_cuu(self, tu_khoa: str, page=None, page_size=20) -> list[dict]:
        tu_khoa = (tu_khoa or "").strip()
        if not tu_khoa:
            return self.tim_tat_ca(page, page_size)
        like = chuan_hoa(tu_khoa)
        sql = """
            SELECT DISTINCT kh.ma_kh, kh.ho_ten, kh.so_dien_thoai, kh.dia_chi,
                   kh.diem_tich_luy, kh.hang, kh.ngay_len_hang,
                   COALESCE(sub.tong_chi_tieu, 0) AS tong_chi_tieu,
                   COALESCE(sub.so_don_thanh_cong, 0) AS so_don_thanh_cong
            FROM khach_hang kh
            LEFT JOIN (
                SELECT dh2.ma_kh,
                       SUM(CASE WHEN dh2.trang_thai = 'DA_THANH_TOAN' THEN hd2.tong_thanh_toan ELSE 0 END) AS tong_chi_tieu,
                       COUNT(CASE WHEN dh2.trang_thai = 'DA_THANH_TOAN' THEN 1 END) AS so_don_thanh_cong
                FROM don_hang dh2
                LEFT JOIN hoa_don hd2 ON dh2.ma_don = hd2.ma_don
                GROUP BY dh2.ma_kh
            ) sub ON kh.ma_kh = sub.ma_kh
            LEFT JOIN don_hang dh ON kh.ma_kh = dh.ma_kh
            WHERE instr(chuan_hoa(kh.ma_kh || ' ' || kh.ho_ten || ' ' || kh.so_dien_thoai || ' ' || COALESCE(dh.ma_don,'')),?)>0
            ORDER BY kh.ma_kh
        """
        if page is not None:
            return lay_trang(self.db, sql, (like,), page, page_size)
        rows = self.db.execute(sql, (like,)).fetchall()
        return [dict(r) for r in rows]

    def lay_lich_su_don_hang(self, ma_kh: str) -> list[dict]:
        sql = """
            SELECT dh.ma_don, dh.ma_nv, dh.ngay_lap, dh.trang_thai, dh.giam_hang_khach, dh.giam_khuyen_mai,
                   COALESCE(hd.tong_thanh_toan, MAX(0, COALESCE(ct.tam_tinh,0)-dh.giam_hang_khach-dh.giam_khuyen_mai)) AS tong_thanh_toan,
                   nv.ho_ten AS ten_nv
            FROM don_hang dh
            LEFT JOIN hoa_don hd ON dh.ma_don = hd.ma_don
            LEFT JOIN nhan_vien nv ON dh.ma_nv = nv.ma_nv
            LEFT JOIN (
                SELECT ma_don,SUM(so_luong*don_gia) AS tam_tinh
                FROM chi_tiet_don_hang GROUP BY ma_don
            ) ct ON ct.ma_don=dh.ma_don
            WHERE dh.ma_kh = ?
            ORDER BY dh.ngay_lap DESC, dh.ma_don DESC
        """
        rows = self.db.execute(sql, (ma_kh,)).fetchall()
        return [dict(r) for r in rows]


# === repositories/ban_hang/khuyen_mai_repository.py ===
from datetime import date
from decimal import Decimal

from kho_ban_hang.chung.loi_va_enum import TrangThaiKhuyenMai
from kho_ban_hang.module_ban_hang.domain import KhuyenMai, KhuyenMaiPhanTram, KhuyenMaiTienMat


class KhuyenMaiRepository:
    def __init__(self, ket_noi_db):
        self.db = ket_noi_db

    def tim_theo_ma(self, ma_km) -> KhuyenMai | None:
        r = self.db.execute("SELECT * FROM khuyen_mai WHERE ma_km=?", (ma_km,)).fetchone()
        if r is None:
            return None
        chung = (r["ma_km"], r["ten_km"], date.fromisoformat(r["ngay_bat_dau"]),
                 date.fromisoformat(r["ngay_ket_thuc"]), r["gia_tri_don_toi_thieu"],
                 TrangThaiKhuyenMai(r["trang_thai"]))
        if r["loai"] == "PHAN_TRAM":
            return KhuyenMaiPhanTram(*chung, phan_tram_giam=Decimal(r["phan_tram_giam"]),
                                     giam_toi_da=r["giam_toi_da"])
        return KhuyenMaiTienMat(*chung, so_tien_giam=r["so_tien_giam"])

    def luu(self, km: KhuyenMai) -> None:
        phan_tram = isinstance(km, KhuyenMaiPhanTram)
        self.db.execute(
            """INSERT OR REPLACE INTO khuyen_mai VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (km.ma_km, km.ten_km, "PHAN_TRAM" if phan_tram else "TIEN_MAT",
             km.ngay_bat_dau.isoformat(), km.ngay_ket_thuc.isoformat(),
             km.gia_tri_don_toi_thieu, km.trang_thai.value,
             str(km.phan_tram_giam) if phan_tram else None,
             km.giam_toi_da if phan_tram else None,
             None if phan_tram else km.so_tien_giam))


# === repositories/ban_hang/don_hang_repository.py ===
from datetime import date
from ..chung.csdl import lay_trang
from ..chung.csdl import chuan_hoa

from kho_ban_hang.module_ban_hang.domain import ChiTietDonHang, DonHang
from kho_ban_hang.chung.loi_va_enum import TrangThaiDonHang


class DonHangRepository:
    def __init__(self, ket_noi_db, nhan_vien_repo, khach_repo, km_repo, tra_cuu_san_pham):
        self.db, self.nv, self.kh, self.km, self.sp = (
            ket_noi_db, nhan_vien_repo, khach_repo, km_repo, tra_cuu_san_pham)

    def cap_ma_moi(self) -> str:
        """Gọi trong GiaoDich (đang giữ khóa ghi) nên không cấp trùng."""
        self.db.execute("INSERT OR IGNORE INTO bo_dem_ma VALUES ('don_hang', 0)")
        row = self.db.execute(
            "SELECT MAX(CAST(SUBSTR(ma_don, 3) AS INTEGER)) FROM don_hang WHERE ma_don LIKE 'DH%'"
        ).fetchone()
        max_hien_tai = row[0] if (row and row[0] is not None) else 0
        dem_hien_tai = self.db.execute(
            "SELECT gia_tri FROM bo_dem_ma WHERE ten='don_hang'"
        ).fetchone()[0]
        if max_hien_tai > dem_hien_tai:
            self.db.execute("UPDATE bo_dem_ma SET gia_tri = ? WHERE ten='don_hang'", (max_hien_tai,))
        self.db.execute("UPDATE bo_dem_ma SET gia_tri = gia_tri + 1 WHERE ten='don_hang'")
        n = self.db.execute("SELECT gia_tri FROM bo_dem_ma WHERE ten='don_hang'").fetchone()[0]
        return f"DH{n:06d}"

    def lay_ma_du_kien(self) -> str:
        self.db.execute("INSERT OR IGNORE INTO bo_dem_ma VALUES ('don_hang', 0)")
        row = self.db.execute(
            "SELECT MAX(CAST(SUBSTR(ma_don, 3) AS INTEGER)) FROM don_hang WHERE ma_don LIKE 'DH%'"
        ).fetchone()
        max_hien_tai = row[0] if (row and row[0] is not None) else 0
        dem_hien_tai = self.db.execute(
            "SELECT gia_tri FROM bo_dem_ma WHERE ten='don_hang'"
        ).fetchone()[0]
        n = max(max_hien_tai, dem_hien_tai) + 1
        return f"DH{n:06d}"

    def lay_danh_sach(self, trang_thai: str | None = None, tu_khoa: str | None = None, page=None, page_size=20, ma_nv=None) -> list[dict]:
        params = []
        where_clauses = []
        if trang_thai:
            where_clauses.append("dh.trang_thai = ?")
            params.append(trang_thai)
        if tu_khoa:
            where_clauses.append("instr(chuan_hoa(dh.ma_don || ' ' || COALESCE(kh.ho_ten,'') || ' ' || COALESCE(kh.so_dien_thoai,'')),?)>0")
            params.append(chuan_hoa(tu_khoa))
        if ma_nv:
            where_clauses.append("dh.ma_nv = ?");params.append(ma_nv)
        where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
        sql = f"""
            SELECT dh.ma_don, dh.ngay_lap, dh.trang_thai, dh.giam_hang_khach, dh.giam_khuyen_mai,
                   dh.ma_nv, nv.ho_ten AS ten_nv,
                   dh.ma_kh, kh.ho_ten AS ten_kh, kh.so_dien_thoai AS sdt_kh, kh.hang AS hang_kh,
                   COALESCE(ct.tong_tien_hang, 0) AS tong_tien_hang,
                   COALESCE(hd.tong_thanh_toan, MAX(0, COALESCE(ct.tong_tien_hang, 0) - dh.giam_hang_khach - dh.giam_khuyen_mai)) AS tong_thanh_toan,
                   hd.ma_hd
            FROM don_hang dh
            LEFT JOIN nhan_vien nv ON dh.ma_nv = nv.ma_nv
            LEFT JOIN khach_hang kh ON dh.ma_kh = kh.ma_kh
            LEFT JOIN hoa_don hd ON dh.ma_don = hd.ma_don
            LEFT JOIN (
                SELECT ma_don, SUM(so_luong * don_gia) AS tong_tien_hang
                FROM chi_tiet_don_hang
                GROUP BY ma_don
            ) ct ON dh.ma_don = ct.ma_don
            {where_sql}
            ORDER BY dh.ngay_lap DESC, dh.ma_don DESC
        """
        if page is not None:
            return lay_trang(self.db, sql, params, page, page_size)
        rows = self.db.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def thong_ke_doanh_thu(self, kieu: str = "ngay") -> list[dict]:
        kieu = (kieu or "ngay").lower()
        if kieu == "nam":
            dinh_dang = "SUBSTR(dh.ngay_lap, 1, 4)"
        elif kieu == "thang":
            dinh_dang = "SUBSTR(dh.ngay_lap, 1, 7)"
        else:
            dinh_dang = "dh.ngay_lap"
        sql = f"""
            SELECT {dinh_dang} AS thoi_gian,
                   COUNT(DISTINCT dh.ma_don) AS so_don,
                   COALESCE(SUM(hd.tong_tien_truoc_giam), 0) AS tong_tien_hang,
                   COALESCE(SUM(hd.tong_giam), 0) AS tong_giam,
                   COALESCE(SUM(hd.tong_thanh_toan), 0) AS doanh_thu
            FROM don_hang dh
            JOIN hoa_don hd ON dh.ma_don = hd.ma_don
            WHERE dh.trang_thai = 'DA_THANH_TOAN'
            GROUP BY {dinh_dang}
            ORDER BY thoi_gian DESC
        """
        rows = self.db.execute(sql).fetchall()
        return [dict(r) for r in rows]

    def thong_ke_san_pham_ban_chay(self) -> list[dict]:
        sql = """
            SELECT ct.ma_sp,
                   COALESCE(sp.ten_sp, ct.ma_sp) AS ten_sp,
                   COALESCE(sp.don_vi_tinh, '') AS don_vi_tinh,
                   SUM(ct.so_luong) AS tong_so_luong,
                   SUM(ct.so_luong * ct.don_gia) AS tong_doanh_thu
            FROM chi_tiet_don_hang ct
            JOIN don_hang dh ON ct.ma_don = dh.ma_don
            LEFT JOIN san_pham sp ON ct.ma_sp = sp.ma_sp
            WHERE dh.trang_thai = 'DA_THANH_TOAN'
            GROUP BY ct.ma_sp
            ORDER BY tong_so_luong DESC, tong_doanh_thu DESC
        """
        rows = self.db.execute(sql).fetchall()
        return [dict(r) for r in rows]

    def tim_theo_ma(self, ma_don) -> DonHang | None:
        r = self.db.execute("SELECT * FROM don_hang WHERE ma_don=?", (ma_don,)).fetchone()
        if r is None:
            return None
        chi_tiet = []
        rows = self.db.execute("SELECT * FROM chi_tiet_don_hang WHERE ma_don=? ORDER BY rowid", (ma_don,)).fetchall()
        products = self.sp.tim_nhieu(row["ma_sp"] for row in rows)
        for c in rows:
            sp = products[c["ma_sp"]]
            chi_tiet.append(ChiTietDonHang(sp, c["so_luong"], c["don_gia"]))  # giá đã chốt
        return DonHang(
            r["ma_don"], date.fromisoformat(r["ngay_lap"]), TrangThaiDonHang(r["trang_thai"]),
            self.nv.tim_theo_ma(r["ma_nv"]),
            self.kh.tim_theo_ma(r["ma_kh"]) if r["ma_kh"] else None,
            chi_tiet, self.km.tim_theo_ma(r["ma_km"]) if r["ma_km"] else None,
            r["giam_hang_khach"], r["giam_khuyen_mai"])

    def luu(self, don: DonHang) -> None:
        da_co = self.db.execute("SELECT 1 FROM don_hang WHERE ma_don=?", (don.ma_don,)).fetchone()
        ma_kh = don.khach_hang.ma_kh if don.khach_hang else None
        ma_km = don.khuyen_mai.ma_km if don.khuyen_mai else None
        if da_co:   # dòng hàng bất biến sau khi lập; chỉ cập nhật phần đầu đơn
            self.db.execute(
                "UPDATE don_hang SET trang_thai=?, ma_km=?, giam_hang_khach=?, giam_khuyen_mai=? "
                "WHERE ma_don=?",
                (don.trang_thai.value, ma_km, don.giam_hang_khach, don.giam_khuyen_mai, don.ma_don))
            return
        self.db.execute(
            "INSERT INTO don_hang VALUES (?,?,?,?,?,?,?,?)",
            (don.ma_don, don.ngay_lap.isoformat(), don.trang_thai.value, don.nhan_vien.ma_nv,
             ma_kh, ma_km, don.giam_hang_khach, don.giam_khuyen_mai))
        self.db.executemany(
            "INSERT INTO chi_tiet_don_hang VALUES (?,?,?,?)",
            [(don.ma_don, c.san_pham.ma_sp, c.so_luong, c.don_gia) for c in don.chi_tiet])


# === repositories/ban_hang/thanh_toan_repository.py ===
from datetime import datetime

from kho_ban_hang.chung.loi_va_enum import PhuongThucThanhToan, TrangThaiThanhToan
from kho_ban_hang.module_ban_hang.domain import ThanhToan, ThanhToanChuyenKhoan, ThanhToanTienMat


class ThanhToanRepository:
    def __init__(self, ket_noi_db, don_repo=None):
        self.db, self.don_repo = ket_noi_db, don_repo

    def luu(self, tt: ThanhToan) -> None:
        tm = isinstance(tt, ThanhToanTienMat)
        self.db.execute(
            "INSERT INTO thanh_toan VALUES (?,?,?,?,?,?,?,?,?,?)",
            (tt.ma_gd, tt.don_hang.ma_don, tt.so_tien, tt.thoi_diem.isoformat(), tt.trang_thai.value,
             tt.phuong_thuc.value,
             tt.tien_khach_dua if tm else None, tt.tien_thoi if tm else None,
             None if tm else tt.ma_giao_dich_ngan_hang, None if tm else tt.ten_ngan_hang))

    def ton_tai_tham_chieu(self, ten_ngan_hang: str, ma_giao_dich_ngan_hang: str) -> bool:
        return self.db.execute(
            "SELECT 1 FROM thanh_toan WHERE ten_ngan_hang=? AND ma_giao_dich_ngan_hang=?",
            (ten_ngan_hang, ma_giao_dich_ngan_hang)).fetchone() is not None

    def tim_theo_ma_don(self, ma_don, don_hang=None) -> ThanhToan | None:
        """Bổ sung ngoài danh sách đặc tả: HoaDonDTO cần phuong_thuc và tien_thoi."""
        r = self.db.execute("SELECT * FROM thanh_toan WHERE ma_don=? AND trang_thai='THANH_CONG'",
                            (ma_don,)).fetchone()
        if r is None:
            return None
        don = don_hang or self.don_repo.tim_theo_ma(ma_don)
        chung = (r["ma_gd"], don, r["so_tien"], datetime.fromisoformat(r["thoi_diem"]))
        kw = {"trang_thai": TrangThaiThanhToan(r["trang_thai"])}
        if r["phuong_thuc"] == PhuongThucThanhToan.TIEN_MAT.value:
            return ThanhToanTienMat(*chung, tien_khach_dua=r["tien_khach_dua"],
                                    tien_thoi=r["tien_thoi"], **kw)
        return ThanhToanChuyenKhoan(*chung, ma_giao_dich_ngan_hang=r["ma_giao_dich_ngan_hang"],
                                    ten_ngan_hang=r["ten_ngan_hang"], **kw)


# === repositories/ban_hang/hoa_don_repository.py ===
from datetime import date

from kho_ban_hang.module_ban_hang.domain import HoaDon


class HoaDonRepository:
    def __init__(self, ket_noi_db, don_repo, thanh_toan_repo):
        self.db, self.don_repo, self.tt_repo = ket_noi_db, don_repo, thanh_toan_repo

    def luu(self, hd: HoaDon) -> None:
        self.db.execute(
            "INSERT INTO hoa_don VALUES (?,?,?,?,?,?,?)",
            (hd.ma_hd, hd.don_hang.ma_don, hd.thanh_toan.ma_gd, hd.ngay_xuat.isoformat(),
             hd.tong_tien_truoc_giam, hd.tong_giam, hd.tong_thanh_toan))

    def tim_theo_ma_don(self, ma_don) -> HoaDon | None:
        r = self.db.execute("SELECT * FROM hoa_don WHERE ma_don=?", (ma_don,)).fetchone()
        if r is None:
            return None
        don = self.don_repo.tim_theo_ma(ma_don)
        tt = self.tt_repo.tim_theo_ma_don(ma_don, don)
        return HoaDon(r["ma_hd"], don, tt, date.fromisoformat(r["ngay_xuat"]),
                      r["tong_tien_truoc_giam"], r["tong_giam"], r["tong_thanh_toan"])
