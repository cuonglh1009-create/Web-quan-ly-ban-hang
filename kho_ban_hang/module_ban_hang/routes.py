# === controllers/ban_hang_controller.py ===
from kho_ban_hang.module_ban_hang.contracts import DuLieuLapDonDTO
from kho_ban_hang.module_ban_hang.contracts import ThongTinThanhToanDTO
from kho_ban_hang.chung.xac_thuc import PhanHoi
from kho_ban_hang.chung.loi_va_enum import VaiTro


class BanHangController:
    """Mỗi hàm nhận thêm ma_phien_web (so với đặc tả) vì cần lấy NhanVien từ phiên."""

    def __init__(self, xac_thuc, ban_hang, thanh_toan_service):
        self.xac_thuc, self.ban_hang, self.thanh_toan_service = xac_thuc, ban_hang, thanh_toan_service

    def _nv(self, ma_phien_web):
        return self.xac_thuc.yeu_cau_vai_tro(ma_phien_web, VaiTro.NV_BAN_HANG)

    def lap_don_va_giu_hang(self, ma_phien_web, du_lieu: dict) -> PhanHoi:
        nv = self._nv(ma_phien_web)
        kq = self.ban_hang.tao_don_va_giu_hang(DuLieuLapDonDTO.tu_json(du_lieu), nv)
        return PhanHoi(kq.to_dict(), 201)

    def tra_cuu_don(self, ma_phien_web, ma_don) -> PhanHoi:
        return PhanHoi(self.ban_hang.tra_cuu_don(ma_don, self._nv(ma_phien_web)).to_dict())

    def ap_dung_khuyen_mai(self, ma_phien_web, ma_don, du_lieu: dict) -> PhanHoi:
        nv = self._nv(ma_phien_web)
        return PhanHoi(self.ban_hang.ap_dung_khuyen_mai(ma_don, du_lieu.get("ma_km"), nv).to_dict())

    def thanh_toan_va_xuat_hoa_don(self, ma_phien_web, ma_don, du_lieu: dict) -> PhanHoi:
        nv = self._nv(ma_phien_web)
        tt = ThongTinThanhToanDTO.tu_json(du_lieu.get("phuong_thuc"), du_lieu.get("thong_tin"))
        return PhanHoi(self.thanh_toan_service.thanh_toan(ma_don, tt, nv).to_dict())

    def tra_cuu_hoa_don(self, ma_phien_web, ma_don) -> PhanHoi:
        nv = self._nv(ma_phien_web)
        return PhanHoi(self.thanh_toan_service.tra_cuu_hoa_don(ma_don, nv).to_dict())

    def huy_don(self, ma_phien_web, ma_don) -> PhanHoi:
        return PhanHoi(self.ban_hang.huy_don(ma_don, self._nv(ma_phien_web)).to_dict())

    def lay_san_pham_goi_y(self, ma_phien_web) -> PhanHoi:
        self._nv(ma_phien_web)
        return PhanHoi(self.ban_hang.lay_san_pham_goi_y())

    def tra_cuu_kho(self, ma_phien_web, tu_khoa: str | None = None) -> PhanHoi:
        self._nv(ma_phien_web)
        return PhanHoi(self.ban_hang.tra_cuu_kho(tu_khoa))

    def lay_danh_sach_khach_hang(self, ma_phien_web, page=None, page_size=20) -> PhanHoi:
        self._nv(ma_phien_web)
        return PhanHoi(self.ban_hang.lay_danh_sach_khach_hang(page, page_size))

    def tra_cuu_khach_hang(self, ma_phien_web, tu_khoa: str, page=None, page_size=20) -> PhanHoi:
        self._nv(ma_phien_web)
        return PhanHoi(self.ban_hang.tra_cuu_khach_hang(tu_khoa, page, page_size))

    def them_khach_hang(self, ma_phien_web, du_lieu: dict) -> PhanHoi:
        self._nv(ma_phien_web)
        return PhanHoi(self.ban_hang.them_khach_hang(du_lieu), 201)

    def lay_lich_su_khach_hang(self, ma_phien_web, ma_kh: str) -> PhanHoi:
        self._nv(ma_phien_web)
        return PhanHoi(self.ban_hang.lay_lich_su_khach_hang(ma_kh))

    def lay_ma_khoi_tao(self, ma_phien_web) -> PhanHoi:
        self._nv(ma_phien_web)
        return PhanHoi(self.ban_hang.lay_ma_khoi_tao())

    def lay_danh_sach_don_hang(self, ma_phien_web, trang_thai=None, tu_khoa=None, page=None, page_size=20) -> PhanHoi:
        nv = self._nv(ma_phien_web)
        return PhanHoi(self.ban_hang.lay_danh_sach_don_hang(trang_thai, tu_khoa, page, page_size, nv.ma_nv))

    def thong_ke_doanh_thu(self, ma_phien_web, kieu="ngay") -> PhanHoi:
        self._nv(ma_phien_web)
        return PhanHoi(self.ban_hang.thong_ke_doanh_thu(kieu))

    def thong_ke_san_pham(self, ma_phien_web) -> PhanHoi:
        self._nv(ma_phien_web)
        return PhanHoi(self.ban_hang.thong_ke_san_pham())


# === web/ban_hang_routes.py ===
from flask import Blueprint, render_template, request
from kho_ban_hang.chung.csdl import doc_phan_trang

from kho_ban_hang.chung.loi_va_enum import VaiTro
from kho_ban_hang.chung.xac_thuc import bao_ve_trang, container, doc_cookie, doc_json, tra_phan_hoi

bp = Blueprint("ban_hang", __name__)
API = "/api/ban-hang"


def _trang(mau, **ngu_canh):
    chan = bao_ve_trang(VaiTro.NV_BAN_HANG)
    return chan or render_template(mau, **ngu_canh)


# ---- trang HTML ----
@bp.get("/ban-hang")
def trang_chu(): return _trang("ban_hang/index.html", tab="don_hang")


@bp.get("/ban-hang/don-hang/moi")
def trang_don_moi(): return _trang("ban_hang/don_hang_moi.html")


@bp.get("/ban-hang/don-hang")
def trang_danh_sach_don(): return _trang("ban_hang/index.html", tab="don_hang")


@bp.get("/ban-hang/don-hang/<ma_don>")
def trang_don(ma_don): return _trang("ban_hang/don_hang_chi_tiet.html", ma_don=ma_don)


@bp.get("/ban-hang/don-hang/<ma_don>/hoa-don")
def trang_hoa_don(ma_don): return _trang("ban_hang/hoa_don.html", ma_don=ma_don)


@bp.get("/ban-hang/khach-hang")
def trang_khach_hang(): return _trang("ban_hang/index.html", tab="khach_hang")


@bp.get("/ban-hang/thong-ke")
def trang_thong_ke(): return _trang("ban_hang/index.html", tab="thong_ke")


@bp.get("/ban-hang/tra-cuu-kho")
def trang_tra_cuu_kho(): return _trang("ban_hang/index.html", tab="tra_cuu_kho")


# ---- API ----
@bp.post(f"{API}/don-hang")
def lap_don():
    return tra_phan_hoi(container().ban_hang_controller.lap_don_va_giu_hang(doc_cookie(), doc_json()))


@bp.get(f"{API}/don-hang")
def lay_danh_sach_don():
    tt = request.args.get("trang_thai") or None
    tk = request.args.get("tu_khoa") or None
    return tra_phan_hoi(container().ban_hang_controller.lay_danh_sach_don_hang(doc_cookie(), tt, tk, *doc_phan_trang(request.args)))


@bp.get(f"{API}/don-hang/<ma_don>")
def tra_cuu_don(ma_don):
    return tra_phan_hoi(container().ban_hang_controller.tra_cuu_don(doc_cookie(), ma_don))


@bp.post(f"{API}/don-hang/<ma_don>/khuyen-mai")
def ap_ma(ma_don):
    return tra_phan_hoi(container().ban_hang_controller.ap_dung_khuyen_mai(
        doc_cookie(), ma_don, doc_json()))


@bp.post(f"{API}/don-hang/<ma_don>/thanh-toan")
def thanh_toan(ma_don):
    return tra_phan_hoi(container().ban_hang_controller.thanh_toan_va_xuat_hoa_don(
        doc_cookie(), ma_don, doc_json()))


@bp.get(f"{API}/don-hang/<ma_don>/hoa-don")
def hoa_don(ma_don):
    return tra_phan_hoi(container().ban_hang_controller.tra_cuu_hoa_don(doc_cookie(), ma_don))


@bp.post(f"{API}/don-hang/<ma_don>/huy")
def huy(ma_don):
    doc_json()   # nhận {}
    return tra_phan_hoi(container().ban_hang_controller.huy_don(doc_cookie(), ma_don))


@bp.get(f"{API}/san-pham-goi-y")
def san_pham_goi_y():
    return tra_phan_hoi(container().ban_hang_controller.lay_san_pham_goi_y(doc_cookie()))


@bp.get(f"{API}/tra-cuu-kho")
def tra_cuu_kho():
    tk = request.args.get("tu_khoa") or None
    return tra_phan_hoi(container().ban_hang_controller.tra_cuu_kho(doc_cookie(), tk))


@bp.get(f"{API}/ma-khoi-tao")
def ma_khoi_tao():
    return tra_phan_hoi(container().ban_hang_controller.lay_ma_khoi_tao(doc_cookie()))


@bp.get(f"{API}/khach-hang")
def lay_khach_hang():
    tk = request.args.get("tu_khoa")
    if tk is not None:
        return tra_phan_hoi(container().ban_hang_controller.tra_cuu_khach_hang(doc_cookie(), tk, *doc_phan_trang(request.args)))
    return tra_phan_hoi(container().ban_hang_controller.lay_danh_sach_khach_hang(doc_cookie(), *doc_phan_trang(request.args)))


@bp.post(f"{API}/khach-hang")
def them_khach_hang():
    return tra_phan_hoi(container().ban_hang_controller.them_khach_hang(doc_cookie(), doc_json()))


@bp.get(f"{API}/khach-hang/<ma_kh>/don-hang")
def lich_su_khach_hang(ma_kh):
    return tra_phan_hoi(container().ban_hang_controller.lay_lich_su_khach_hang(doc_cookie(), ma_kh))


@bp.get(f"{API}/thong-ke/doanh-thu")
def thong_ke_doanh_thu():
    kieu = request.args.get("kieu") or "ngay"
    return tra_phan_hoi(container().ban_hang_controller.thong_ke_doanh_thu(doc_cookie(), kieu))


@bp.get(f"{API}/thong-ke/san-pham")
def thong_ke_san_pham():
    return tra_phan_hoi(container().ban_hang_controller.thong_ke_san_pham(doc_cookie()))
