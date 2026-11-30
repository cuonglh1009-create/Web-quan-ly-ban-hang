from datetime import date
from uuid import uuid4

from ...contracts.kho_dto import PhieuNhapDTO
from ...domain.danh_muc import DanhMuc
from ...domain.enums_kho import (
    LoaiSanPham, TrangThaiDanhMuc, TrangThaiNhaCungCap,
    TrangThaiPhieuNhap, TrangThaiSanPham,
)
from ...domain.errors import KhongTimThayError
from ...domain.errors_kho import TrungMaLoError
from ...domain.lo_hang import LoHang
from ...domain.nha_cung_cap import NhaCungCap
from ...domain.nhan_vien import NhanVien
from ...domain.phieu_nhap import ChiTietPhieuNhap, PhieuNhapKho
from ...domain.san_pham_factory import SanPhamFactory
from ...repositories.giao_dich import GiaoDich


class NhapKhoService:
    def __init__(self, ket_noi_db, phieu_nhap_repo, san_pham_repo, nha_cung_cap_repo, lo_hang_repo):
        self.ket_noi_db = ket_noi_db
        self.phieu_nhap_repo = phieu_nhap_repo
        self.san_pham_repo = san_pham_repo
        self.nha_cung_cap_repo = nha_cung_cap_repo
        self.lo_hang_repo = lo_hang_repo

    @staticmethod
    def _sinh_ma_ke_tiep(cac_ma, tien_to: str) -> str:
        n = len(tien_to)
        max_num = max((int(m[n:]) for m in cac_ma if m.startswith(tien_to) and m[n:].isdigit()), default=0)
        return f"{tien_to}{max_num + 1:02d}"

    def _tim_hoac_tao_ncc(self, du_lieu: PhieuNhapDTO) -> NhaCungCap:
        try:
            return self.nha_cung_cap_repo.tim_theo_ma(du_lieu.ma_ncc)
        except KhongTimThayError:
            pass
        all_ncc = self.nha_cung_cap_repo.tim_tat_ca()
        ten_tim = (du_lieu.ten_ncc or du_lieu.ma_ncc).strip()
        for item in all_ncc:
            if ten_tim.lower() in (item.ten_ncc.strip().lower(), item.ma_ncc.strip().lower()):
                return item
        ncc = NhaCungCap(
            self._sinh_ma_ke_tiep((x.ma_ncc for x in all_ncc), "NCC"),
            ten_tim, "", "", TrangThaiNhaCungCap.HOAT_DONG,
        )
        self.nha_cung_cap_repo.luu(ncc)
        return ncc

    def _tim_hoac_tao_sp(self, dong):
        try:
            return self.san_pham_repo.tim_theo_ma(dong.ma_sp)
        except KhongTimThayError:
            pass
        all_sp = self.san_pham_repo.tim_tat_ca()
        ten_tim = (dong.ten_sp or dong.ma_sp).strip()
        for item in all_sp:
            if ten_tim.lower() in (item.ten_sp.strip().lower(), item.ma_sp.strip().lower()):
                return item

        la_thuc_pham = dong.han_su_dung is not None or dong.ngay_san_xuat is not None
        tu_khoa_dm = "thực phẩm" if la_thuc_pham else "điện tử"
        dm_all = self.san_pham_repo.danh_muc_repo.tim_tat_ca() if hasattr(self.san_pham_repo, "danh_muc_repo") else []
        dm = next((d for d in dm_all if tu_khoa_dm in d.ten_dm.lower()), dm_all[0] if dm_all else DanhMuc("DM01", tu_khoa_dm.title(), "", TrangThaiDanhMuc.HOAT_DONG))

        extra = {"yeu_cau_bao_quan": "Nơi khô ráo"} if la_thuc_pham else {"thoi_gian_bao_hanh": 12, "cong_suat": "10.0"}
        sp = SanPhamFactory.tao_san_pham(
            LoaiSanPham.THUC_PHAM if la_thuc_pham else LoaiSanPham.DIEN_TU,
            {
                "ma_sp": self._sinh_ma_ke_tiep((x.ma_sp for x in all_sp), "SP"),
                "ten_sp": ten_tim,
                "gia_niem_yet": int(dong.gia_nhap * 1.25) if dong.gia_nhap > 0 else 100_000,
                "don_vi_tinh": "gói" if la_thuc_pham else "chiếc",
                "trang_thai": TrangThaiSanPham.KINH_DOANH,
                "danh_muc": dm,
                **extra,
            },
        )
        self.san_pham_repo.luu(sp)
        return sp

    def lap_phieu(self, du_lieu: PhieuNhapDTO, nguoi_lap: NhanVien) -> PhieuNhapKho:
        with GiaoDich(self.ket_noi_db):
            phieu = PhieuNhapKho(
                self.phieu_nhap_repo.cap_ma_moi(), du_lieu.ngay_nhap, nguoi_lap,
                self._tim_hoac_tao_ncc(du_lieu),
            )
            ma_lo_da_doc = set()
            for dong in du_lieu.dong:
                ma_lo = dong.ma_lo
                if not ma_lo or ma_lo in ma_lo_da_doc:
                    ma_lo = f"LO-{du_lieu.ngay_nhap.strftime('%Y%m%d')}-{uuid4().hex[:6].upper()}"
                ma_lo_da_doc.add(ma_lo)
                sp = self._tim_hoac_tao_sp(dong)
                lo = LoHang(
                    ma_lo, sp, du_lieu.ngay_nhap, dong.ngay_san_xuat,
                    dong.han_su_dung, dong.so_luong_nhap, dong.gia_nhap,
                )
                phieu.them_chi_tiet(ChiTietPhieuNhap(sp, dong.so_luong_nhap, dong.gia_nhap, lo))

            phieu.kiem_tra_truoc_xac_nhan(date.today())
            self.phieu_nhap_repo.luu(phieu)
        return phieu

    def tra_cuu_phieu(self, ma_phieu: str) -> PhieuNhapKho:
        return self.phieu_nhap_repo.tim_theo_ma(ma_phieu)

    def xac_nhan_phieu(self, ma_phieu: str, ngay_xac_nhan: date) -> PhieuNhapKho:
        with GiaoDich(self.ket_noi_db):
            phieu = self.phieu_nhap_repo.tim_theo_ma(ma_phieu)
            if phieu.trang_thai == TrangThaiPhieuNhap.DA_XAC_NHAN:
                return phieu
            cac_lo = phieu.xac_nhan(ngay_xac_nhan)
            for i, lo in enumerate(cac_lo):
                if self.lo_hang_repo.ton_tai_ma_lo(lo.ma_lo):
                    raise TrungMaLoError(f"Mã lô {lo.ma_lo} đã có trong kho.", f"dong[{i}].ma_lo")
            for lo in cac_lo:
                self.lo_hang_repo.them(lo)
            self.phieu_nhap_repo.cap_nhat_trang_thai(phieu)
        return phieu
