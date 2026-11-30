# === domain/danh_muc.py ===
from dataclasses import dataclass

from ..chung.loi_va_enum import TrangThaiDanhMuc


@dataclass
class DanhMuc:
    ma_dm: str
    ten_dm: str
    mo_ta: str
    trang_thai: TrangThaiDanhMuc


# === domain/nha_cung_cap.py ===
from dataclasses import dataclass

from ..chung.loi_va_enum import TrangThaiNhaCungCap


@dataclass
class NhaCungCap:
    ma_ncc: str
    ten_ncc: str
    so_dien_thoai: str
    dia_chi: str
    trang_thai: TrangThaiNhaCungCap

    def dang_hoat_dong(self) -> bool:
        return self.trang_thai == TrangThaiNhaCungCap.HOAT_DONG


# === domain/san_pham.py ===
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal

from ..chung.loi_va_enum import LoaiSanPham, TrangThaiSanPham
from ..chung.loi_va_enum import DuLieuKhongHopLeError


@dataclass(frozen=True)
class SanPham(ABC):
    ma_sp: str
    ten_sp: str
    gia_niem_yet: int
    don_vi_tinh: str
    trang_thai: TrangThaiSanPham
    danh_muc: DanhMuc

    @property
    @abstractmethod
    def loai(self) -> LoaiSanPham: ...

    def co_the_ban(self) -> bool:
        return self.trang_thai == TrangThaiSanPham.KINH_DOANH

    @property
    def can_ngay_lo(self) -> bool:
        return False

    def __post_init__(self):
        self._kiem_tra_gia(self.gia_niem_yet)

    def cap_nhat_gia(self, gia_moi: int) -> None:
        self._kiem_tra_gia(gia_moi)
        object.__setattr__(self, "gia_niem_yet", gia_moi)

    @staticmethod
    def _kiem_tra_gia(gia_moi):
        if type(gia_moi) is not int or gia_moi <= 0:
            raise DuLieuKhongHopLeError("Giá niêm yết phải là số nguyên dương.")


@dataclass(frozen=True)
class HangDienTu(SanPham):
    thoi_gian_bao_hanh: int
    cong_suat: Decimal
    loai = LoaiSanPham.DIEN_TU


@dataclass(frozen=True)
class HangThucPham(SanPham):
    yeu_cau_bao_quan: str
    loai = LoaiSanPham.THUC_PHAM

    @property
    def can_ngay_lo(self) -> bool:
        return True


@dataclass(frozen=True)
class HangThoiTrang(SanPham):
    kich_co: str
    chat_lieu: str
    loai = LoaiSanPham.THOI_TRANG


# === domain/san_pham_factory.py ===
from abc import ABC, abstractmethod
from decimal import Decimal

from ..chung.loi_va_enum import LoaiSanPham


class SanPhamFactory(ABC):
    @abstractmethod
    def tao(self, du_lieu: dict) -> SanPham: ...

    @staticmethod
    def tao_san_pham(loai: LoaiSanPham, du_lieu: dict) -> SanPham:
        return _FACTORIES[LoaiSanPham(loai)].tao(du_lieu)


class HangDienTuFactory(SanPhamFactory):
    def tao(self, du_lieu: dict) -> SanPham:
        return HangDienTu(**{**du_lieu, "cong_suat": Decimal(str(du_lieu["cong_suat"]))})


class HangThucPhamFactory(SanPhamFactory):
    def tao(self, du_lieu: dict) -> SanPham:
        return HangThucPham(**du_lieu)


class HangThoiTrangFactory(SanPhamFactory):
    def tao(self, du_lieu: dict) -> SanPham:
        return HangThoiTrang(**du_lieu)


_FACTORIES = {
    LoaiSanPham.DIEN_TU: HangDienTuFactory(),
    LoaiSanPham.THUC_PHAM: HangThucPhamFactory(),
    LoaiSanPham.THOI_TRANG: HangThoiTrangFactory(),
}


# === domain/lo_hang.py ===
from dataclasses import dataclass
from datetime import date

from ..chung.loi_va_enum import DuLieuKhongHopLeError
from ..chung.loi_va_enum import KhongDuTonKhoError


@dataclass(frozen=True)
class LoHang:
    ma_lo: str
    san_pham: SanPham
    ngay_nhap: date
    ngay_san_xuat: date | None
    han_su_dung: date | None
    so_luong_con_lai: int
    gia_nhap: int

    def __post_init__(self):
        if type(self.so_luong_con_lai) is not int or self.so_luong_con_lai < 0:
            raise DuLieuKhongHopLeError("Tồn kho phải là số nguyên không âm.")
        if type(self.gia_nhap) is not int or self.gia_nhap <= 0:
            raise DuLieuKhongHopLeError("Giá nhập phải là số nguyên dương.")

    def con_han_su_dung(self, ngay: date) -> bool:
        return self.han_su_dung is None or ngay <= self.han_su_dung

    def so_ngay_den_han(self, ngay: date) -> int | None:
        if self.han_su_dung is None:
            return None
        return (self.han_su_dung - ngay).days

    def giam_ton(self, so_luong: int) -> None:
        if type(so_luong) is not int or so_luong <= 0:
            raise DuLieuKhongHopLeError("Lượng xuất phải là số nguyên dương.")
        if so_luong > self.so_luong_con_lai:
            raise KhongDuTonKhoError(f"Lô {self.ma_lo} thiếu tồn thực tế.")
        object.__setattr__(self, "so_luong_con_lai", self.so_luong_con_lai - so_luong)


@dataclass(frozen=True)
class GiuHang:
    ma_don: str
    lo_hang: LoHang
    so_luong: int

    def khoa(self) -> tuple[str, str]:
        return self.ma_don, self.lo_hang.ma_lo


# === domain/phieu_nhap.py ===
from dataclasses import dataclass
from datetime import date

from ..chung.loi_va_enum import TrangThaiPhieuNhap
from ..chung.loi_va_enum import DuLieuKhongHopLeError, TrangThaiKhongHopLeError
from ..chung.loi_va_enum import TrungMaLoError
from ..chung.xac_thuc import NhanVien


@dataclass(frozen=True)
class ChiTietPhieuNhap:
    san_pham: SanPham
    so_luong_nhap: int
    gia_nhap: int
    lo_hang: LoHang

    def kiem_tra_hop_le(self, ngay_nhap: date, tien_to: str = "") -> None:
        lo = self.lo_hang
        if lo.san_pham.ma_sp != self.san_pham.ma_sp:
            raise DuLieuKhongHopLeError("Sản phẩm của lô không khớp dòng phiếu.", tien_to + "ma_sp")
        if lo.ngay_nhap != ngay_nhap:
            raise DuLieuKhongHopLeError("Ngày nhập lô không khớp ngày phiếu.", tien_to + "ngay_nhap")
        if lo.so_luong_con_lai != self.so_luong_nhap or lo.gia_nhap != self.gia_nhap:
            raise DuLieuKhongHopLeError("Số lượng hoặc giá nhập của lô không khớp dòng phiếu.", tien_to + "so_luong_nhap")
        for ten, gia_tri in (("so_luong_nhap", self.so_luong_nhap), ("gia_nhap", self.gia_nhap)):
            if type(gia_tri) is not int or gia_tri <= 0:
                raise DuLieuKhongHopLeError("Phải là số nguyên dương.", tien_to + ten)
        if self.san_pham.can_ngay_lo:
            for ten in ("ngay_san_xuat", "han_su_dung"):
                if getattr(lo, ten) is None:
                    raise DuLieuKhongHopLeError("Thực phẩm cần khai báo ngày này.", tien_to + ten)
        if lo.ngay_san_xuat and lo.ngay_san_xuat > ngay_nhap:
            raise DuLieuKhongHopLeError("Ngày sản xuất phải trước hoặc bằng ngày nhập.", tien_to + "ngay_san_xuat")
        if lo.han_su_dung and lo.han_su_dung < ngay_nhap:
            raise DuLieuKhongHopLeError("Hạn sử dụng phải từ ngày nhập trở đi.", tien_to + "han_su_dung")


class PhieuNhapKho:
    def __init__(
        self, ma_phieu: str, ngay_nhap: date, nguoi_lap: NhanVien,
        nha_cung_cap: NhaCungCap, trang_thai=TrangThaiPhieuNhap.NHAP, chi_tiet=(),
    ):
        self.ma_phieu = ma_phieu
        self.ngay_nhap = ngay_nhap
        self.nguoi_lap = nguoi_lap
        self.nha_cung_cap = nha_cung_cap
        self._trang_thai = TrangThaiPhieuNhap(trang_thai)
        self._chi_tiet = list(chi_tiet)
        self._ma_lo = set()
        for i, dong in enumerate(self._chi_tiet):
            self._them_ma_lo(dong.lo_hang.ma_lo, i)

    def _them_ma_lo(self, ma_lo, vi_tri):
        if ma_lo in self._ma_lo:
            raise TrungMaLoError("Mã lô bị lặp trong phiếu.", f"dong[{vi_tri}].ma_lo")
        self._ma_lo.add(ma_lo)

    @property
    def trang_thai(self) -> TrangThaiPhieuNhap:
        return self._trang_thai

    @property
    def chi_tiet(self) -> tuple[ChiTietPhieuNhap, ...]:
        return tuple(self._chi_tiet)

    def them_chi_tiet(self, chi_tiet: ChiTietPhieuNhap) -> None:
        if self.trang_thai != TrangThaiPhieuNhap.NHAP:
            raise TrangThaiKhongHopLeError("Chỉ có thể thêm dòng vào phiếu nháp.")
        chi_tiet.kiem_tra_hop_le(self.ngay_nhap, f"dong[{len(self.chi_tiet)}].")
        self._them_ma_lo(chi_tiet.lo_hang.ma_lo, len(self._chi_tiet))
        self._chi_tiet.append(chi_tiet)

    def kiem_tra_truoc_xac_nhan(self, ngay_xac_nhan: date) -> None:
        if self.ngay_nhap > ngay_xac_nhan:
            raise DuLieuKhongHopLeError("Ngày nhập nằm trong tương lai.", "ngay_nhap")
        if not self.nha_cung_cap.dang_hoat_dong():
            raise DuLieuKhongHopLeError("Nhà cung cấp đã ngừng hoạt động.", "ma_ncc")
        if not self.chi_tiet:
            raise DuLieuKhongHopLeError("Phiếu phải có ít nhất một dòng.", "dong")
        for i, chi_tiet in enumerate(self.chi_tiet):
            chi_tiet.kiem_tra_hop_le(self.ngay_nhap, f"dong[{i}].")

    def xac_nhan(self, ngay_xac_nhan: date) -> list[LoHang]:
        if self.trang_thai == TrangThaiPhieuNhap.DA_XAC_NHAN:
            return []
        self.kiem_tra_truoc_xac_nhan(ngay_xac_nhan)
        self._trang_thai = TrangThaiPhieuNhap.DA_XAC_NHAN
        return [chi_tiet.lo_hang for chi_tiet in self.chi_tiet]
