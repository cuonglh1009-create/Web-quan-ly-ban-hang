# === contracts/ban_hang_dto.py ===
from dataclasses import asdict, dataclass, field

from kho_ban_hang.module_kho.contracts import ChiTietDatHangDTO
from kho_ban_hang.module_kho.contracts import chuoi_bat_buoc, chuoi_tuy_chon, so_nguyen
from kho_ban_hang.chung.loi_va_enum import LoiDuLieu

SO_LUONG_TOI_DA = 1_000_000   # giả định của TV2, chặn tràn số


class _DTO:
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class DuLieuLapDonDTO(_DTO):
    ma_kh: str | None
    dong: list[ChiTietDatHangDTO]
    ten_kh: str | None = None
    sdt_kh: str | None = None
    dia_chi_kh: str | None = None

    @classmethod
    def tu_json(cls, d: dict) -> "DuLieuLapDonDTO":
        ma_kh = d.get("ma_kh")
        ma_kh = None if ma_kh in (None, "") else chuoi_bat_buoc(ma_kh, "ma_kh")
        ten_kh = chuoi_tuy_chon(d.get("ten_kh"), "ten_kh", 160)
        sdt_kh = chuoi_tuy_chon(d.get("sdt_kh"), "sdt_kh", 40)
        dia_chi_kh = chuoi_tuy_chon(d.get("dia_chi_kh"), "dia_chi_kh", 500)
        raw = d.get("dong")
        if not isinstance(raw, list) or not raw:
            raise LoiDuLieu("DONG_RONG", "Đơn phải có ít nhất một dòng", "dong")
        dong = []
        for i, r in enumerate(raw):          # truong dạng dong[i].ma_sp để giao diện tô đúng dòng
            if not isinstance(r, dict):
                raise LoiDuLieu("DONG_KHONG_HOP_LE", "Dòng không hợp lệ", f"dong[{i}]")
            dong.append(ChiTietDatHangDTO(
                chuoi_bat_buoc(r.get("ma_sp"), f"dong[{i}].ma_sp"),
                so_nguyen(r.get("so_luong"), f"dong[{i}].so_luong", 1, SO_LUONG_TOI_DA)))
        return cls(ma_kh, dong, ten_kh, sdt_kh, dia_chi_kh)


@dataclass
class KetQuaLapDonDTO(_DTO):
    ma_don: str
    trang_thai: str
    tam_tinh: int
    giam_hang_khach: int
    giam_khuyen_mai: int
    so_phai_tra: int
    ma_kh: str | None = None
    ten_kh: str | None = None
    hang_kh: str | None = None
    dong: list[dict] = field(default_factory=list)

    @classmethod
    def tu_don_hang(cls, don) -> "KetQuaLapDonDTO":
        ma_kh = don.khach_hang.ma_kh if don.khach_hang else None
        ten_kh = don.khach_hang.ho_ten if don.khach_hang else None
        hang_kh = "VIP" if (don.khach_hang and getattr(don.khach_hang, "la_vip", False)) else ("THUONG" if don.khach_hang else None)
        return cls(don.ma_don, don.trang_thai.value, don.tinh_tam_tinh(),
                   don.giam_hang_khach, don.giam_khuyen_mai, don.so_phai_tra(),
                   ma_kh, ten_kh, hang_kh, [
                       {"ma_sp": ct.san_pham.ma_sp, "ten_sp": ct.san_pham.ten_sp,
                        "don_vi_tinh": ct.san_pham.don_vi_tinh, "so_luong": ct.so_luong,
                        "don_gia": ct.don_gia, "thanh_tien": ct.thanh_tien()}
                       for ct in don.chi_tiet
                   ])


@dataclass
class KetQuaThanhToanDTO(_DTO):
    ma_hd: str
    so_phai_tra: int
    tien_thoi: int | None
    da_hoan_tat_truoc_do: bool


@dataclass
class KetQuaHuyDonDTO(_DTO):
    ma_don: str
    trang_thai: str


@dataclass
class HoaDonDTO(_DTO):
    ma_hd: str
    ma_don: str
    ngay_xuat: str
    tong_tien_truoc_giam: int
    tong_giam: int
    tong_thanh_toan: int
    phuong_thuc: str
    tien_thoi: int | None
    dong: list[dict] = field(default_factory=list)   # ma_sp, so_luong, don_gia, thanh_tien


# === contracts/thanh_toan_contract.py ===
from abc import ABC, abstractmethod
from dataclasses import dataclass

from kho_ban_hang.module_kho.contracts import chuoi_bat_buoc, so_nguyen
from kho_ban_hang.module_ban_hang.domain import DonHang
from kho_ban_hang.chung.loi_va_enum import PhuongThucThanhToan
from kho_ban_hang.chung.loi_va_enum import LoiDuLieu
from kho_ban_hang.module_ban_hang.domain import ThanhToan


@dataclass
class ThongTinThanhToanDTO:
    phuong_thuc: PhuongThucThanhToan
    tien_khach_dua: int | None = None
    so_tien_doi_soat: int | None = None
    ten_ngan_hang: str | None = None
    ma_giao_dich_ngan_hang: str | None = None

    @classmethod
    def tu_json(cls, phuong_thuc, thong_tin) -> "ThongTinThanhToanDTO":
        try:
            pt = PhuongThucThanhToan(phuong_thuc)
        except ValueError:
            raise LoiDuLieu("PHUONG_THUC_KHONG_HOP_LE",
                            "phuong_thuc phải là TIEN_MAT hoặc CHUYEN_KHOAN", "phuong_thuc")
        tt = thong_tin if isinstance(thong_tin, dict) else {}
        if pt == PhuongThucThanhToan.TIEN_MAT:
            return cls(pt, tien_khach_dua=so_nguyen(tt.get("tien_khach_dua"),
                                                   "thong_tin.tien_khach_dua"))
        return cls(pt,
                   so_tien_doi_soat=so_nguyen(tt.get("so_tien_doi_soat"),
                                              "thong_tin.so_tien_doi_soat"),
                   ten_ngan_hang=chuoi_bat_buoc(tt.get("ten_ngan_hang"), "thong_tin.ten_ngan_hang"),
                   ma_giao_dich_ngan_hang=chuoi_bat_buoc(tt.get("ma_giao_dich_ngan_hang"),
                                                         "thong_tin.ma_giao_dich_ngan_hang"))


class IPhuongThucThanhToan(ABC):
    """Strategy. Chỉ tính và trả kết quả; service mới là nơi lưu trong giao dịch."""

    @abstractmethod
    def xu_ly(self, don_hang: DonHang, thong_tin: ThongTinThanhToanDTO) -> ThanhToan: ...
