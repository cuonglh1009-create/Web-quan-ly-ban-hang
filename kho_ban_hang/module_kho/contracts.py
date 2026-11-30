# === contracts/kiem_tra_dau_vao.py ===
from kho_ban_hang.chung.loi_va_enum import LoiDuLieu


def chuoi_bat_buoc(v, truong: str, toi_da: int = 100) -> str:
    if not isinstance(v, str) or not v.strip():
        raise LoiDuLieu("TRUONG_BAT_BUOC", "Trường này là bắt buộc", truong)
    v = v.strip()
    if len(v) > toi_da:
        raise LoiDuLieu("TRUONG_QUA_DAI", f"Tối đa {toi_da} ký tự", truong)
    return v


def chuoi_tuy_chon(v, truong: str, toi_da: int = 100) -> str | None:
    if v is None:
        return None
    if not isinstance(v, str):
        raise LoiDuLieu("DU_LIEU_KHONG_HOP_LE", "Nhập giá trị văn bản", truong)
    value = v.strip()
    if len(value) > toi_da:
        raise LoiDuLieu("TRUONG_QUA_DAI", f"Tối đa {toi_da} ký tự", truong)
    return value or None


def so_nguyen(v, truong: str, toi_thieu: int = 0, toi_da: int = 10**12) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or not (toi_thieu <= v <= toi_da):
        raise LoiDuLieu("SO_KHONG_HOP_LE",
                        f"Cần số nguyên trong khoảng {toi_thieu}..{toi_da}", truong)
    return v


# === contracts/san_pham_contract.py ===
from abc import ABC, abstractmethod

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .domain import SanPham


class ITraCuuSanPham(ABC):
    @abstractmethod
    def tim_theo_ma(self, ma_sp: str) -> SanPham: ...

    def tim_tat_ca(self) -> list[SanPham]:
        """Khả năng đọc danh mục cho UI; adapter dùng UI phải hiện thực phương thức này."""
        raise NotImplementedError("Adapter chưa hỗ trợ đọc danh mục sản phẩm")

    def lay_nha_cung_cap_theo_san_pham(self) -> dict[str, str]:
        """Nguồn cung từ phiếu đã xác nhận; adapter không có chứng từ trả map rỗng."""
        return {}

    def tim_nhieu(self, cac_ma) -> dict[str, SanPham]:
        return {ma: self.tim_theo_ma(ma) for ma in dict.fromkeys(cac_ma)}


# === contracts/kho_contract.py ===
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date

from ..chung.loi_va_enum import LoaiCanhBao


@dataclass(frozen=True)
class ChiTietDatHangDTO:
    ma_sp: str
    so_luong: int


@dataclass(frozen=True)
class CanhBaoDTO:
    loai: LoaiCanhBao
    noi_dung: str
    ma_sp: str | None = None
    ma_lo: str | None = None
    so_kha_dung: int | None = None
    han_su_dung: date | None = None


class IKho(ABC):
    @abstractmethod
    def lay_so_luong_kha_dung(self, ma_sp: str) -> int: ...

    def lay_so_luong_kha_dung_nhieu(self, ma_san_pham: list[str]) -> dict[str, int]:
        """Mặc định tương thích các hiện thực IKho; kho thật có thể tối ưu theo lượt."""
        return {ma: self.lay_so_luong_kha_dung(ma) for ma in dict.fromkeys(ma_san_pham)}

    @abstractmethod
    def giu_hang(self, ma_don: str, chi_tiet: list[ChiTietDatHangDTO]) -> None: ...

    @abstractmethod
    def xac_nhan_xuat_kho(self, ma_don: str) -> None: ...

    @abstractmethod
    def hoan_giu_hang(self, ma_don: str) -> None: ...


class IKhoObserver(ABC):
    @abstractmethod
    def cap_nhat(self, canh_bao: CanhBaoDTO) -> None: ...


# === contracts/kho_dto.py ===
from dataclasses import dataclass
from datetime import date

from ..chung.loi_va_enum import TrangThaiPhieuNhap


@dataclass(frozen=True)
class DongNhapDTO:
    ma_sp: str
    ma_lo: str
    so_luong_nhap: int
    gia_nhap: int
    ngay_san_xuat: date | None = None
    han_su_dung: date | None = None
    ten_sp: str | None = None


@dataclass(frozen=True)
class PhieuNhapDTO:
    ma_ncc: str
    ngay_nhap: date
    dong: list[DongNhapDTO]
    ten_ncc: str | None = None


@dataclass(frozen=True)
class PhieuNhapKetQuaDTO:
    ma_phieu: str
    ma_ncc: str
    ma_nv: str
    ngay_nhap: date
    trang_thai: TrangThaiPhieuNhap
    dong: list[DongNhapDTO]


@dataclass(frozen=True)
class BoLocLoDTO:
    ma_lo: str | None = None
    ma_sp: str | None = None


@dataclass(frozen=True)
class DongLoHangDTO:
    ma_lo: str
    ma_sp: str
    ngay_nhap: date
    ngay_san_xuat: date | None
    han_su_dung: date | None
    ton_thuc_te: int
    dang_giu: int
    kha_dung: int


@dataclass(frozen=True)
class KetQuaCanhBaoDTO:
    ton_thap: list[CanhBaoDTO]
    sap_het_han: list[CanhBaoDTO]
