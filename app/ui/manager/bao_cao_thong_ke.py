"""Dashboard doanh thu, khong can thu vien bieu do ngoai PyQt6."""
from calendar import monthrange
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from PyQt6.QtCore import Qt, QDate, QRectF
from PyQt6.QtGui import QColor, QPainter, QFont, QPen
from PyQt6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,QComboBox,QDateEdit,QSpinBox,QScrollArea,QFrame,QTableWidget,QTableWidgetItem,QHeaderView,QFileDialog,QMessageBox,QAbstractItemView,QToolTip)
from app.ui.manager.ca_lam_phan_cong import nut
from app.services.bao_cao_thong_ke import DichVuThongKeDoanhThu

def tien(v):
    return f"{v:,.0f}".replace(",", ".")+" đ"

def trieu(v):
    if 0 < v < 5000:
        return "<0,01"
    return f"{v/1000000:.2f}".replace(".", ",")

def du_lieu_bieu_do(d):
    """Chỉ ẩn mốc tương lai trên biểu đồ, không thay đổi báo cáo/Excel."""
    now=datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).replace(tzinfo=None)
    moc=datetime.combine(d["tu"],datetime.min.time())
    nhom=d["nhom"]
    if nhom=="month":
        moc=moc.replace(day=1)
    rows=[]
    for r in d["thoi_gian"]:
        if moc>now:
            break
        nhan=moc.strftime("%m/%Y" if nhom=="month" else "%d/%m/%Y %H:00" if nhom=="hour" else "%d/%m/%Y")
        rows.append(dict(r,nhan_day_du=nhan))
        if nhom=="month":
            moc=moc.replace(year=moc.year+(moc.month==12),month=moc.month%12+1)
        else:
            moc+=timedelta(hours=1) if nhom=="hour" else timedelta(days=1)
    # Với khoảng tùy chọn dài, gộp các mốc liền nhau để luôn có <=31 cột.
    # Chỉ gộp khi vẽ; dữ liệu thống kê và Excel giữ nguyên.
    if len(rows)>31:
        buoc=(len(rows)+30)//31
        gom=[]
        for i in range(0,len(rows),buoc):
            ds=rows[i:i+buoc]
            r=dict(ds[0])
            for key in ("luot","gui","mat","tong"):
                r[key]=sum(x[key] for x in ds)
            r["nhan_day_du"]=ds[0]["nhan_day_du"]+" – "+ds[-1]["nhan_day_du"]
            r["ghi_chu_nhom"]=f"Mỗi cột tối đa {buoc} "+("tháng" if nhom=="month" else "ngày")
            gom.append(r)
        return gom
    return rows

MAU = ["#008A95","#5CAAC5","#607FAF","#A89AC7"]

class BieuDo(QWidget):
    def __init__(self, tron=False):
        super().__init__()
        self.tron=tron
        self.rows=[]
        self.setMinimumHeight(240)
        self.setMouseTracking(not tron)
    def cap_nhat(self, rows):
        self.rows=rows
        if not self.tron:
            QToolTip.hideText()
        self.update()
    def mouseMoveEvent(self,event):
        if not self.tron and self.rows:
            x=event.position().x()
            w=self.width()-32
            if w>0 and 16<=x<self.width()-16:
                i=int((x-16)*len(self.rows)/w)
                r=self.rows[i]
                QToolTip.showText(event.globalPosition().toPoint(),f"{r.get('nhan_day_du',r['ten'])}\nDoanh thu: {tien(r['tong'])}\nLượt đã thanh toán: {r['luot']}",self)
                return
        QToolTip.hideText()
        super().mouseMoveEvent(event)
    def leaveEvent(self,event):
        if not self.tron:
            QToolTip.hideText()
        super().leaveEvent(event)
    def paintEvent(self, event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("white"))
        w,h=self.width(),self.height()
        p.setFont(QFont("Arial",10))
        p.setPen(QColor("#536D82"))
        if not self.rows or not any(r["tong"]>0 for r in self.rows):
            p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,"Chưa có doanh thu trong kỳ")
            p.end()
            return
        if self.tron:
            total=sum(r["tong"] for r in self.rows)
            size=min(h-30,w*.42)
            rect=QRectF(16,(h-size)/2,size,size)
            angle=90*16
            for i,r in enumerate(self.rows):
                span=round(float(r["tong"]/total)*5760)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(MAU[i%len(MAU)]))
                p.drawPie(rect,angle,-span)
                angle-=span
            p.setBrush(QColor("white"))
            p.drawEllipse(rect.adjusted(size*.25,size*.25,-size*.25,-size*.25))
            # Chú giải trải đều theo đúng chiều cao của biểu đồ tròn.
            row_h=size/max(1,len(self.rows))
            swatch=min(22,max(10,row_h*.42))
            x=size+35
            font_size=min(16,max(10,int(row_h*.30)))
            p.setFont(QFont("Arial",font_size))
            for i,r in enumerate(self.rows):
                y=rect.top()+i*row_h
                p.fillRect(QRectF(x,y+(row_h-swatch)/2,swatch,swatch),QColor(MAU[i%len(MAU)]))
                p.setPen(QColor("#20354D"))
                text_x=x+swatch+12
                p.drawText(QRectF(text_x,y,max(10,w-text_x-12),row_h),Qt.AlignmentFlag.AlignVCenter,f"{r['ten']}  {float(r['tong']/total)*100:.1f}%")
        else:
            left,right=16,w-16
            dx=(right-left)/len(self.rows)
            maxv=max(float(r["tong"]) for r in self.rows)
            # Co chữ theo chiều rộng thực của mỗi cột, không ép khung cuộn.
            for co_chu in (10,9,8,7):
                p.setFont(QFont("Arial",co_chu))
                fm=p.fontMetrics()
                rong=max(max(fm.horizontalAdvance(trieu(r["tong"])),fm.horizontalAdvance(r["ten"])) for r in self.rows)
                if rong+3<=dx:
                    break
            buoc_nhan=max(1,int((rong+3)/max(1,dx)+0.999))
            top,bottom=48,h-32
            p.setPen(QColor("#536D82"))
            ghi_chu=self.rows[0].get("ghi_chu_nhom")
            if ghi_chu:
                p.drawText(QRectF(left,5,right-left,20),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,ghi_chu)
            p.drawText(QRectF(left,5,right-left,20),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,"Đơn vị: triệu đồng")
            for i in range(5):
                y=bottom-(bottom-top)*i/4
                p.setPen(QPen(QColor("#DFE8ED")))
                p.drawLine(int(left),int(y),int(right),int(y))
            for i,r in enumerate(self.rows):
                bh=(bottom-top)*max(0,float(r["tong"]))/maxv
                x=left+i*dx
                p.fillRect(QRectF(x+dx*.16,bottom-bh,min(dx*.68,72),bh).translated(max(0,(dx*.68-72)/2),0),QColor("#008A95"))
                p.setPen(QColor("#20354D"))
                if i%buoc_nhan==0:
                    # Khi cửa sổ quá hẹp, giảm mật độ nhãn nhưng giữ đủ cột.
                    # Rê chuột vẫn xem được chính xác mọi mốc.
                    label_w=min(dx*buoc_nhan,w)
                    label_x=max(0,min(x+(dx-label_w)/2,w-label_w))
                    if r["tong"]>0:
                        p.drawText(QRectF(label_x,bottom-bh-fm.height()-4,label_w,fm.height()),Qt.AlignmentFlag.AlignCenter,trieu(r["tong"]))
                    p.setPen(QColor("#536D82"))
                    p.drawText(QRectF(label_x,bottom+5,label_w,25),Qt.AlignmentFlag.AlignCenter,r["ten"])
        p.end()

class BieuDoChiPhi(QWidget):
    """Thanh cơ cấu chi phí; xử lý cả kỳ không có doanh thu hoặc bị âm."""
    def __init__(self):
        super().__init__()
        self.tong=None
        self.setFixedHeight(76)
    def cap_nhat(self,tong):
        self.tong=tong
        dt,cp=tong["tong"],tong["chi_phi"]
        self.setFixedHeight(76 if dt>0 and 0<=cp<=dt else 104)
        self.update()
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(),QColor("white"))
        if not self.tong:
            p.end()
            return
        dt=float(self.tong["tong"])
        cp=float(self.tong["chi_phi"])
        w=max(1,self.width()-32)
        if dt>0 and 0<=cp<=dt:
            ty_le=cp/dt
            p.setFont(QFont("Arial",12,QFont.Weight.Bold))
            items=[
                (QRectF(16,12,w*ty_le,38),"#D97775",f"Chi phí: {ty_le*100:.2f}%"),
                (QRectF(16+w*ty_le,12,w*(1-ty_le),38),"#008A95",f"Còn lại: {(1-ty_le)*100:.2f}%"),
            ]
            for rect,mau,nhan in items:
                p.fillRect(rect,QColor(mau))
            for i,(rect,mau,nhan) in enumerate(items):
                if rect.width()>=p.fontMetrics().horizontalAdvance(nhan)+12:
                    p.setPen(QColor("#FFFFFF"))
                    p.drawText(rect,Qt.AlignmentFlag.AlignCenter,nhan)
                else:
                    # Tỷ lệ quá nhỏ hoặc bằng 0: vẫn hiện đủ chữ,
                    # không làm sai chiều rộng thanh theo tỷ lệ thực.
                    p.setPen(QColor("#A62E2E" if i==0 else "#006E77"))
                    p.setFont(QFont("Arial",10))
                    p.drawText(QRectF(16,52,w,20),Qt.AlignmentFlag.AlignLeft if i==0 else Qt.AlignmentFlag.AlignRight,nhan)
                    p.setFont(QFont("Arial",12,QFont.Weight.Bold))
        else:
            p.setFont(QFont("Arial",10))
            muc=max(dt,cp,1)
            p.setPen(QColor("#20354D"))
            p.drawText(QRectF(16,4,w,19),Qt.AlignmentFlag.AlignLeft,f"Doanh thu (xanh): {tien(dt)}")
            p.fillRect(QRectF(16,25,w*max(0,dt)/muc,12),QColor("#008A95"))
            p.drawText(QRectF(16,40,w,19),Qt.AlignmentFlag.AlignLeft,f"Chi phí (đỏ): {tien(cp)}")
            p.fillRect(QRectF(16,61,w*max(0,cp)/muc,12),QColor("#D97775"))
            p.drawText(QRectF(16,76,w,20),Qt.AlignmentFlag.AlignLeft,"Chi phí vượt doanh thu" if cp>dt else "Chưa có doanh thu và chi phí trong kỳ")
        p.end()

class GiaoDienThongKeDoanhThu(QWidget):
    def __init__(self,nguoi_dung):
        super().__init__()
        self.nguoi_dung=nguoi_dung
        self.service=DichVuThongKeDoanhThu()
        self.du_lieu=None
        root=QVBoxLayout(self)
        root.setContentsMargins(15,15,15,15)
        title=QLabel("THỐNG KÊ DOANH THU & CHI PHÍ")
        title.setStyleSheet("font-size:24px;font-weight:700;color:#20354D")
        root.addWidget(title)
        hang=QHBoxLayout()
        self.kieu=QComboBox()
        for t,k in [("Theo ngày","ngay"),("Theo tháng","thang"),("Theo năm","nam"),("Tùy chọn","tuychon")]:
            self.kieu.addItem(t,k)
        self.kieu.setCurrentIndex(1)
        hang.addWidget(self.kieu)
        self.ngay=QDateEdit(QDate.currentDate())
        self.tu=QDateEdit(QDate.currentDate().addDays(-30))
        self.den=QDateEdit(QDate.currentDate())
        for o in (self.ngay,self.tu,self.den):
            o.setCalendarPopup(True)
            o.setDisplayFormat("dd/MM/yyyy")
        self.thang=QComboBox()
        for m in range(1,13):
            self.thang.addItem(f"Tháng {m}",m)
        self.thang.setCurrentIndex(date.today().month-1)
        self.nam=QSpinBox()
        self.nam.setRange(2000,2199)
        self.nam.setValue(date.today().year)
        self.den_label=QLabel("đến")
        for o in (self.ngay,self.thang,self.nam,self.tu,self.den_label,self.den):
            hang.addWidget(o)
        hang.addStretch()
        b=nut("Thống kê",chinh=True)
        b.clicked.connect(self.tai)
        hang.addWidget(b)
        self.xuat=nut("Xuất Excel")
        self.xuat.clicked.connect(self.xuat_excel)
        hang.addWidget(self.xuat)
        root.addLayout(hang)
        cuon=QScrollArea()
        cuon.setWidgetResizable(True)
        cuon.setFrameShape(QFrame.Shape.NoFrame)
        than=QWidget()
        cuon.setWidget(than)
        bo=QVBoxLayout(than)
        bo.setContentsMargins(0,4,4,4)
        self.ky=QLabel()
        bo.addWidget(self.ky)
        grid=QGridLayout()
        self.nhan={}
        for i,(k,t) in enumerate([("tong","TỔNG DOANH THU"),("luot","LƯỢT ĐÃ THANH TOÁN"),("gui","DOANH THU GỬI XE"),("mat","PHÍ MẤT THẺ"),("boi_thuong","CHI PHÍ BỒI THƯỜNG"),("luong","CHI PHÍ TIỀN LƯƠNG"),("chi_phi","TỔNG CHI PHÍ"),("con_lai","CÒN LẠI SAU CHI PHÍ")]):
            card=QFrame()
            card.setStyleSheet("QFrame {background:white;border:1px solid #DCE6EB;border-radius:8px;} QLabel {border:0;}")
            box=QVBoxLayout(card)
            label=QLabel(t)
            label.setStyleSheet("color:#647F99;font-weight:600;font-size:14px")
            label.setWordWrap(True)
            box.addWidget(label)
            value=QLabel("—")
            value.setStyleSheet("font-size:22px;font-weight:700;color:" + ("#C0392B" if k in ("boi_thuong","luong","chi_phi") else "#008A95"))
            box.addWidget(value)
            self.nhan[k]=value
            grid.addWidget(card,i//4,i%4)
        for cot in range(4):
            grid.setColumnStretch(cot,1)
        bo.addLayout(grid)
        self.nhan_canh_bao=QLabel()
        self.nhan_canh_bao.setWordWrap(True)
        self.nhan_canh_bao.setStyleSheet("color:#B45309;font-size:12px")
        self.nhan_canh_bao.hide()
        bo.addWidget(self.nhan_canh_bao)
        style_muc="font-size:20px;font-weight:700;color:#20354D;padding-top:6px;padding-bottom:3px"
        tieu_de_co_cau=QLabel("CƠ CẤU DOANH THU VÀ CHI PHÍ")
        tieu_de_co_cau.setStyleSheet(style_muc)
        bo.addWidget(tieu_de_co_cau)
        self.co_cau=BieuDoChiPhi()
        bo.addWidget(self.co_cau)
        self.title_bar=QLabel("DOANH THU THEO THỜI GIAN")
        self.title_bar.setStyleSheet(style_muc)
        bo.addWidget(self.title_bar)
        self.bar=BieuDo()
        self.bar.setFixedHeight(310)
        bo.addWidget(self.bar)
        tieu_de_loai=QLabel("DOANH THU THEO LOẠI XE")
        tieu_de_loai.setStyleSheet(style_muc)
        bo.addWidget(tieu_de_loai)
        self.pie=BieuDo(True)
        bo.addWidget(self.pie)
        self.bang=QTableWidget(0,4)
        self.bang.setHorizontalHeaderLabels(["Loại xe","Lượt đã thanh toán","Doanh thu (VNĐ)","Tỷ trọng"])
        self.bang.verticalHeader().hide()
        self.bang.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.setMinimumHeight(215)
        bo.addWidget(self.bang)
        root.addWidget(cuon,1)
        self.kieu.currentIndexChanged.connect(self.doi_kieu)
        self.doi_kieu()
        self.tai()
    def doi_kieu(self,*_):
        k=self.kieu.currentData()
        self.ngay.setVisible(k=="ngay")
        self.thang.setVisible(k=="thang")
        self.nam.setVisible(k in ("thang","nam"))
        for o in (self.tu,self.den,self.den_label):
            o.setVisible(k=="tuychon")
    def tai(self):
        k=self.kieu.currentData()
        y,m=self.nam.value(),self.thang.currentData()
        if k=="ngay":
            tu=den=self.ngay.date().toPyDate()
        elif k=="thang":
            tu,den=date(y,m,1),date(y,m,monthrange(y,m)[1])
        elif k=="nam":
            tu,den=date(y,1,1),date(y,12,31)
        else:
            tu,den=self.tu.date().toPyDate(),self.den.date().toPyDate()
        try:
            self.du_lieu=self.service.thong_ke(self.nguoi_dung,tu,den,k)
        except Exception as e:
            QMessageBox.warning(self,"Không thống kê được",str(e))
            return
        d=self.du_lieu
        self.ky.setText(f"Kỳ thống kê: {tu:%d/%m/%Y} – {den:%d/%m/%Y} | Doanh thu theo thời điểm thanh toán")
        for key,label in self.nhan.items():
            label.setText(str(d["tong"][key]) if key=="luot" else tien(d["tong"][key]))
        self.nhan["con_lai"].setStyleSheet("font-size:22px;font-weight:700;color:" + ("#C0392B" if d["tong"]["con_lai"]<0 else "#008A95"))
        canh_bao=[]
        if d["tong"]["ca_chua_xac_nhan"]:
            canh_bao.append(f'{d["tong"]["ca_chua_xac_nhan"]} phân công đã kết thúc ca nhưng chưa xác nhận chấm công, chưa tính lương.')
        if d["tong"]["ca_thieu_don_gia"]:
            canh_bao.append(f'{d["tong"]["ca_thieu_don_gia"]} ca có mặt thiếu đơn giá, chưa tính lương.')
        self.nhan_canh_bao.setText(" ".join(canh_bao))
        self.nhan_canh_bao.setVisible(bool(canh_bao))
        self.co_cau.cap_nhat(d["tong"])
        self.bar.cap_nhat(du_lieu_bieu_do(d))
        self.pie.cap_nhat(d["loai_xe"])
        self.bang.setRowCount(len(d["loai_xe"])+1)
        total=d["tong"]["tong"]
        for i,r in enumerate(d["loai_xe"]+[d["tong"]]):
            for j,v in enumerate([r["ten"],r["luot"],tien(r["tong"]),f"{float(r['tong']/total)*100:.1f}%" if total else "0%"]):
                self.bang.setItem(i,j,QTableWidgetItem(str(v)))
    def showEvent(self,event):
        super().showEvent(event)
        self.tai()
    def xuat_excel(self):
        d=self.du_lieu
        if not d:
            return
        path,_=QFileDialog.getSaveFileName(self,"Xuất thống kê doanh thu và chi phí",f"Doanh_thu_chi_phi_{d['tu']:%Y%m%d}_{d['den']:%Y%m%d}.xlsx","Excel (*.xlsx)")
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path+=".xlsx"
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font,PatternFill
            from openpyxl.utils import get_column_letter
            wb=Workbook()
            for i,(name,rows) in enumerate([("Tổng hợp doanh thu và chi phí",[d["tong"]]),("Theo thời gian",d["thoi_gian"]),("Theo loại xe",d["loai_xe"])]):
                ws=wb.active if i==0 else wb.create_sheet()
                ws.title=name
                ws.append([f"Kỳ: {d['tu']:%d/%m/%Y} – {d['den']:%d/%m/%Y}"])
                headers=["Nội dung","Lượt đã thanh toán","Phí gửi xe (VNĐ)","Phí mất thẻ (VNĐ)","Tổng doanh thu (VNĐ)"]
                if i==0:
                    headers.extend(["Chi phí bồi thường (VNĐ)","Chi phí tiền lương (VNĐ)","Tổng chi phí (VNĐ)","Còn lại sau chi phí (VNĐ)"])
                ws.append(headers)
                for r in rows:
                    values=[r["ten"],r["luot"],r["gui"],r["mat"],r["tong"]]
                    if i==0:
                        values.extend([r["boi_thuong"],r["luong"],r["chi_phi"],r["con_lai"]])
                    ws.append(values)
                    for col in range(3,len(values)+1):
                        ws.cell(ws.max_row,col).number_format="#,##0"
                for c in ws[2]:
                    c.fill=PatternFill("solid",fgColor="008A95")
                    c.font=Font(bold=True,color="FFFFFF")
                for j,w in enumerate([38,24,25,25,27]+([32,32,27,36] if i==0 else []),1):
                    ws.column_dimensions[get_column_letter(j)].width=w
                ws.freeze_panes="B3"
                ws.auto_filter.ref=f"A2:{get_column_letter(len(headers))}{ws.max_row}"
                if i==0:
                    ws.append([])
                    ws.append(["Bồi thường theo ngày lập biên bản; lương theo ngày bắt đầu ca đã xác nhận có mặt."])
                    ws.append(["Chưa bao gồm các chi phí vận hành khác."])
                    ws.append(["Phân công đã kết thúc ca chưa xác nhận",d["tong"]["ca_chua_xac_nhan"]])
                    ws.append(["Ca có mặt thiếu đơn giá",d["tong"]["ca_thieu_don_gia"]])
            wb.save(path)
            QMessageBox.information(self,"Đã xuất Excel",path)
        except Exception as e:
            QMessageBox.warning(self,"Không xuất được Excel",str(e))
