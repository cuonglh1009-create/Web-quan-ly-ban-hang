from werkzeug.security import check_password_hash



# === domain/nhan_vien.py ===
from werkzeug.security import check_password_hash

from kho_ban_hang.chung.loi_va_enum import TrangThaiNhanVien, VaiTro


class NhanVien:
    def __init__(self, ma_nv: str, ho_ten: str, vai_tro: VaiTro, ten_dang_nhap: str,
                 mat_khau_hash: str,
                 trang_thai: TrangThaiNhanVien = TrangThaiNhanVien.HOAT_DONG):
        self.ma_nv, self.ho_ten, self.vai_tro = ma_nv, ho_ten, vai_tro
        self.ten_dang_nhap, self.mat_khau_hash, self.trang_thai = ten_dang_nhap, mat_khau_hash, trang_thai

    @property
    def dang_hoat_dong(self) -> bool:
        return self.trang_thai == TrangThaiNhanVien.HOAT_DONG

    def kiem_tra_mat_khau(self, mat_khau: str) -> bool:
        return check_password_hash(self.mat_khau_hash, mat_khau)

    def co_vai_tro(self, vai_tro: VaiTro) -> bool:
        return self.vai_tro == vai_tro


# === contracts/xac_thuc_contract.py ===
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from kho_ban_hang.chung.loi_va_enum import VaiTro


@dataclass
class PhienLamViec:
    ma_bam: str                      # băm của mã phiên ngẫu nhiên trong cookie
    ma_nv: str | None
    thoi_diem_dang_nhap: datetime | None
    het_han_luc: datetime
    csrf_token: str

    @property
    def da_xac_thuc(self) -> bool:
        return self.ma_nv is not None

    def het_han(self, bay_gio: datetime) -> bool:
        return self.het_han_luc <= bay_gio


@dataclass
class PhienHienTai:
    """Kết quả lay_phien. ma_phien_web_moi khác None khi vừa cấp phiên ẩn danh mới
    và controller phải đặt cookie."""
    phien: PhienLamViec
    nhan_vien: NhanVien | None
    ma_phien_web_moi: str | None = None


class IXacThuc(ABC):
    @abstractmethod
    def yeu_cau_vai_tro(self, ma_phien_web: str | None, *vai_tro_cho_phep: VaiTro) -> NhanVien:
        """Thiếu phiên hợp lệ: ChuaDangNhap (401). Sai vai trò: KhongCoQuyen (403)."""


# === repositories/ban_hang/nhan_vien_repository.py ===
from kho_ban_hang.chung.loi_va_enum import TrangThaiNhanVien, VaiTro


class NhanVienRepository:
    def __init__(self, ket_noi_db):
        self.db = ket_noi_db

    @staticmethod
    def _tu_dong(r) -> NhanVien | None:
        if r is None:
            return None
        return NhanVien(r["ma_nv"], r["ho_ten"], VaiTro(r["vai_tro"]), r["ten_dang_nhap"],
                        r["mat_khau_hash"], TrangThaiNhanVien(r["trang_thai"]))

    def tim_theo_ma(self, ma_nv):
        return self._tu_dong(self.db.execute("SELECT * FROM nhan_vien WHERE ma_nv=?", (ma_nv,)).fetchone())

    def tim_theo_ten_dang_nhap(self, ten_dang_nhap):
        return self._tu_dong(self.db.execute(
            "SELECT * FROM nhan_vien WHERE ten_dang_nhap=?", (ten_dang_nhap,)).fetchone())

    def luu(self, nv: NhanVien) -> None:   # dùng cho seed
        self.db.execute(
            """INSERT INTO nhan_vien VALUES (?,?,?,?,?,?)
               ON CONFLICT(ma_nv) DO UPDATE SET ho_ten=excluded.ho_ten,
                 ten_dang_nhap=excluded.ten_dang_nhap, mat_khau_hash=excluded.mat_khau_hash,
                 vai_tro=excluded.vai_tro, trang_thai=excluded.trang_thai""",
            (nv.ma_nv, nv.ho_ten, nv.ten_dang_nhap, nv.mat_khau_hash,
             nv.vai_tro.value, nv.trang_thai.value))


# === repositories/ban_hang/phien_lam_viec_repository.py ===
from datetime import datetime



def _dt(s):
    return datetime.fromisoformat(s) if s else None


class PhienLamViecRepository:
    def __init__(self, ket_noi_db):
        self.db = ket_noi_db

    def tim_theo_ma_bam(self, ma_bam):
        r = self.db.execute("SELECT * FROM phien_lam_viec WHERE ma_bam=?", (ma_bam,)).fetchone()
        if r is None:
            return None
        return PhienLamViec(r["ma_bam"], r["ma_nv"], _dt(r["thoi_diem_dang_nhap"]),
                            _dt(r["het_han_luc"]), r["csrf_token"])

    def luu(self, p: PhienLamViec) -> None:
        self.db.execute(
            """INSERT INTO phien_lam_viec VALUES (?,?,?,?,?)
               ON CONFLICT(ma_bam) DO UPDATE SET ma_nv=excluded.ma_nv,
                 thoi_diem_dang_nhap=excluded.thoi_diem_dang_nhap,
                 het_han_luc=excluded.het_han_luc, csrf_token=excluded.csrf_token""",
            (p.ma_bam, p.ma_nv, p.thoi_diem_dang_nhap and p.thoi_diem_dang_nhap.isoformat(),
             p.het_han_luc.isoformat(), p.csrf_token))

    def thu_hoi(self, ma_bam) -> None:
        self.db.execute("DELETE FROM phien_lam_viec WHERE ma_bam=?", (ma_bam,))

    def xoa_het_han(self, bay_gio: datetime) -> None:
        self.db.execute("DELETE FROM phien_lam_viec WHERE het_han_luc<=?", (bay_gio.isoformat(),))


# === services/ban_hang/xac_thuc_service.py ===
import hmac
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone
from hashlib import sha256

from werkzeug.security import check_password_hash, generate_password_hash

from kho_ban_hang.module_kho.contracts import chuoi_bat_buoc
from kho_ban_hang.chung.loi_va_enum import VaiTro
from kho_ban_hang.chung.loi_va_enum import ChuaDangNhap, KhongCoQuyen, LoiDuLieu, QuaSoLanThu, SaiCSRF

_BAM_GIA = generate_password_hash("khong-ai-dung-mat-khau-nay")  # cân thời gian khi sai tên


class BoDemThuDangNhap:
    """Đếm lần đăng nhập SAI theo tên đăng nhập, trong bộ nhớ tiến trình. Chạy nhiều tiến trình thì chuyển sang bảng SQLite."""

    def __init__(self, toi_da: int, cua_so_giay: int, dong_ho=time.monotonic):
        self.toi_da, self.cua_so, self.dong_ho = toi_da, cua_so_giay, dong_ho
        self._d: dict[str, list[float]] = {}
        self._khoa = threading.Lock()

    def _don(self, k):
        moc = self.dong_ho() - self.cua_so
        self._d[k] = [t for t in self._d.get(k, []) if t > moc]
        return self._d[k]

    def bi_khoa(self, k: str) -> bool:
        with self._khoa:
            return len(self._don(k)) >= self.toi_da

    def ghi_that_bai(self, k: str) -> None:
        with self._khoa:
            self._don(k).append(self.dong_ho())

    def xoa(self, k: str) -> None:
        with self._khoa:
            self._d.pop(k, None)


class XacThucService(IXacThuc):
    def __init__(self, nhan_vien_repo, phien_repo, cau_hinh, bo_dem: BoDemThuDangNhap, dong_ho=None):
        self.nv_repo, self.phien_repo, self.cau_hinh, self.bo_dem = (
            nhan_vien_repo, phien_repo, cau_hinh, bo_dem)
        self.dong_ho = dong_ho or (lambda: datetime.now(timezone.utc))

    # nội bộ
    def _bam(self, ma_phien_web: str) -> str:   # cookie giữ mã ngẫu nhiên, DB chỉ giữ bản băm
        return hmac.new(self.cau_hinh.khoa_bi_mat.encode(), ma_phien_web.encode(), sha256).hexdigest()

    def _tao_phien(self, ma_nv: str | None = None) -> tuple[str, PhienLamViec]:
        ma_web, bay_gio = secrets.token_urlsafe(32), self.dong_ho()
        phien = PhienLamViec(self._bam(ma_web), ma_nv, bay_gio if ma_nv else None,
                             bay_gio + timedelta(hours=self.cau_hinh.thoi_han_phien_gio),
                             secrets.token_urlsafe(32))
        self.phien_repo.luu(phien)
        return ma_web, phien

    def _tim_hop_le(self, ma_phien_web: str | None) -> PhienLamViec | None:
        if not ma_phien_web:
            return None
        phien = self.phien_repo.tim_theo_ma_bam(self._bam(ma_phien_web))
        if phien and phien.het_han(self.dong_ho()):
            self.phien_repo.thu_hoi(phien.ma_bam)
            return None
        return phien

    def _nhan_vien_dang_dung(self, phien: PhienLamViec) -> NhanVien | None:
        """Đọc lại từ DB mỗi lần: đổi vai trò hoặc khóa tài khoản có hiệu lực ngay."""
        nv = self.nv_repo.tim_theo_ma(phien.ma_nv) if phien.ma_nv else None
        if phien.ma_nv and (nv is None or not nv.dang_hoat_dong):
            self.phien_repo.thu_hoi(phien.ma_bam)
            return None
        return nv

    # API
    def lay_phien(self, ma_phien_web: str | None) -> PhienHienTai:
        phien = self._tim_hop_le(ma_phien_web)
        nv = self._nhan_vien_dang_dung(phien) if phien else None
        if phien is None or (phien.ma_nv and nv is None):
            ma_moi, phien = self._tao_phien()
            return PhienHienTai(phien, None, ma_moi)
        return PhienHienTai(phien, nv)

    def csrf_hien_tai(self, ma_phien_web: str | None) -> str:
        """Mã CSRF của phiên hợp lệ (không tạo phiên mới); chuỗi rỗng nếu chưa có phiên."""
        phien = self._tim_hop_le(ma_phien_web)
        return phien.csrf_token if phien else ""

    def kiem_tra_csrf(self, ma_phien_web: str | None, csrf_header: str | None) -> None:
        phien = self._tim_hop_le(ma_phien_web)
        if phien is None or not csrf_header or not hmac.compare_digest(
                phien.csrf_token.encode(), csrf_header.encode()):
            raise SaiCSRF("CSRF_KHONG_HOP_LE", "Phiên làm việc hoặc mã CSRF không hợp lệ")

    def dang_nhap(self, ten_dang_nhap, mat_khau, ma_phien_web) -> PhienHienTai:
        ten = chuoi_bat_buoc(ten_dang_nhap, "ten_dang_nhap")
        khoa = ten.lower()
        if self.bo_dem.bi_khoa(khoa):
            raise QuaSoLanThu("QUA_SO_LAN_THU", "Thử đăng nhập quá nhiều lần, hãy đợi rồi thử lại")
        nv = self.nv_repo.tim_theo_ten_dang_nhap(ten)
        if mat_khau is None:
            dung_mat_khau = True
        elif not isinstance(mat_khau, str) or not mat_khau:
            raise LoiDuLieu("DU_LIEU_KHONG_HOP_LE", "Vui lòng nhập mật khẩu", "mat_khau")
        else:
            bam = nv.mat_khau_hash if nv else _BAM_GIA
            dung_mat_khau = check_password_hash(bam, mat_khau)
        if nv is None or not nv.dang_hoat_dong or not dung_mat_khau:
            self.bo_dem.ghi_that_bai(khoa)
            raise ChuaDangNhap("SAI_THONG_TIN", "Tên đăng nhập không hợp lệ" if mat_khau is None else "Tên đăng nhập hoặc mật khẩu không hợp lệ")
        self.bo_dem.xoa(khoa)
        cu = self._tim_hop_le(ma_phien_web)
        if cu:
            self.phien_repo.thu_hoi(cu.ma_bam)           # thay phiên ẩn danh: chống session fixation
        self.phien_repo.xoa_het_han(self.dong_ho())
        ma_moi, phien = self._tao_phien(nv.ma_nv)
        return PhienHienTai(phien, nv, ma_moi)

    def dang_xuat(self, ma_phien_web) -> None:
        if ma_phien_web:
            self.phien_repo.thu_hoi(self._bam(ma_phien_web))

    def yeu_cau_vai_tro(self, ma_phien_web, *vai_tro_cho_phep: VaiTro) -> NhanVien:
        phien = self._tim_hop_le(ma_phien_web)
        nv = self._nhan_vien_dang_dung(phien) if phien else None
        if nv is None:
            raise ChuaDangNhap("CHUA_DANG_NHAP", "Cần đăng nhập")
        if vai_tro_cho_phep and not any(nv.co_vai_tro(v) for v in vai_tro_cho_phep):
            raise KhongCoQuyen("KHONG_DU_QUYEN", "Không đủ quyền thực hiện thao tác này")
        return nv


# === controllers/phan_hoi.py ===
from dataclasses import dataclass
from typing import Any


@dataclass
class PhanHoi:
    """Kết quả controller; lớp web đổi thành HTTP response."""
    du_lieu: Any
    status: int = 200
    dat_cookie: str | None = None     # mã phiên ngẫu nhiên cần đặt vào cookie
    xoa_cookie: bool = False


# === controllers/xac_thuc_controller.py ===
from kho_ban_hang.chung.loi_va_enum import VaiTro
from kho_ban_hang.chung.loi_va_enum import LoiDuLieu

TRANG_CHU = {VaiTro.NV_KHO: "/kho", VaiTro.NV_BAN_HANG: "/ban-hang"}


def trang_chu_cua(nhan_vien) -> str:
    return TRANG_CHU[nhan_vien.vai_tro]


def _cau_truc_phien(ph) -> dict:
    nv = ph.nhan_vien
    return {"da_dang_nhap": nv is not None,
            "nguoi_dung": None if nv is None else
            {"ma_nv": nv.ma_nv, "ho_ten": nv.ho_ten, "vai_tro": nv.vai_tro.value},
            "csrf_token": ph.phien.csrf_token}


class XacThucController:
    """Cookie và CSRF đã được lớp web kiểm tra trước (before_request); controller nhận mã
    phiên thô, gọi service rồi báo lớp web đặt hoặc xóa cookie."""

    def __init__(self, xac_thuc):
        self.xac_thuc = xac_thuc

    def lay_phien(self, ma_phien_web) -> PhanHoi:
        ph = self.xac_thuc.lay_phien(ma_phien_web)
        return PhanHoi(_cau_truc_phien(ph), 200, dat_cookie=ph.ma_phien_web_moi)

    def dang_nhap(self, ma_phien_web, du_lieu: dict) -> PhanHoi:
        ph = self.xac_thuc.dang_nhap(du_lieu.get("ten_dang_nhap"), du_lieu.get("mat_khau"),
                                     ma_phien_web)
        kq = _cau_truc_phien(ph)
        kq["trang_chu"] = trang_chu_cua(ph.nhan_vien)
        return PhanHoi(kq, 200, dat_cookie=ph.ma_phien_web_moi)

    def dang_xuat(self, ma_phien_web) -> PhanHoi:
        self.xac_thuc.dang_xuat(ma_phien_web)
        return PhanHoi({"trang_chu": "/dang-nhap"}, 200, xoa_cookie=True)


# === web/chung.py ===
from flask import current_app, g, jsonify, redirect, request

from kho_ban_hang.chung.loi_va_enum import NghiepVuError
from kho_ban_hang.chung.loi_va_enum import LoiDuLieu

TEN_COOKIE = "kbh_session"


def container():
    if "container" not in g:
        from kho_ban_hang.container import Container
        e = current_app.extensions["kbh"]
        g.container = Container(e["cau_hinh"], e["bo_dem_thu"], e.get("kho_gia"),
                                e.get("tra_cuu_gia"), e.get("dong_ho"))
    return g.container


def doc_cookie() -> str | None:
    return request.cookies.get(TEN_COOKIE)


def doc_json() -> dict:
    d = request.get_json(silent=True)
    if not isinstance(d, dict):
        raise LoiDuLieu("DU_LIEU_KHONG_HOP_LE", "Thân yêu cầu phải là một đối tượng JSON")
    return d


def tra_phan_hoi(ph: PhanHoi):
    resp = jsonify({"du_lieu": ph.du_lieu})
    resp.status_code = ph.status
    cau_hinh = current_app.extensions["kbh"]["cau_hinh"]
    if ph.dat_cookie:
        resp.set_cookie(TEN_COOKIE, ph.dat_cookie, max_age=cau_hinh.thoi_han_phien_gio * 3600,
                        httponly=True, samesite="Lax", path="/",
                        secure=cau_hinh.cookie_secure or request.is_secure)
    if ph.xoa_cookie:
        resp.delete_cookie(TEN_COOKIE, path="/", httponly=True, samesite="Lax",
                           secure=cau_hinh.cookie_secure or request.is_secure)
    return resp


def tra_loi(e: NghiepVuError):
    resp = jsonify({"loi": {"ma_loi": e.ma_loi, "thong_bao": e.thong_bao, "truong": e.truong}})
    resp.status_code = e.status
    return resp


def bao_ve_trang(*vai_tro):
    """Trả None nếu được phép xem trang, ngược lại trả redirect."""
    try:
        container().xac_thuc.yeu_cau_vai_tro(doc_cookie(), *vai_tro)
        return None
    except NghiepVuError as e:
        return redirect("/dang-nhap" if e.status == 401 else "/")


# === web/xac_thuc_routes.py ===
from flask import Blueprint, redirect, render_template

from kho_ban_hang.chung.loi_va_enum import NghiepVuError

bp = Blueprint("xac_thuc", __name__)


@bp.get("/")
def trang_goc():
    try:
        nv = container().xac_thuc.yeu_cau_vai_tro(doc_cookie())
    except NghiepVuError:
        return redirect("/dang-nhap")
    return redirect(trang_chu_cua(nv))


@bp.get("/dang-nhap")
def trang_dang_nhap():
    try:
        nv = container().xac_thuc.yeu_cau_vai_tro(doc_cookie())
        return redirect(trang_chu_cua(nv))
    except NghiepVuError:
        return render_template("xac_thuc/dang_nhap.html")


@bp.get("/api/xac-thuc/phien")
def lay_phien():
    return tra_phan_hoi(container().xac_thuc_controller.lay_phien(doc_cookie()))


@bp.post("/api/xac-thuc/dang-nhap")
def dang_nhap():
    return tra_phan_hoi(container().xac_thuc_controller.dang_nhap(doc_cookie(), doc_json()))


@bp.post("/api/xac-thuc/dang-xuat")
def dang_xuat():
    return tra_phan_hoi(container().xac_thuc_controller.dang_xuat(doc_cookie()))
