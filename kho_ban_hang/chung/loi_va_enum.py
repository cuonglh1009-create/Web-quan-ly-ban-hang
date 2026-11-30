# === domain/enums_chung.py ===
from enum import Enum


class VaiTro(str, Enum):
    NV_KHO = "NV_KHO"
    NV_BAN_HANG = "NV_BAN_HANG"


class TrangThaiNhanVien(str, Enum):
    HOAT_DONG = "HOAT_DONG"
    NGUNG_HOAT_DONG = "NGUNG_HOAT_DONG"


class TrangThaiDonHang(str, Enum):
    NHAP = "NHAP"
    CHO_THANH_TOAN = "CHO_THANH_TOAN"
    DA_THANH_TOAN = "DA_THANH_TOAN"
    DA_HUY = "DA_HUY"


class TrangThaiKhuyenMai(str, Enum):
    HOAT_DONG = "HOAT_DONG"
    NGUNG = "NGUNG"


class TrangThaiThanhToan(str, Enum):
    THANH_CONG = "THANH_CONG"
    THAT_BAI = "THAT_BAI"


class PhuongThucThanhToan(str, Enum):
    TIEN_MAT = "TIEN_MAT"
    CHUYEN_KHOAN = "CHUYEN_KHOAN"


# === domain/enums_kho.py ===
from enum import StrEnum


class TrangThaiSanPham(StrEnum):
    KINH_DOANH = "KINH_DOANH"
    NGUNG_KINH_DOANH = "NGUNG_KINH_DOANH"


class TrangThaiDanhMuc(StrEnum):
    HOAT_DONG = "HOAT_DONG"
    NGUNG_HOAT_DONG = "NGUNG_HOAT_DONG"


class TrangThaiNhaCungCap(StrEnum):
    HOAT_DONG = "HOAT_DONG"
    NGUNG_HOAT_DONG = "NGUNG_HOAT_DONG"


class TrangThaiPhieuNhap(StrEnum):
    NHAP = "NHAP"
    DA_XAC_NHAN = "DA_XAC_NHAN"


class LoaiSanPham(StrEnum):
    DIEN_TU = "DIEN_TU"
    THUC_PHAM = "THUC_PHAM"
    THOI_TRANG = "THOI_TRANG"


class LoaiCanhBao(StrEnum):
    TON_THAP = "TON_THAP"
    SAP_HET_HAN = "SAP_HET_HAN"


# === domain/errors.py ===
class NghiepVuError(Exception):
    ma_loi = "NGHIEP_VU"
    status = 400

    def __init__(self, thong_bao: str, truong: str | None = None):
        super().__init__(thong_bao)
        self.thong_bao = thong_bao
        self.truong = truong


class DuLieuKhongHopLeError(NghiepVuError):
    ma_loi = "DU_LIEU_KHONG_HOP_LE"


class KhongTimThayError(NghiepVuError):
    ma_loi = "KHONG_TIM_THAY"
    status = 404


class TrangThaiKhongHopLeError(NghiepVuError):
    ma_loi = "TRANG_THAI_KHONG_HOP_LE"
    status = 409


class ChuaDangNhapError(NghiepVuError):
    ma_loi = "CHUA_DANG_NHAP"
    status = 401


class KhongDuQuyenError(NghiepVuError):
    ma_loi = "KHONG_DU_QUYEN"
    status = 403


class CsrfKhongHopLeError(NghiepVuError):
    ma_loi = "CSRF_KHONG_HOP_LE"
    status = 403


# === domain/errors_kho.py ===
class KhongDuTonKhoError(NghiepVuError):
    ma_loi = "KHONG_DU_TON_KHO"
    status = 409


class TrungMaLoError(NghiepVuError):
    ma_loi = "TRUNG_MA_LO"
    status = 409


class HetHanSuDungError(NghiepVuError):
    ma_loi = "HET_HAN_SU_DUNG"
    status = 409


# === domain/errors_ban_hang.py ===
class LoiNghiepVu(NghiepVuError):
    def __init__(self, ma_loi: str, thong_bao: str, truong: str | None = None):
        NghiepVuError.__init__(self, thong_bao, truong)
        self.ma_loi = ma_loi


class LoiDuLieu(LoiNghiepVu, DuLieuKhongHopLeError):        # 400
    pass


class ChuaDangNhap(LoiNghiepVu, ChuaDangNhapError):         # 401
    pass


class KhongCoQuyen(LoiNghiepVu, KhongDuQuyenError):         # 403
    pass


class SaiCSRF(LoiNghiepVu, CsrfKhongHopLeError):            # 403
    pass


class KhongTimThay(LoiNghiepVu, KhongTimThayError):         # 404
    pass


class XungDot(LoiNghiepVu):
    status = 409


class QuaSoLanThu(LoiNghiepVu):
    status = 429
