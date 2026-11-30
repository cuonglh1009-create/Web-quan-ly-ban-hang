# === services/ban_hang/thanh_toan_strategy.py ===
from datetime import datetime

from kho_ban_hang.module_ban_hang.contracts import IPhuongThucThanhToan, ThongTinThanhToanDTO
from kho_ban_hang.chung.loi_va_enum import LoiDuLieu
from kho_ban_hang.module_ban_hang.domain import (ThanhToan, ThanhToanChuyenKhoan,
                                            ThanhToanTienMat, moi_ma_gd)


class ThanhToanTienMatStrategy(IPhuongThucThanhToan):
    def xu_ly(self, don_hang, thong_tin: ThongTinThanhToanDTO) -> ThanhToan:
        phai_tra = don_hang.so_phai_tra()          # số đã chốt từ đơn, không tin client
        dua = thong_tin.tien_khach_dua or 0
        if dua < phai_tra:
            raise LoiDuLieu("TIEN_THIEU", f"Khách đưa thiếu {phai_tra - dua} đồng",
                            "thong_tin.tien_khach_dua")
        return ThanhToanTienMat(moi_ma_gd(), don_hang, phai_tra, datetime.now(),
                                tien_khach_dua=dua, tien_thoi=dua - phai_tra)


class ThanhToanChuyenKhoanStrategy(IPhuongThucThanhToan):
    def xu_ly(self, don_hang, thong_tin: ThongTinThanhToanDTO) -> ThanhToan:
        phai_tra = don_hang.so_phai_tra()
        if thong_tin.so_tien_doi_soat != phai_tra:
            raise LoiDuLieu("SO_TIEN_KHONG_KHOP",
                            f"Số tiền đối soát phải bằng số phải trả ({phai_tra})",
                            "thong_tin.so_tien_doi_soat")
        return ThanhToanChuyenKhoan(moi_ma_gd(), don_hang, phai_tra, datetime.now(),
                                    ma_giao_dich_ngan_hang=thong_tin.ma_giao_dich_ngan_hang,
                                    ten_ngan_hang=thong_tin.ten_ngan_hang)


# === services/ban_hang/ban_hang_service.py ===
from datetime import date
from kho_ban_hang.module_kho.contracts import chuoi_bat_buoc

from kho_ban_hang.module_ban_hang.contracts import (DuLieuLapDonDTO, KetQuaHuyDonDTO, KetQuaLapDonDTO)
from kho_ban_hang.chung.csdl import GiaoDich
from kho_ban_hang.chung.csdl import chuan_hoa
from kho_ban_hang.module_kho.contracts import ChiTietDatHangDTO
from kho_ban_hang.module_ban_hang.domain import DonHang
from kho_ban_hang.chung.loi_va_enum import TrangThaiDonHang as TT
from kho_ban_hang.chung.loi_va_enum import KhongTimThayError
from kho_ban_hang.chung.loi_va_enum import KhongCoQuyen, KhongTimThay, LoiDuLieu, LoiNghiepVu, XungDot
from kho_ban_hang.module_ban_hang.domain import KhachThuong


def kiem_tra_quyen_tren_don(don: DonHang, nhan_vien) -> None:
    if don.nhan_vien.ma_nv != nhan_vien.ma_nv:
        raise KhongCoQuyen("KHONG_PHAI_DON_CUA_BAN", "Bạn không phải người lập đơn này")


class BanHangService:
    def __init__(self, kho, tra_cuu_san_pham, don_repo, khach_repo, km_repo, ket_noi, cau_hinh,
                 hom_nay=date.today):
        self.kho, self.tra_cuu, self.don_repo = kho, tra_cuu_san_pham, don_repo
        self.khach_repo, self.km_repo, self.db, self.cau_hinh = khach_repo, km_repo, ket_noi, cau_hinh
        self.hom_nay = hom_nay

    kiem_tra_quyen_tren_don = staticmethod(kiem_tra_quyen_tren_don)

    def _lay_don(self, ma_don, nhan_vien) -> DonHang:
        don = self.don_repo.tim_theo_ma(ma_don)
        if don is None:
            raise KhongTimThay("KHONG_TIM_THAY_DON", f"Không có đơn {ma_don}")
        kiem_tra_quyen_tren_don(don, nhan_vien)
        return don

    def tao_don_va_giu_hang(self, du_lieu: DuLieuLapDonDTO, nhan_vien) -> KetQuaLapDonDTO:
        with GiaoDich(self.db):   # lỗi ở bất kỳ bước nào: rollback cả đơn lẫn bản giữ
            khach = None
            if du_lieu.ma_kh:
                khach = self.khach_repo.tim_theo_ma(du_lieu.ma_kh)
                if khach is None and du_lieu.ten_kh:
                    khach = KhachThuong(du_lieu.ma_kh, du_lieu.ten_kh, du_lieu.sdt_kh or "", du_lieu.dia_chi_kh or "")
                    self.khach_repo.luu(khach)
                elif khach is None:
                    raise LoiDuLieu("KHACH_KHONG_TON_TAI", "Không có khách hàng này", "ma_kh")
            elif du_lieu.ten_kh:
                ma_moi = self.khach_repo.cap_ma_moi()
                khach = KhachThuong(ma_moi, du_lieu.ten_kh, du_lieu.sdt_kh or "", du_lieu.dia_chi_kh or "")
                self.khach_repo.luu(khach)
            don = DonHang(self.don_repo.cap_ma_moi(), self.hom_nay(), TT.NHAP, nhan_vien, khach)
            for i, d in enumerate(du_lieu.dong):
                try:
                    sp = self.tra_cuu.tim_theo_ma(d.ma_sp)
                except KhongTimThayError:
                    raise LoiDuLieu("SAN_PHAM_KHONG_TON_TAI", f"Không có sản phẩm {d.ma_sp}",
                                    f"dong[{i}].ma_sp")
                try:
                    don.them_chi_tiet(sp, d.so_luong)   # gộp mã trùng, chốt đơn giá
                except LoiNghiepVu as e:   # miền chỉ biết tên trường; service gắn số dòng
                    e.truong = f"dong[{i}].{e.truong or 'ma_sp'}"
                    raise
            don.chot_chiet_khau_hang(self.cau_hinh)
            don.xac_nhan_cho_thanh_toan()
            self.don_repo.luu(don)   # ghi đơn trước: giu_hang của Kho có khóa ngoại tới don_hang
            self.kho.giu_hang(don.ma_don, [ChiTietDatHangDTO(c.san_pham.ma_sp, c.so_luong)
                                           for c in don.chi_tiet])   # đã gộp mã trùng
        return KetQuaLapDonDTO.tu_don_hang(don)

    def tra_cuu_don(self, ma_don, nhan_vien) -> KetQuaLapDonDTO:
        return KetQuaLapDonDTO.tu_don_hang(self._lay_don(ma_don, nhan_vien))

    def ap_dung_khuyen_mai(self, ma_don, ma_km, nhan_vien) -> KetQuaLapDonDTO:
        if not isinstance(ma_km, str) or not ma_km.strip():
            raise LoiDuLieu("TRUONG_BAT_BUOC", "Nhập mã khuyến mại", "ma_km")
        with GiaoDich(self.db):
            don = self._lay_don(ma_don, nhan_vien)
            km = self.km_repo.tim_theo_ma(ma_km.strip())
            if km is None:
                raise LoiDuLieu("KHUYEN_MAI_KHONG_TON_TAI", "Mã khuyến mại không tồn tại", "ma_km")
            don.ap_dung_khuyen_mai(km, self.hom_nay())
            self.don_repo.luu(don)
        return KetQuaLapDonDTO.tu_don_hang(don)

    def huy_don(self, ma_don, nhan_vien) -> KetQuaHuyDonDTO:
        with GiaoDich(self.db):
            don = self._lay_don(ma_don, nhan_vien)
            if don.trang_thai == TT.DA_HUY:                 # hủy lặp: trả trạng thái cũ
                return KetQuaHuyDonDTO(don.ma_don, don.trang_thai.value)
            if don.trang_thai == TT.DA_THANH_TOAN:
                raise XungDot("DON_DA_THANH_TOAN", "Đơn đã thanh toán, không thể hủy")
            self.kho.hoan_giu_hang(don.ma_don)
            don.huy()
            self.don_repo.luu(don)
        return KetQuaHuyDonDTO(don.ma_don, don.trang_thai.value)

    def _lay_ban_do_nha_cung_cap(self) -> dict[str, str]:
        return self.tra_cuu.lay_nha_cung_cap_theo_san_pham()

    def lay_san_pham_goi_y(self) -> list[dict]:
        danh_sach = []
        ncc_map = self._lay_ban_do_nha_cung_cap()
        san_pham = [sp for sp in self.tra_cuu.tim_tat_ca() if sp.co_the_ban()]
        kha_dung = self.kho.lay_so_luong_kha_dung_nhieu([sp.ma_sp for sp in san_pham])
        for sp in san_pham:
            so_kha_dung = kha_dung[sp.ma_sp]
            ten_ncc = ncc_map.get(sp.ma_sp, "Chưa ghi nhận")
            loai_sp = getattr(sp.loai, "value", str(sp.loai)) if hasattr(sp, "loai") else ""
            ten_dm = sp.danh_muc.ten_dm if hasattr(sp, "danh_muc") and sp.danh_muc else loai_sp
            danh_sach.append({
                "ma_sp": sp.ma_sp,
                "ten_sp": sp.ten_sp,
                "danh_muc": ten_dm,
                "don_vi_tinh": sp.don_vi_tinh,
                "gia_niem_yet": sp.gia_niem_yet,
                "so_kha_dung": so_kha_dung,
                "nha_cung_cap": ten_ncc,
                "nhan_hien_thi": f"{sp.ma_sp} - {sp.ten_sp} | Giá: {sp.gia_niem_yet:,}đ | Tồn: {so_kha_dung} {sp.don_vi_tinh} (NCC: {ten_ncc})"
            })
        return danh_sach

    def tra_cuu_kho(self, tu_khoa: str | None = None) -> list[dict]:
        ncc_map = self._lay_ban_do_nha_cung_cap()
        danh_sach = []
        san_pham = self.tra_cuu.tim_tat_ca()
        tu_khoa_chuan = chuan_hoa(tu_khoa or "")
        if tu_khoa_chuan:
            san_pham = [
                sp for sp in san_pham
                if any(tu_khoa_chuan in chuan_hoa(value) for value in
                       (sp.ma_sp, sp.ten_sp, ncc_map.get(sp.ma_sp, "")))
            ]
        kha_dung = self.kho.lay_so_luong_kha_dung_nhieu([sp.ma_sp for sp in san_pham])
        for sp in san_pham:
            ten_ncc = ncc_map.get(sp.ma_sp, "Chưa ghi nhận")
            so_kha_dung = kha_dung[sp.ma_sp]
            loai_sp = getattr(sp.loai, "value", str(sp.loai)) if hasattr(sp, "loai") else ""
            ten_dm = sp.danh_muc.ten_dm if hasattr(sp, "danh_muc") and sp.danh_muc else loai_sp

            danh_sach.append({
                "ma_sp": sp.ma_sp,
                "ten_sp": sp.ten_sp,
                "danh_muc": ten_dm,
                "don_vi_tinh": sp.don_vi_tinh,
                "gia_niem_yet": sp.gia_niem_yet,
                "so_kha_dung": so_kha_dung,
                "nha_cung_cap": ten_ncc,
                "trang_thai": getattr(sp.trang_thai, "value", str(sp.trang_thai)) if hasattr(sp, "trang_thai") else "KINH_DOANH",
                "co_the_ban": sp.co_the_ban()
            })
        return danh_sach

    def lay_danh_sach_khach_hang(self, page=None, page_size=20) -> list[dict]:
        return self.khach_repo.tim_tat_ca(page, page_size)

    def tra_cuu_khach_hang(self, tu_khoa: str, page=None, page_size=20) -> list[dict]:
        return self.khach_repo.tra_cuu(tu_khoa, page, page_size)

    def them_khach_hang(self, du_lieu: dict) -> dict:
        ho_ten = chuoi_bat_buoc(du_lieu.get("ho_ten"), "ho_ten", 160)
        def chuoi_tuy_chon(ten, toi_da):
            value = du_lieu.get(ten)
            if value is None:
                return ""
            if not isinstance(value, str) or len(value.strip()) > toi_da:
                raise LoiDuLieu("DU_LIEU_KHONG_HOP_LE", f"Nhập văn bản tối đa {toi_da} ký tự", ten)
            return value.strip()
        ma_kh = chuoi_tuy_chon("ma_kh", 64)
        sdt = chuoi_tuy_chon("so_dien_thoai", 40)
        dia_chi = chuoi_tuy_chon("dia_chi", 500)
        with GiaoDich(self.db):
            ma_kh = ma_kh or self.khach_repo.cap_ma_moi()
            if self.khach_repo.tim_theo_ma(ma_kh) is not None:
                raise XungDot("MA_KHACH_DA_TON_TAI", f"Mã khách hàng {ma_kh} đã tồn tại", "ma_kh")
            kh = KhachThuong(ma_kh, ho_ten, sdt, dia_chi, diem_tich_luy=0)
            self.khach_repo.luu(kh)
        return {
            "ma_kh": kh.ma_kh,
            "ho_ten": kh.ho_ten,
            "so_dien_thoai": kh.so_dien_thoai,
            "dia_chi": kh.dia_chi,
            "hang": "THUONG",
            "diem_tich_luy": 0
        }

    def lay_lich_su_khach_hang(self, ma_kh: str) -> list[dict]:
        return self.khach_repo.lay_lich_su_don_hang(ma_kh)

    def lay_ma_khoi_tao(self) -> dict:
        return {
            "ma_don_du_kien": self.don_repo.lay_ma_du_kien(),
            "ma_kh_du_kien": self.khach_repo.cap_ma_moi()
        }

    def lay_danh_sach_don_hang(self, trang_thai: str | None = None, tu_khoa: str | None = None, page=None, page_size=20, ma_nv=None) -> list[dict]:
        return self.don_repo.lay_danh_sach(trang_thai, tu_khoa, page, page_size, ma_nv)

    def thong_ke_doanh_thu(self, kieu: str = "ngay") -> list[dict]:
        return self.don_repo.thong_ke_doanh_thu(kieu)

    def thong_ke_san_pham(self) -> list[dict]:
        return self.don_repo.thong_ke_san_pham_ban_chay()


# === services/ban_hang/thanh_toan_service.py ===
from datetime import date

from kho_ban_hang.module_ban_hang.contracts import HoaDonDTO, KetQuaThanhToanDTO
from kho_ban_hang.chung.csdl import GiaoDich
from kho_ban_hang.module_ban_hang.contracts import ThongTinThanhToanDTO
from kho_ban_hang.chung.loi_va_enum import PhuongThucThanhToan as PT
from kho_ban_hang.chung.loi_va_enum import TrangThaiDonHang as TT
from kho_ban_hang.chung.loi_va_enum import KhongTimThay, XungDot
from kho_ban_hang.module_ban_hang.domain import HoaDon
from kho_ban_hang.module_ban_hang.domain import ThanhToanTienMat


class ThanhToanService:
    def __init__(self, kho, don_repo, khach_repo, thanh_toan_repo, hoa_don_repo, ket_noi,
                 strategies: dict, cau_hinh, hom_nay=date.today):
        self.kho, self.don_repo, self.khach_repo = kho, don_repo, khach_repo
        self.tt_repo, self.hd_repo, self.db = thanh_toan_repo, hoa_don_repo, ket_noi
        self.strategies, self.cau_hinh, self.hom_nay = strategies, cau_hinh, hom_nay

    def _lay_don(self, ma_don, nhan_vien):
        don = self.don_repo.tim_theo_ma(ma_don)
        if don is None:
            raise KhongTimThay("KHONG_TIM_THAY_DON", f"Không có đơn {ma_don}")
        kiem_tra_quyen_tren_don(don, nhan_vien)      # kiểm tra chủ đơn trước mọi việc khác
        return don

    def thanh_toan(self, ma_don, thong_tin: ThongTinThanhToanDTO, nhan_vien) -> KetQuaThanhToanDTO:
        with GiaoDich(self.db):
            don = self._lay_don(ma_don, nhan_vien)   # đọc lại trong giao dịch
            if don.trang_thai == TT.DA_THANH_TOAN:   # thanh toán lặp: trả hóa đơn cũ
                hd = self.hd_repo.tim_theo_ma_don(ma_don)
                tien_thoi = getattr(hd.thanh_toan, "tien_thoi", None)
                return KetQuaThanhToanDTO(hd.ma_hd, hd.tong_thanh_toan, tien_thoi, True)
            if don.trang_thai != TT.CHO_THANH_TOAN:
                raise XungDot("SAI_TRANG_THAI", "Đơn không ở trạng thái chờ thanh toán")

            phai_tra = don.so_phai_tra()
            if phai_tra == 0:                        # đơn 0 đồng ghi nhận bằng tiền mặt
                thong_tin = ThongTinThanhToanDTO(PT.TIEN_MAT, tien_khach_dua=0)
            tt = self.strategies[thong_tin.phuong_thuc].xu_ly(don, thong_tin)
            if thong_tin.phuong_thuc == PT.CHUYEN_KHOAN and self.tt_repo.ton_tai_tham_chieu(
                    tt.ten_ngan_hang, tt.ma_giao_dich_ngan_hang):
                raise XungDot("THAM_CHIEU_TRUNG", "Mã giao dịch ngân hàng này đã được dùng",
                              "thong_tin.ma_giao_dich_ngan_hang")

            self.kho.xac_nhan_xuat_kho(don.ma_don)
            self.tt_repo.luu(tt)
            hd = HoaDon.tu_don_hang(don, tt, self.hom_nay())
            self.hd_repo.luu(hd)
            don.danh_dau_da_thanh_toan()
            self.don_repo.luu(don)
            if don.khach_hang is not None:           # QT10
                len_vip = don.khach_hang.cong_diem(phai_tra, self.cau_hinh)
                self.khach_repo.luu(don.khach_hang)
                if len_vip:
                    self.khach_repo.nang_hang_vip(don.khach_hang.ma_kh, self.hom_nay())
        tien_thoi = tt.tien_thoi if isinstance(tt, ThanhToanTienMat) else None
        return KetQuaThanhToanDTO(hd.ma_hd, phai_tra, tien_thoi, False)

    def tra_cuu_hoa_don(self, ma_don, nhan_vien) -> HoaDonDTO:
        don = self._lay_don(ma_don, nhan_vien)
        hd = self.hd_repo.tim_theo_ma_don(ma_don)
        if hd is None:
            raise KhongTimThay("CHUA_CO_HOA_DON", "Đơn này chưa có hóa đơn")
        tt = hd.thanh_toan
        return HoaDonDTO(
            hd.ma_hd, don.ma_don, hd.ngay_xuat.isoformat(), hd.tong_tien_truoc_giam,
            hd.tong_giam, hd.tong_thanh_toan, tt.phuong_thuc.value,
            getattr(tt, "tien_thoi", None),
            [{"ma_sp": c.san_pham.ma_sp, "ten_sp": c.san_pham.ten_sp,
              "don_vi_tinh": c.san_pham.don_vi_tinh, "so_luong": c.so_luong, "don_gia": c.don_gia,
              "thanh_tien": c.thanh_tien()} for c in don.chi_tiet])   # giá đã chốt
