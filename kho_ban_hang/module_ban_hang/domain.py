# === domain/khach_hang.py ===
from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal
from ..chung.loi_va_enum import LoiDuLieu


class KhachHang(ABC):
    la_vip = False

    def __init__(self, ma_kh: str, ho_ten: str, so_dien_thoai: str, dia_chi: str,
                 diem_tich_luy: int = 0):
        self.ma_kh, self.ho_ten = ma_kh, ho_ten
        self.so_dien_thoai, self.dia_chi = so_dien_thoai, dia_chi
        if type(diem_tich_luy) is not int or diem_tich_luy < 0:
            raise LoiDuLieu("DIEM_KHONG_HOP_LE", "Điểm phải là số nguyên không âm", "diem_tich_luy")
        self._diem_tich_luy = diem_tich_luy

    @property
    def diem_tich_luy(self) -> int:
        return self._diem_tich_luy

    @abstractmethod
    def tinh_chiet_khau(self, cau_hinh) -> Decimal:
        """Trả TỶ LỆ (vd 0.05), không phải số tiền."""

    def cong_diem(self, so_tien_thuc_tra: int, cau_hinh) -> bool:
        """Cộng điểm theo số tiền thực trả. True nếu khách thường vừa đủ ngưỡng nâng VIP."""  # QT10
        if type(so_tien_thuc_tra) is not int or so_tien_thuc_tra < 0:
            raise LoiDuLieu("TIEN_TICH_DIEM_KHONG_HOP_LE", "Tiền tích điểm phải là số nguyên không âm", "so_tien_thuc_tra")
        if cau_hinh.so_tien_moi_diem > 0 and so_tien_thuc_tra > 0:
            self._diem_tich_luy += so_tien_thuc_tra // cau_hinh.so_tien_moi_diem
        return (not self.la_vip) and self.diem_tich_luy >= cau_hinh.nguong_diem_vip


class KhachThuong(KhachHang):
    def tinh_chiet_khau(self, cau_hinh) -> Decimal:
        return cau_hinh.ty_le_chiet_khau_thuong


class KhachVIP(KhachHang):
    la_vip = True

    def __init__(self, ma_kh, ho_ten, so_dien_thoai, dia_chi, diem_tich_luy=0,
                 ngay_len_hang: date | None = None):
        super().__init__(ma_kh, ho_ten, so_dien_thoai, dia_chi, diem_tich_luy)
        self.ngay_len_hang = ngay_len_hang

    def tinh_chiet_khau(self, cau_hinh) -> Decimal:
        return cau_hinh.ty_le_chiet_khau_vip


# === domain/khuyen_mai.py ===
from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal, ROUND_FLOOR

from kho_ban_hang.chung.loi_va_enum import TrangThaiKhuyenMai


class KhuyenMai(ABC):
    def __init__(self, ma_km: str, ten_km: str, ngay_bat_dau: date, ngay_ket_thuc: date,
                 gia_tri_don_toi_thieu: int = 0,
                 trang_thai: TrangThaiKhuyenMai = TrangThaiKhuyenMai.HOAT_DONG):
        self.ma_km, self.ten_km = ma_km, ten_km
        self.ngay_bat_dau, self.ngay_ket_thuc = ngay_bat_dau, ngay_ket_thuc
        self.gia_tri_don_toi_thieu, self.trang_thai = gia_tri_don_toi_thieu, trang_thai

    def ap_dung_duoc(self, tam_tinh: int, ngay: date) -> bool:  # QT07
        return (self.trang_thai == TrangThaiKhuyenMai.HOAT_DONG
                and self.ngay_bat_dau <= ngay <= self.ngay_ket_thuc   # gồm hai đầu mút
                and tam_tinh >= self.gia_tri_don_toi_thieu)

    @abstractmethod
    def tinh_giam(self, so_tien_sau_ck: int) -> int: ...


class KhuyenMaiPhanTram(KhuyenMai):
    """phan_tram_giam theo đơn vị phần trăm: 10 nghĩa là 10%."""

    def __init__(self, *args, phan_tram_giam: Decimal, giam_toi_da: int | None = None, **kw):
        super().__init__(*args, **kw)
        if not (Decimal(0) < phan_tram_giam <= Decimal(100)):
            raise ValueError("phan_tram_giam phải trong (0, 100]")
        self.phan_tram_giam, self.giam_toi_da = phan_tram_giam, giam_toi_da

    def tinh_giam(self, so_tien_sau_ck: int) -> int:
        giam = int((Decimal(so_tien_sau_ck) * self.phan_tram_giam / 100)
                   .to_integral_value(ROUND_FLOOR))
        if self.giam_toi_da is not None:
            giam = min(giam, self.giam_toi_da)
        return max(0, min(giam, so_tien_sau_ck))


class KhuyenMaiTienMat(KhuyenMai):
    def __init__(self, *args, so_tien_giam: int, **kw):
        super().__init__(*args, **kw)
        if so_tien_giam < 0:
            raise ValueError("so_tien_giam phải >= 0")
        self.so_tien_giam = so_tien_giam

    def tinh_giam(self, so_tien_sau_ck: int) -> int:
        return max(0, min(self.so_tien_giam, so_tien_sau_ck))


# === domain/don_hang.py ===
from datetime import date
from dataclasses import dataclass, replace
from decimal import Decimal, ROUND_FLOOR

from kho_ban_hang.chung.loi_va_enum import TrangThaiDonHang as TT
from kho_ban_hang.chung.loi_va_enum import LoiDuLieu, XungDot
from kho_ban_hang.module_ban_hang.domain import KhachHang
from kho_ban_hang.module_ban_hang.domain import KhuyenMai
from kho_ban_hang.chung.xac_thuc import NhanVien
from kho_ban_hang.module_kho.domain import SanPham


@dataclass(frozen=True)
class ChiTietDonHang:
    san_pham: SanPham
    so_luong: int
    don_gia: int

    def __post_init__(self):
        if type(self.so_luong) is not int or self.so_luong <= 0:
            raise LoiDuLieu("SO_LUONG_KHONG_HOP_LE", "Số lượng phải là số nguyên dương", "so_luong")
        if type(self.don_gia) is not int or self.don_gia <= 0:
            raise LoiDuLieu("GIA_KHONG_HOP_LE", "Đơn giá phải là số nguyên dương", "don_gia")

    def thanh_tien(self) -> int:
        return self.so_luong * self.don_gia


class DonHang:
    def __init__(self, ma_don: str, ngay_lap: date, trang_thai: TT, nhan_vien: NhanVien,
                 khach_hang: KhachHang | None = None,
                 chi_tiet: list[ChiTietDonHang] | None = None,
                 khuyen_mai: KhuyenMai | None = None,
                 giam_hang_khach: int = 0, giam_khuyen_mai: int = 0):
        self.ma_don, self.ngay_lap, self._trang_thai = ma_don, ngay_lap, TT(trang_thai)
        self.nhan_vien, self.khach_hang = nhan_vien, khach_hang
        self._chi_tiet = list(chi_tiet or ())
        self._vi_tri = {ct.san_pham.ma_sp: i for i, ct in enumerate(self._chi_tiet)}
        if len(self._vi_tri) != len(self._chi_tiet):
            raise LoiDuLieu("TRUNG_SAN_PHAM", "Chi tiết đơn chứa mã sản phẩm trùng", "dong")
        self.khuyen_mai = khuyen_mai
        self.giam_hang_khach, self.giam_khuyen_mai = giam_hang_khach, giam_khuyen_mai

    @property
    def trang_thai(self):
        return self._trang_thai

    @property
    def chi_tiet(self):
        return tuple(self._chi_tiet)

    #  lập đơn (trạng thái NHAP)
    def them_chi_tiet(self, san_pham: SanPham, so_luong: int) -> None:  # QT06
        if self.trang_thai != TT.NHAP:
            raise XungDot("DON_KHONG_SUA_DUOC", "Chỉ thêm dòng khi đơn đang ở trạng thái nháp")
        if isinstance(so_luong, bool) or not isinstance(so_luong, int) or so_luong <= 0:
            raise LoiDuLieu("SO_LUONG_KHONG_HOP_LE", "Số lượng phải là số nguyên dương", "so_luong")
        if not san_pham.co_the_ban():
            raise LoiDuLieu("SAN_PHAM_KHONG_BAN_DUOC",
                            f"Sản phẩm {san_pham.ma_sp} hiện không thể bán", "ma_sp")
        index = self._vi_tri.get(san_pham.ma_sp)
        if index is not None:
            ct = self._chi_tiet[index]
            self._chi_tiet[index] = replace(ct, so_luong=ct.so_luong+so_luong)
            return
        self._vi_tri[san_pham.ma_sp] = len(self._chi_tiet)
        self._chi_tiet.append(ChiTietDonHang(san_pham, so_luong, san_pham.gia_niem_yet))

    def tinh_tam_tinh(self) -> int:
        return sum(ct.thanh_tien() for ct in self.chi_tiet)

    def chot_chiet_khau_hang(self, cau_hinh) -> None:  # QT11
        if self.trang_thai != TT.NHAP:
            raise XungDot("DON_KHONG_SUA_DUOC", "Chiết khấu chỉ chốt khi lập đơn")
        if self.khach_hang is None:
            self.giam_hang_khach = 0
            return
        ty_le = self.khach_hang.tinh_chiet_khau(cau_hinh)
        self.giam_hang_khach = int((Decimal(self.tinh_tam_tinh()) * ty_le)
                                   .to_integral_value(ROUND_FLOOR))

    def xac_nhan_cho_thanh_toan(self) -> None:
        if self.trang_thai != TT.NHAP:
            raise XungDot("SAI_TRANG_THAI", "Đơn không ở trạng thái nháp")
        if not self.chi_tiet:
            raise LoiDuLieu("DONG_RONG", "Đơn phải có ít nhất một dòng", "dong")
        self._trang_thai = TT.CHO_THANH_TOAN

    #  khuyến mại
    def ap_dung_khuyen_mai(self, km: KhuyenMai, ngay: date) -> None:  # QT07
        if self.trang_thai != TT.CHO_THANH_TOAN:
            raise XungDot("SAI_TRANG_THAI", "Chỉ áp mã cho đơn đang chờ thanh toán")
        tam_tinh = self.tinh_tam_tinh()
        if not km.ap_dung_duoc(tam_tinh, ngay):
            # mã cũ được giữ nguyên khi mã mới không hợp lệ
            raise LoiDuLieu("KHUYEN_MAI_KHONG_HOP_LE",
                            "Mã khuyến mại không áp dụng được cho đơn này", "ma_km")
        self.khuyen_mai = km
        self.giam_khuyen_mai = km.tinh_giam(tam_tinh - self.giam_hang_khach)

    def so_phai_tra(self) -> int:
        return max(0, self.tinh_tam_tinh() - self.giam_hang_khach - self.giam_khuyen_mai)

    #  vòng đời
    def danh_dau_da_thanh_toan(self) -> None:
        if self.trang_thai != TT.CHO_THANH_TOAN:
            raise XungDot("SAI_TRANG_THAI", "Đơn không ở trạng thái chờ thanh toán")
        self._trang_thai = TT.DA_THANH_TOAN

    def huy(self) -> None:
        if self.trang_thai == TT.DA_THANH_TOAN:
            raise XungDot("DON_DA_THANH_TOAN", "Đơn đã thanh toán, không thể hủy")
        if self.trang_thai != TT.CHO_THANH_TOAN:
            raise XungDot("SAI_TRANG_THAI", "Chỉ hủy được đơn đang chờ thanh toán")
        self._trang_thai = TT.DA_HUY


# === domain/thanh_toan.py ===
import uuid
from abc import ABC
from datetime import datetime

from kho_ban_hang.chung.loi_va_enum import PhuongThucThanhToan, TrangThaiThanhToan


def moi_ma_gd() -> str:
    return "GD" + uuid.uuid4().hex[:12].upper()


class ThanhToan(ABC):
    phuong_thuc: PhuongThucThanhToan

    def __init__(self, ma_gd: str, don_hang, so_tien: int, thoi_diem: datetime,
                 trang_thai: TrangThaiThanhToan = TrangThaiThanhToan.THANH_CONG):
        self.ma_gd, self.don_hang, self.so_tien = ma_gd, don_hang, so_tien
        self.thoi_diem, self.trang_thai = thoi_diem, trang_thai


class ThanhToanTienMat(ThanhToan):
    phuong_thuc = PhuongThucThanhToan.TIEN_MAT

    def __init__(self, *args, tien_khach_dua: int, tien_thoi: int, **kw):
        super().__init__(*args, **kw)
        self.tien_khach_dua, self.tien_thoi = tien_khach_dua, tien_thoi


class ThanhToanChuyenKhoan(ThanhToan):
    phuong_thuc = PhuongThucThanhToan.CHUYEN_KHOAN

    def __init__(self, *args, ma_giao_dich_ngan_hang: str, ten_ngan_hang: str, **kw):
        super().__init__(*args, **kw)
        self.ma_giao_dich_ngan_hang, self.ten_ngan_hang = ma_giao_dich_ngan_hang, ten_ngan_hang


# === domain/hoa_don.py ===
from dataclasses import dataclass
from datetime import date

from ..chung.loi_va_enum import LoiDuLieu


@dataclass(frozen=True)
class HoaDon:
    """Số tiền đã chốt không thể bị gán lại sau khi tạo hóa đơn."""
    ma_hd: str
    don_hang: DonHang
    thanh_toan: ThanhToan
    ngay_xuat: date
    tong_tien_truoc_giam: int
    tong_giam: int
    tong_thanh_toan: int

    def __post_init__(self):
        for field in ("tong_tien_truoc_giam", "tong_giam", "tong_thanh_toan"):
            value = getattr(self, field)
            if type(value) is not int or value < 0:
                raise LoiDuLieu("TIEN_HOA_DON_KHONG_HOP_LE", "Tiền hóa đơn phải là số nguyên không âm", field)
        if self.tong_giam > self.tong_tien_truoc_giam or self.tong_thanh_toan != self.tong_tien_truoc_giam-self.tong_giam:
            raise LoiDuLieu("TONG_HOA_DON_KHONG_KHOP", "Tổng thanh toán không khớp tiền hàng và tổng giảm", "tong_thanh_toan")

    @classmethod
    def tu_don_hang(cls, don, thanh_toan, ngay: date) -> "HoaDon":
        """Chốt số liệu tại thời điểm xuất; một hóa đơn mỗi đơn nên mã suy ra từ mã đơn."""
        return cls("HD-" + don.ma_don, don, thanh_toan, ngay,
                   don.tinh_tam_tinh(), don.giam_hang_khach + don.giam_khuyen_mai,
                   don.so_phai_tra())
