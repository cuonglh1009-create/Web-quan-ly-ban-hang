# === repositories/kho/danh_muc_repository.py ===
from .domain import DanhMuc
from ..chung.loi_va_enum import TrangThaiDanhMuc
from ..chung.loi_va_enum import KhongTimThayError


class DanhMucRepository:
    def __init__(self, ket_noi_db):
        self.ket_noi_db = ket_noi_db

    def tim_theo_ma(self, ma_dm: str) -> DanhMuc:
        row = self.ket_noi_db.execute("SELECT * FROM danh_muc WHERE ma_dm = ?", (ma_dm,)).fetchone()
        if row is None:
            raise KhongTimThayError(f"Không tìm thấy danh mục {ma_dm}.")
        return DanhMuc(row["ma_dm"], row["ten_dm"], row["mo_ta"], TrangThaiDanhMuc(row["trang_thai"]))

    def tim_tat_ca(self) -> list[DanhMuc]:
        rows = self.ket_noi_db.execute("SELECT * FROM danh_muc ORDER BY ma_dm").fetchall()
        return [DanhMuc(r["ma_dm"], r["ten_dm"], r["mo_ta"], TrangThaiDanhMuc(r["trang_thai"])) for r in rows]

    def luu(self, danh_muc: DanhMuc) -> None:
        self.ket_noi_db.execute(
            """INSERT INTO danh_muc VALUES (?, ?, ?, ?)
               ON CONFLICT (ma_dm) DO UPDATE SET ten_dm=excluded.ten_dm,
               mo_ta=excluded.mo_ta, trang_thai=excluded.trang_thai""",
            (danh_muc.ma_dm, danh_muc.ten_dm, danh_muc.mo_ta, danh_muc.trang_thai),
        )


# === repositories/kho/nha_cung_cap_repository.py ===
from ..chung.loi_va_enum import TrangThaiNhaCungCap
from ..chung.loi_va_enum import KhongTimThayError
from .domain import NhaCungCap


class NhaCungCapRepository:
    def __init__(self, ket_noi_db):
        self.ket_noi_db = ket_noi_db

    def tim_theo_ma(self, ma_ncc: str) -> NhaCungCap:
        row = self.ket_noi_db.execute("SELECT * FROM nha_cung_cap WHERE ma_ncc = ?", (ma_ncc,)).fetchone()
        if row is None:
            raise KhongTimThayError(f"Không tìm thấy nhà cung cấp {ma_ncc}.", "ma_ncc")
        return self._tao(row)

    def tim_tat_ca(self) -> list[NhaCungCap]:
        return [self._tao(row) for row in self.ket_noi_db.execute("SELECT * FROM nha_cung_cap ORDER BY ma_ncc")]

    def luu(self, ncc: NhaCungCap) -> None:
        self.ket_noi_db.execute(
            """INSERT INTO nha_cung_cap VALUES (?, ?, ?, ?, ?)
               ON CONFLICT (ma_ncc) DO UPDATE SET ten_ncc=excluded.ten_ncc,
               so_dien_thoai=excluded.so_dien_thoai, dia_chi=excluded.dia_chi, trang_thai=excluded.trang_thai""",
            (ncc.ma_ncc, ncc.ten_ncc, ncc.so_dien_thoai, ncc.dia_chi, ncc.trang_thai),
        )

    @staticmethod
    def _tao(row):
        return NhaCungCap(
            row["ma_ncc"], row["ten_ncc"], row["so_dien_thoai"],
            row["dia_chi"], TrangThaiNhaCungCap(row["trang_thai"]),
        )


# === repositories/kho/san_pham_repository.py ===
import json
from dataclasses import asdict

from .contracts import ITraCuuSanPham
from ..chung.loi_va_enum import LoaiSanPham, TrangThaiSanPham
from ..chung.loi_va_enum import KhongTimThayError
from .domain import DanhMuc
from ..chung.loi_va_enum import TrangThaiDanhMuc
from .domain import SanPham
from .domain import SanPhamFactory


class SanPhamRepository(ITraCuuSanPham):
    _SELECT = """SELECT sp.*, dm.ten_dm AS dm_ten, dm.mo_ta AS dm_mo_ta,
                        dm.trang_thai AS dm_trang_thai
                 FROM san_pham sp JOIN danh_muc dm ON dm.ma_dm = sp.ma_dm"""

    def __init__(self, ket_noi_db, danh_muc_repo):
        self.ket_noi_db = ket_noi_db
        self.danh_muc_repo = danh_muc_repo

    def tim_theo_ma(self, ma_sp: str) -> SanPham:
        row = self.ket_noi_db.execute(self._SELECT + " WHERE sp.ma_sp = ?", (ma_sp,)).fetchone()
        if row is None:
            raise KhongTimThayError(f"Không tìm thấy sản phẩm {ma_sp}.", "ma_sp")
        return self._tao(row)

    def tim_tat_ca(self) -> list[SanPham]:
        return [self._tao(row) for row in self.ket_noi_db.execute(self._SELECT + " ORDER BY sp.ma_sp")]

    def lay_nha_cung_cap_theo_san_pham(self) -> dict[str, str]:
        rows = self.ket_noi_db.execute("""
            SELECT ct.ma_sp, GROUP_CONCAT(DISTINCT n.ten_ncc) AS ten_ncc
            FROM chi_tiet_phieu_nhap ct
            JOIN phieu_nhap p ON ct.ma_phieu = p.ma_phieu
            JOIN nha_cung_cap n ON p.ma_ncc = n.ma_ncc
            WHERE p.trang_thai = 'DA_XAC_NHAN'
            GROUP BY ct.ma_sp
        """)
        return {row["ma_sp"]: row["ten_ncc"] for row in rows}

    def tim_nhieu(self, ma_san_pham) -> dict[str, SanPham]:
        """Nạp theo lượt, không giữ cache qua các giao dịch."""
        cac_ma = sorted(set(ma_san_pham))
        ket_qua = {}
        for i in range(0, len(cac_ma), 400):
            nhom = cac_ma[i:i + 400]
            dau = ",".join("?" for _ in nhom)
            rows = self.ket_noi_db.execute(self._SELECT + f" WHERE sp.ma_sp IN ({dau})", nhom)
            ket_qua.update((row["ma_sp"], self._tao(row)) for row in rows)
        return ket_qua

    def luu(self, san_pham: SanPham) -> None:
        thuoc_tinh = asdict(san_pham)
        for ten in ("ma_sp", "ten_sp", "gia_niem_yet", "don_vi_tinh", "trang_thai", "danh_muc"):
            del thuoc_tinh[ten]
        self.ket_noi_db.execute(
            """INSERT INTO san_pham VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT (ma_sp) DO UPDATE SET ten_sp=excluded.ten_sp,
               gia_niem_yet=excluded.gia_niem_yet, don_vi_tinh=excluded.don_vi_tinh,
               trang_thai=excluded.trang_thai, ma_dm=excluded.ma_dm, loai=excluded.loai,
               thuoc_tinh=excluded.thuoc_tinh""",
            (san_pham.ma_sp, san_pham.ten_sp, san_pham.gia_niem_yet, san_pham.don_vi_tinh,
             san_pham.trang_thai, san_pham.danh_muc.ma_dm, san_pham.loai, json.dumps(thuoc_tinh, default=str)),
        )

    def _tao(self, row):
        return SanPhamFactory.tao_san_pham(LoaiSanPham(row["loai"]), {
            **json.loads(row["thuoc_tinh"]),
            "ma_sp": row["ma_sp"], "ten_sp": row["ten_sp"], "gia_niem_yet": row["gia_niem_yet"],
            "don_vi_tinh": row["don_vi_tinh"], "trang_thai": TrangThaiSanPham(row["trang_thai"]),
            "danh_muc": DanhMuc(row["ma_dm"], row["dm_ten"], row["dm_mo_ta"], TrangThaiDanhMuc(row["dm_trang_thai"])),
        })


# === repositories/kho/lo_hang_repository.py ===
from datetime import date

from ..chung.loi_va_enum import KhongTimThayError
from .domain import LoHang


class LoHangRepository:
    def __init__(self, ket_noi_db, san_pham_repo):
        self.ket_noi_db = ket_noi_db
        self.san_pham_repo = san_pham_repo

    def tim_theo_ma(self, ma_lo: str) -> LoHang:
        ds = self.tim(ma_lo=ma_lo)
        if not ds:
            raise KhongTimThayError(f"Không tìm thấy lô {ma_lo}.", "ma_lo")
        return ds[0]

    def tim_theo_san_pham(self, ma_sp: str) -> list[LoHang]:
        return self.tim(ma_sp=ma_sp)

    @staticmethod
    def _bo_loc(ma_lo, ma_sp):
        # Chỉ ghép tên cột cố định; mọi giá trị đầu vào đều truyền bằng tham số.
        dieu_kien, tham_so = [], []
        for cot, gia_tri in (("ma_lo", ma_lo), ("ma_sp", ma_sp)):
            if gia_tri is not None:
                dieu_kien.append(f"lo.{cot} = ?")
                tham_so.append(gia_tri)
        return (" AND ".join(dieu_kien) or "1=1"), tham_so

    def tim(self, ma_lo: str | None = None, ma_sp: str | None = None) -> list[LoHang]:
        dieu_kien, tham_so = self._bo_loc(ma_lo, ma_sp)
        ds = self.ket_noi_db.execute(
            "SELECT lo.* FROM lo_hang lo WHERE " + dieu_kien + " ORDER BY lo.ma_lo", tham_so,
        )
        return self._tao_nhieu(ds.fetchall())

    def tim_con_ton(self) -> list[LoHang]:
        return self._tao_nhieu(self.ket_noi_db.execute(
            "SELECT * FROM lo_hang WHERE so_luong_con_lai > 0 ORDER BY han_su_dung, ma_lo"
        ).fetchall())

    def tim_voi_so_dang_giu(self, ma_lo: str | None, ma_sp: str | None, uu_tien_xuat: bool = False) -> list[tuple[LoHang, int]]:
        dieu_kien, tham_so = self._bo_loc(ma_lo, ma_sp)
        rows = self.ket_noi_db.execute(
            """SELECT lo.*, COALESCE((
                   SELECT SUM(giu.so_luong) FROM giu_hang AS giu WHERE giu.ma_lo = lo.ma_lo
               ), 0) AS dang_giu
               FROM lo_hang AS lo
               WHERE """ + dieu_kien + " ORDER BY " + ("lo.han_su_dung IS NULL, lo.han_su_dung, lo.ngay_nhap, lo.ma_lo" if uu_tien_xuat else "lo.ma_lo"),
            tham_so,
        ).fetchall()
        return list(zip(self._tao_nhieu(rows), (row["dang_giu"] for row in rows)))

    def tim_theo_nhieu_san_pham(self, cac_ma):
        """Chỉ đọc các lô thuộc tập sản phẩm được yêu cầu."""
        result = []
        codes = sorted(set(cac_ma))
        for start in range(0, len(codes), 400):
            group = codes[start:start+400]
            placeholders = ",".join("?" for _ in group)
            rows = self.ket_noi_db.execute(
                """SELECT lo.*, COALESCE((SELECT SUM(g.so_luong) FROM giu_hang g
                   WHERE g.ma_lo=lo.ma_lo),0) AS dang_giu
                   FROM lo_hang lo WHERE lo.ma_sp IN (""" + placeholders + ") ORDER BY lo.ma_lo",
                group,
            ).fetchall()
            result.extend(zip(self._tao_nhieu(rows), (row["dang_giu"] for row in rows)))
        return result

    def ton_tai_ma_lo(self, ma_lo: str) -> bool:
        return self.ket_noi_db.execute("SELECT 1 FROM lo_hang WHERE ma_lo=?", (ma_lo,)).fetchone() is not None

    def them(self, lo: LoHang) -> None:
        self.ket_noi_db.execute(
            "INSERT INTO lo_hang VALUES (?, ?, ?, ?, ?, ?, ?)",
            (lo.ma_lo, lo.san_pham.ma_sp, lo.ngay_nhap.isoformat(),
             lo.ngay_san_xuat.isoformat() if lo.ngay_san_xuat else None,
             lo.han_su_dung.isoformat() if lo.han_su_dung else None, lo.so_luong_con_lai, lo.gia_nhap),
        )

    def luu(self, lo: LoHang) -> None:
        self.ket_noi_db.execute(
            "UPDATE lo_hang SET so_luong_con_lai = ? WHERE ma_lo = ?",
            (lo.so_luong_con_lai, lo.ma_lo),
        )

    def tim_dang_giu(self, ma_don: str):
        rows = self.ket_noi_db.execute(
            """SELECT lo.*, giu.so_luong AS so_giu FROM giu_hang giu
               JOIN lo_hang lo ON lo.ma_lo = giu.ma_lo
               WHERE giu.ma_don = ? ORDER BY lo.ma_lo""", (ma_don,)
        ).fetchall()
        return list(zip(self._tao_nhieu(rows), (row["so_giu"] for row in rows)))

    def _tao_nhieu(self, rows):
        san_pham = self.san_pham_repo.tim_nhieu(row["ma_sp"] for row in rows)
        return [self._tao(row, san_pham[row["ma_sp"]]) for row in rows]

    def _tao(self, row, san_pham):
        return LoHang(
            row["ma_lo"], san_pham, date.fromisoformat(row["ngay_nhap"]),
            date.fromisoformat(row["ngay_san_xuat"]) if row["ngay_san_xuat"] else None,
            date.fromisoformat(row["han_su_dung"]) if row["han_su_dung"] else None,
            row["so_luong_con_lai"], row["gia_nhap"],
        )


# === repositories/kho/phieu_nhap_repository.py ===
from datetime import date
from uuid import uuid4

from ..chung.loi_va_enum import TrangThaiPhieuNhap
from ..chung.loi_va_enum import KhongTimThayError
from .domain import LoHang
from .domain import ChiTietPhieuNhap, PhieuNhapKho


class PhieuNhapRepository:
    def __init__(self, ket_noi_db, san_pham_repo, nha_cung_cap_repo, tim_nhan_vien):
        self.ket_noi_db = ket_noi_db
        self.san_pham_repo = san_pham_repo
        self.nha_cung_cap_repo = nha_cung_cap_repo
        self.tim_nhan_vien = tim_nhan_vien

    def cap_ma_moi(self) -> str:
        return f"PN-{uuid4().hex[:12].upper()}"

    def tim_theo_ma(self, ma_phieu: str) -> PhieuNhapKho:
        row = self.ket_noi_db.execute("SELECT * FROM phieu_nhap WHERE ma_phieu = ?", (ma_phieu,)).fetchone()
        if row is None:
            raise KhongTimThayError(f"Không tìm thấy phiếu {ma_phieu}.", "ma_phieu")
        ngay_nhap = date.fromisoformat(row["ngay_nhap"])
        chi_tiet = []
        cac_dong = self.ket_noi_db.execute(
            "SELECT * FROM chi_tiet_phieu_nhap WHERE ma_phieu = ? ORDER BY stt", (ma_phieu,)
        ).fetchall()
        san_pham = self.san_pham_repo.tim_nhieu(dong["ma_sp"] for dong in cac_dong)
        for dong in cac_dong:
            sp = san_pham[dong["ma_sp"]]
            lo = LoHang(
                dong["ma_lo"], sp, ngay_nhap,
                date.fromisoformat(dong["ngay_san_xuat"]) if dong["ngay_san_xuat"] else None,
                date.fromisoformat(dong["han_su_dung"]) if dong["han_su_dung"] else None,
                dong["so_luong_nhap"], dong["gia_nhap"],
            )
            chi_tiet.append(ChiTietPhieuNhap(sp, dong["so_luong_nhap"], dong["gia_nhap"], lo))
        return PhieuNhapKho(
            ma_phieu, ngay_nhap, self.tim_nhan_vien(row['ma_nv']),
            self.nha_cung_cap_repo.tim_theo_ma(row['ma_ncc']), row['trang_thai'], chi_tiet,
        )

    def luu(self, phieu: PhieuNhapKho) -> None:
        self.ket_noi_db.execute(
            "INSERT INTO phieu_nhap VALUES (?, ?, ?, ?, ?)",
            (phieu.ma_phieu, phieu.ngay_nhap.isoformat(), phieu.nguoi_lap.ma_nv,
             phieu.nha_cung_cap.ma_ncc, phieu.trang_thai),
        )
        self.ket_noi_db.executemany(
            "INSERT INTO chi_tiet_phieu_nhap VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (phieu.ma_phieu, stt, ct.san_pham.ma_sp, ct.lo_hang.ma_lo, ct.so_luong_nhap, ct.gia_nhap,
                 ct.lo_hang.ngay_san_xuat.isoformat() if ct.lo_hang.ngay_san_xuat else None,
                 ct.lo_hang.han_su_dung.isoformat() if ct.lo_hang.han_su_dung else None)
                for stt, ct in enumerate(phieu.chi_tiet, 1)
            ],
        )

    def cap_nhat_trang_thai(self, phieu: PhieuNhapKho) -> None:
        self.ket_noi_db.execute(
            "UPDATE phieu_nhap SET trang_thai = ? WHERE ma_phieu = ?", (phieu.trang_thai, phieu.ma_phieu)
        )


# === repositories/kho/giu_hang_repository.py ===
from .domain import GiuHang


class GiuHangRepository:
    def __init__(self, ket_noi_db, lo_hang_repo):
        self.ket_noi_db = ket_noi_db
        self.lo_hang_repo = lo_hang_repo

    def tim_theo_don(self, ma_don: str) -> list[GiuHang]:
        return [GiuHang(ma_don, lo, so_luong)
                for lo, so_luong in self.lo_hang_repo.tim_dang_giu(ma_don)]

    def tong_dang_giu(self, ma_lo: str) -> int:
        return self.ket_noi_db.execute(
            "SELECT COALESCE(SUM(so_luong), 0) FROM giu_hang WHERE ma_lo = ?", (ma_lo,)
        ).fetchone()[0]

    def luu_nhieu(self, ds: list[GiuHang]) -> None:
        self.ket_noi_db.executemany(
            "INSERT INTO giu_hang (ma_don, ma_lo, so_luong) VALUES (?, ?, ?)",
            [(giu.ma_don, giu.lo_hang.ma_lo, giu.so_luong) for giu in ds],
        )

    def xoa_theo_don(self, ma_don: str) -> None:
        self.ket_noi_db.execute("DELETE FROM giu_hang WHERE ma_don = ?", (ma_don,))


# === repositories/kho/kho_truy_van_repository.py ===
"""Các truy vấn chỉ đọc phục vụ màn hình Kho."""
from datetime import date, timedelta
from ..chung.csdl import lay_trang
from ..chung.csdl import chuan_hoa


def khop_tu_khoa(noi_dung: str, tu_khoa: str) -> bool:
    return chuan_hoa(tu_khoa) in chuan_hoa(noi_dung)


class KhoTruyVanRepository:
    def __init__(self, ket_noi_db):
        self.ket_noi_db = ket_noi_db

    def san_pham(self):
        return [dict(row) for row in self.ket_noi_db.execute("""
            SELECT ma_sp, ten_sp, gia_niem_yet, don_vi_tinh, trang_thai, loai
            FROM san_pham ORDER BY ten_sp, ma_sp
        """)]

    def nha_cung_cap(self):
        return [dict(row) for row in self.ket_noi_db.execute(
            "SELECT ma_ncc, ten_ncc, trang_thai FROM nha_cung_cap ORDER BY ten_ncc"
        )]

    def phieu_nhap(self, tu_khoa="", trang_thai="", page=None, page_size=20):
        where, params = [], []
        if trang_thai:
            where.append("p.trang_thai = ?"); params.append(trang_thai)
        if tu_khoa.strip():
            where.append("instr(chuan_hoa(p.ma_phieu || ' ' || n.ten_ncc), ?) > 0")
            params.append(chuan_hoa(tu_khoa))
        sql = """
            SELECT p.ma_phieu, p.ngay_nhap, p.trang_thai, p.ma_ncc, n.ten_ncc,
                   COUNT(ct.stt) AS so_dong,
                   COALESCE(SUM(ct.so_luong_nhap * ct.gia_nhap),0) AS tong_gia_tri
            FROM phieu_nhap p JOIN nha_cung_cap n ON p.ma_ncc=n.ma_ncc
            LEFT JOIN chi_tiet_phieu_nhap ct ON ct.ma_phieu=p.ma_phieu
        """ + (" WHERE " + " AND ".join(where) if where else "") + " GROUP BY p.ma_phieu ORDER BY p.ngay_nhap DESC, p.rowid DESC"
        if page is not None:
            return lay_trang(self.ket_noi_db, sql, params, page, page_size)
        return [dict(row) for row in self.ket_noi_db.execute(sql, params)]

    def lo_hang(self, q="", tinh_trang="", ma_lo=None, ma_sp=None, page=1, page_size=20,
                ngay=None, so_ngay_canh_bao=30):
        ngay = ngay or date.today()
        today = ngay.isoformat(); warning = (ngay+timedelta(days=so_ngay_canh_bao)).isoformat()
        inner_where, params = [], []
        for col, value in (("ma_lo", ma_lo), ("ma_sp", ma_sp)):
            if value:
                inner_where.append("lo." + col + " = ?");params.append(value)
        base = """SELECT lo.*, sp.ten_sp, sp.trang_thai,
                   COALESCE((SELECT SUM(g.so_luong) FROM giu_hang g WHERE g.ma_lo=lo.ma_lo),0) AS dang_giu,
                   COALESCE((SELECT GROUP_CONCAT(DISTINCT n.ten_ncc)
                       FROM chi_tiet_phieu_nhap ct JOIN phieu_nhap p ON p.ma_phieu=ct.ma_phieu
                       JOIN nha_cung_cap n ON n.ma_ncc=p.ma_ncc
                       WHERE ct.ma_lo=lo.ma_lo AND p.trang_thai='DA_XAC_NHAN'),'Chưa ghi nhận') AS nha_cung_cap
                   FROM lo_hang lo JOIN san_pham sp ON sp.ma_sp=lo.ma_sp"""
        if inner_where:
            base += " WHERE " + " AND ".join(inner_where)
        sql = """SELECT ma_lo,ma_sp,ten_sp,ngay_nhap,ngay_san_xuat,han_su_dung,nha_cung_cap,
                  so_luong_con_lai AS ton_thuc_te,dang_giu,
                  CASE WHEN trang_thai='KINH_DOANH' AND (han_su_dung IS NULL OR han_su_dung>=?)
                       THEN so_luong_con_lai-dang_giu ELSE 0 END AS kha_dung
                  FROM (""" + base + ")"
        # Dấu ? của SELECT ngoài đứng trước các tham số của SELECT trong.
        params = [today, *params]
        filters = {
            'het_han': ("han_su_dung < ?", [today]),
            'het_hang': ("(han_su_dung IS NULL OR han_su_dung>=?) AND ton_thuc_te=0", [today]),
            'sap_het_han': ("ton_thuc_te>0 AND han_su_dung>=? AND han_su_dung<=?", [today, warning]),
            'con_hang': ("ton_thuc_te>0 AND kha_dung>0 AND (han_su_dung IS NULL OR han_su_dung>?)", [warning]),
            'khong_kha_dung': ("ton_thuc_te>0 AND kha_dung=0 AND (han_su_dung IS NULL OR han_su_dung>?)", [warning]),
            'dang_giu': ("dang_giu>0", []),
        }
        clauses = []
        if q.strip():
            clauses.append("instr(chuan_hoa(ma_lo || ' ' || ma_sp || ' ' || ten_sp || ' ' || nha_cung_cap),?)>0")
            params.append(chuan_hoa(q))
        if tinh_trang in filters:
            condition, values = filters[tinh_trang];clauses.append(condition);params.extend(values)
        # Bọc ngoài để dùng được các alias khả dụng và nhà cung cấp trong bộ lọc.
        sql = "SELECT * FROM (" + sql + ")" + (" WHERE " + " AND ".join(clauses) if clauses else "") + " ORDER BY ma_lo"
        return lay_trang(self.ket_noi_db, sql, params, page, page_size)


    def tong_quan(self, nguong=5, so_ngay=30, ngay=None):
        own_snapshot = not self.ket_noi_db.in_transaction
        if own_snapshot:
            self.ket_noi_db.execute("BEGIN")
        try:
            return self._tong_quan(nguong, so_ngay, ngay)
        finally:
            if own_snapshot:
                self.ket_noi_db.rollback()

    def _tong_quan(self, nguong=5, so_ngay=30, ngay=None):
        ngay = ngay or date.today()
        today = ngay.isoformat()
        end = (ngay+timedelta(days=so_ngay)).isoformat()
        cte = """WITH giu AS (SELECT ma_lo,SUM(so_luong) AS sl FROM giu_hang GROUP BY ma_lo),
            ton AS (
              SELECT sp.ma_sp,sp.ten_sp,sp.don_vi_tinh,sp.trang_thai,
                COALESCE(SUM(lo.so_luong_con_lai),0) AS actual,
                COALESCE(SUM(g.sl),0) AS reserved,
                COALESCE(SUM(CASE WHEN sp.trang_thai='KINH_DOANH'
                    AND (lo.han_su_dung IS NULL OR lo.han_su_dung>=?)
                    THEN lo.so_luong_con_lai-COALESCE(g.sl,0) ELSE 0 END),0) AS available
              FROM san_pham sp LEFT JOIN lo_hang lo ON lo.ma_sp=sp.ma_sp
              LEFT JOIN giu g ON g.ma_lo=lo.ma_lo GROUP BY sp.ma_sp) """
        totals = dict(self.ket_noi_db.execute(cte + """SELECT
            COUNT(CASE WHEN available>0 THEN 1 END) AS available_products,
            COUNT(CASE WHEN trang_thai='KINH_DOANH' AND available<? THEN 1 END) AS low_products
            FROM ton""", (today,nguong)).fetchone())
        stock = [dict(r) for r in self.ket_noi_db.execute(cte +
            "SELECT * FROM ton ORDER BY ten_sp,ma_sp LIMIT 8", (today,))]
        low = [dict(r) for r in self.ket_noi_db.execute(cte +
            "SELECT * FROM ton WHERE trang_thai='KINH_DOANH' AND available<? ORDER BY available,ma_sp LIMIT 2", (today,nguong))]
        counts = self.ket_noi_db.execute("""SELECT COUNT(*) AS lots,
            COUNT(CASE WHEN EXISTS(SELECT 1 FROM giu_hang g WHERE g.ma_lo=lo.ma_lo) THEN 1 END) AS reserved_lots
            FROM lo_hang lo""").fetchone()
        expiring = [dict(r) for r in self.ket_noi_db.execute("""SELECT lo.ma_lo,lo.ma_sp,lo.han_su_dung,sp.ten_sp
            FROM lo_hang lo JOIN san_pham sp ON sp.ma_sp=lo.ma_sp
            WHERE lo.so_luong_con_lai>0 AND lo.han_su_dung>=? AND lo.han_su_dung<=?
            ORDER BY lo.han_su_dung,lo.ma_lo LIMIT 2""", (today,end))]
        for row in low:
            row["noi_dung"] = f'{row["ten_sp"]} còn {row["available"]} {row["don_vi_tinh"]} khả dụng.'
        for row in expiring:
            days = (date.fromisoformat(row["han_su_dung"])-ngay).days
            row["noi_dung"] = f'Lô {row["ma_lo"]} còn {days} ngày đến hạn.'
        return {**totals, **dict(counts), "san_pham":stock,
                "ton_thap":low,"sap_het_han":expiring}

    def ton_san_pham(self, ngay=None):
        """Tổng khả dụng theo sản phẩm; không tải/hydrate từng lô lên trình duyệt."""
        today = (ngay or date.today()).isoformat()
        return [dict(row) for row in self.ket_noi_db.execute("""
            WITH giu AS (SELECT ma_lo,SUM(so_luong) AS sl FROM giu_hang GROUP BY ma_lo)
            SELECT sp.ma_sp,COALESCE(SUM(
                CASE WHEN sp.trang_thai='KINH_DOANH'
                  AND (lo.han_su_dung IS NULL OR lo.han_su_dung>=?)
                THEN lo.so_luong_con_lai-COALESCE(g.sl,0) ELSE 0 END),0) AS available
            FROM san_pham sp LEFT JOIN lo_hang lo ON lo.ma_sp=sp.ma_sp
            LEFT JOIN giu g ON g.ma_lo=lo.ma_lo GROUP BY sp.ma_sp ORDER BY sp.ma_sp
        """, (today,))]

    def nha_cung_cap_theo_lo(self):
        rows = self.ket_noi_db.execute("""
            SELECT ct.ma_lo, GROUP_CONCAT(DISTINCT n.ten_ncc) AS ten_ncc
            FROM chi_tiet_phieu_nhap ct JOIN phieu_nhap p ON ct.ma_phieu=p.ma_phieu
            JOIN nha_cung_cap n ON n.ma_ncc=p.ma_ncc
            WHERE p.trang_thai='DA_XAC_NHAN'
            GROUP BY ct.ma_lo
        """)
        return {row["ma_lo"]: row["ten_ncc"] for row in rows}
