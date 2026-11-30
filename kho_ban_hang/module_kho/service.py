# === services/kho/canh_bao_observer.py ===
from .contracts import CanhBaoDTO, IKhoObserver
from ..chung.loi_va_enum import LoaiCanhBao


class CanhBaoTonThapObserver(IKhoObserver):
    def __init__(self):
        self.danh_sach: list[CanhBaoDTO] = []

    def cap_nhat(self, canh_bao: CanhBaoDTO) -> None:
        if canh_bao.loai == LoaiCanhBao.TON_THAP:
            self.danh_sach.append(canh_bao)


class CanhBaoSapHetHanObserver(IKhoObserver):
    def __init__(self):
        self.danh_sach: list[CanhBaoDTO] = []

    def cap_nhat(self, canh_bao: CanhBaoDTO) -> None:
        if canh_bao.loai == LoaiCanhBao.SAP_HET_HAN:
            self.danh_sach.append(canh_bao)


# === services/kho/kho_service.py ===
from collections import Counter
from datetime import date

from .contracts import CanhBaoDTO, ChiTietDatHangDTO, IKho, IKhoObserver
from .contracts import BoLocLoDTO, DongLoHangDTO, KetQuaCanhBaoDTO
from ..chung.loi_va_enum import LoaiCanhBao
from ..chung.loi_va_enum import DuLieuKhongHopLeError, TrangThaiKhongHopLeError, KhongTimThayError
from ..chung.loi_va_enum import HetHanSuDungError, KhongDuTonKhoError
from .domain import GiuHang, LoHang


class KhoService(IKho):
    def __init__(self, ket_noi_db, san_pham_repo, lo_hang_repo, giu_hang_repo, cau_hinh):
        self.ket_noi_db = ket_noi_db
        self.san_pham_repo = san_pham_repo
        self.lo_hang_repo = lo_hang_repo
        self.giu_hang_repo = giu_hang_repo
        self.cau_hinh = cau_hinh
        self.observers: list[IKhoObserver] = []

    def _yeu_cau_giao_dich(self):
        if not self.ket_noi_db.in_transaction:
            raise RuntimeError("Thao tác ghi IKho cần GiaoDich từ service gọi.")

    @staticmethod
    def _kha_dung(lo: LoHang, dang_giu: int, ngay: date) -> int:
        if lo.san_pham.co_the_ban() and lo.con_han_su_dung(ngay):
            return lo.so_luong_con_lai - dang_giu
        return 0

    def lay_so_luong_kha_dung(self, ma_sp: str) -> int:
        self.san_pham_repo.tim_theo_ma(ma_sp)
        return sum(dong.kha_dung for dong in self.tra_cuu_lo_hang(BoLocLoDTO(ma_sp=ma_sp)))

    def lay_so_luong_kha_dung_nhieu(self, ma_san_pham: list[str]) -> dict[str, int]:
        cac_ma = set(ma_san_pham)
        if not cac_ma:
            return {}
        da_co = self.san_pham_repo.tim_nhieu(cac_ma)
        for ma in sorted(cac_ma - da_co.keys()):
            raise KhongTimThayError(f"Không tìm thấy sản phẩm {ma}.", "ma_sp")
        ket_qua = dict.fromkeys(cac_ma, 0)
        # Dùng lại quy tắc khả dụng của Kho; không giữ cache qua giao dịch.
        ngay = date.today()
        for lo, dang_giu in self.lo_hang_repo.tim_theo_nhieu_san_pham(cac_ma):
            ket_qua[lo.san_pham.ma_sp] += self._kha_dung(lo, dang_giu, ngay)
        return ket_qua

    def chon_lo_xuat(self, ma_sp: str, so_luong: int, ngay: date) -> list[tuple[LoHang, int]]:
        if type(so_luong) is not int or so_luong <= 0:
            raise DuLieuKhongHopLeError("Số lượng giữ phải là số nguyên dương.")
        self.san_pham_repo.tim_theo_ma(ma_sp)
        cac_lo = self.lo_hang_repo.tim_voi_so_dang_giu(None, ma_sp, uu_tien_xuat=True)
        phan_bo = []
        con_thieu = so_luong
        for lo, dang_giu in cac_lo:
            lay = min(self._kha_dung(lo, dang_giu, ngay), con_thieu)
            if lay > 0:
                phan_bo.append((lo, lay))
                con_thieu -= lay
            if con_thieu == 0:
                return phan_bo
        raise KhongDuTonKhoError(f"Sản phẩm {ma_sp} thiếu {con_thieu} đơn vị khả dụng.")

    def giu_hang(self, ma_don: str, chi_tiet: list[ChiTietDatHangDTO]) -> None:
        self._yeu_cau_giao_dich()
        if not chi_tiet:
            raise DuLieuKhongHopLeError("Cần ít nhất một dòng giữ hàng.")
        yeu_cau = Counter()
        for dong in chi_tiet:
            if type(dong.so_luong) is not int or dong.so_luong <= 0:
                raise DuLieuKhongHopLeError("Số lượng giữ phải là số nguyên dương.")
            yeu_cau[dong.ma_sp] += dong.so_luong
        da_giu = self.giu_hang_repo.tim_theo_don(ma_don)
        if da_giu:
            luong_da_giu = Counter()
            for giu in da_giu:
                luong_da_giu[giu.lo_hang.san_pham.ma_sp] += giu.so_luong
            if luong_da_giu == yeu_cau:
                return
            raise TrangThaiKhongHopLeError("Đơn đã có yêu cầu giữ hàng khác.")
        ngay = date.today()
        phan_bo = []
        for ma_sp, so_luong in yeu_cau.items():
            phan_bo.extend(GiuHang(ma_don, lo, luong) for lo, luong in self.chon_lo_xuat(ma_sp, so_luong, ngay))
        self.giu_hang_repo.luu_nhieu(phan_bo)

    def xac_nhan_xuat_kho(self, ma_don: str) -> None:
        self._yeu_cau_giao_dich()
        cac_luong_giu = self.giu_hang_repo.tim_theo_don(ma_don)
        if not cac_luong_giu:
            raise KhongDuTonKhoError(f"Đơn {ma_don} chưa có hàng được giữ.")
        ngay = date.today()
        for giu in cac_luong_giu:
            if not giu.lo_hang.con_han_su_dung(ngay):
                raise HetHanSuDungError(f"Lô {giu.lo_hang.ma_lo} đã hết hạn.")
            giu.lo_hang.giam_ton(giu.so_luong)
        for giu in cac_luong_giu:
            self.lo_hang_repo.luu(giu.lo_hang)
        self.giu_hang_repo.xoa_theo_don(ma_don)

    def hoan_giu_hang(self, ma_don: str) -> None:
        self._yeu_cau_giao_dich()
        self.giu_hang_repo.xoa_theo_don(ma_don)

    def tra_cuu_lo_hang(self, bo_loc: BoLocLoDTO, ngay: date | None = None) -> list[DongLoHangDTO]:
        ngay = ngay or date.today()
        ket_qua = []
        for lo, dang_giu in self.lo_hang_repo.tim_voi_so_dang_giu(bo_loc.ma_lo, bo_loc.ma_sp):
            ket_qua.append(DongLoHangDTO(
                lo.ma_lo, lo.san_pham.ma_sp, lo.ngay_nhap, lo.ngay_san_xuat, lo.han_su_dung,
                lo.so_luong_con_lai, dang_giu, self._kha_dung(lo, dang_giu, ngay),
            ))
        return ket_qua

    def dang_ky_observer(self, observer: IKhoObserver) -> None:
        self.observers.append(observer)

    def _phat_canh_bao(self, canh_bao, bo_gom):
        bo_gom.cap_nhat(canh_bao)
        for observer in self.observers:
            observer.cap_nhat(canh_bao)

    def canh_bao_ton_thap(self, ngay: date) -> list[CanhBaoDTO]:
        theo_san_pham = Counter()
        for dong in self.tra_cuu_lo_hang(BoLocLoDTO(), ngay):
            theo_san_pham[dong.ma_sp] += dong.kha_dung
        bo_gom = CanhBaoTonThapObserver()
        for sp in self.san_pham_repo.tim_tat_ca():
            kha_dung = theo_san_pham[sp.ma_sp]
            if sp.co_the_ban() and kha_dung < self.cau_hinh.nguong_ton_kho:
                self._phat_canh_bao(CanhBaoDTO(
                    LoaiCanhBao.TON_THAP, f"{sp.ten_sp} còn {kha_dung} {sp.don_vi_tinh} khả dụng.",
                    ma_sp=sp.ma_sp, so_kha_dung=kha_dung,
                ), bo_gom)
        return bo_gom.danh_sach

    def canh_bao_sap_het_han(self, ngay: date) -> list[CanhBaoDTO]:
        bo_gom = CanhBaoSapHetHanObserver()
        for lo in self.lo_hang_repo.tim_con_ton():
            so_ngay = lo.so_ngay_den_han(ngay)
            if so_ngay is not None and 0 <= so_ngay <= self.cau_hinh.so_ngay_canh_bao:
                self._phat_canh_bao(CanhBaoDTO(
                    LoaiCanhBao.SAP_HET_HAN, f"Lô {lo.ma_lo} còn {so_ngay} ngày đến hạn.",
                    ma_sp=lo.san_pham.ma_sp, ma_lo=lo.ma_lo, han_su_dung=lo.han_su_dung,
                ), bo_gom)
        return bo_gom.danh_sach

    def xem_canh_bao(self) -> KetQuaCanhBaoDTO:
        ngay = date.today()
        return KetQuaCanhBaoDTO(self.canh_bao_ton_thap(ngay), self.canh_bao_sap_het_han(ngay))


# === services/kho/nhap_kho_service.py ===
from datetime import date
from uuid import uuid4

from .contracts import PhieuNhapDTO
from .domain import DanhMuc
from ..chung.loi_va_enum import (
    LoaiSanPham, TrangThaiDanhMuc, TrangThaiNhaCungCap,
    TrangThaiPhieuNhap, TrangThaiSanPham,
)
from ..chung.loi_va_enum import KhongTimThayError
from ..chung.loi_va_enum import TrungMaLoError
from .domain import LoHang
from .domain import NhaCungCap
from ..chung.xac_thuc import NhanVien
from .domain import ChiTietPhieuNhap, PhieuNhapKho
from .domain import SanPhamFactory
from ..chung.csdl import GiaoDich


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


# === services/kho/dang_ky.py ===
from dataclasses import dataclass

from ..chung.cau_hinh import CauHinh
from .repository import DanhMucRepository
from .repository import GiuHangRepository
from .repository import LoHangRepository
from .repository import NhaCungCapRepository
from .repository import PhieuNhapRepository
from .repository import SanPhamRepository


@dataclass(frozen=True)
class ThanhPhanKho:
    san_pham_repo: SanPhamRepository
    nha_cung_cap_repo: NhaCungCapRepository
    kho: KhoService
    nhap_kho: NhapKhoService


def dang_ky_kho(ket_noi_db, cau_hinh: CauHinh, tim_nhan_vien) -> ThanhPhanKho:
    danh_muc = DanhMucRepository(ket_noi_db)
    san_pham = SanPhamRepository(ket_noi_db, danh_muc)
    ncc = NhaCungCapRepository(ket_noi_db)
    lo_hang = LoHangRepository(ket_noi_db, san_pham)
    giu_hang = GiuHangRepository(ket_noi_db, lo_hang)
    phieu_nhap = PhieuNhapRepository(ket_noi_db, san_pham, ncc, tim_nhan_vien)
    kho = KhoService(ket_noi_db, san_pham, lo_hang, giu_hang, cau_hinh)
    nhap_kho = NhapKhoService(ket_noi_db, phieu_nhap, san_pham, ncc, lo_hang)
    return ThanhPhanKho(san_pham, ncc, kho, nhap_kho)
