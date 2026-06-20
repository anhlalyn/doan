from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt


OUTPUT = Path("docs/report/De-cuong-do-an-tot-nghiep-Smart-Parking.docx")
SOURCE_CONTENT = Path("docs/report/noidung.txt")
FONT_NAME = "Times New Roman"
FONT_SIZE = 13


def set_font(run, size=FONT_SIZE, bold=False, italic=False):
    run.font.name = FONT_NAME
    run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT_NAME)
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic


def set_paragraph(paragraph, align=None, before=0, after=0, line_spacing=1.0):
    if align is not None:
        paragraph.alignment = align
    paragraph.paragraph_format.space_before = Pt(before)
    paragraph.paragraph_format.space_after = Pt(after)
    paragraph.paragraph_format.line_spacing = line_spacing


def add_run(paragraph, text, size=FONT_SIZE, bold=False, italic=False):
    run = paragraph.add_run(text)
    set_font(run, size=size, bold=bold, italic=italic)
    return run


def clear_cell(cell):
    cell.text = ""
    for paragraph in cell.paragraphs:
        paragraph.text = ""


def set_cell_margins(cell, top=60, start=80, bottom=60, end=80):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{margin}"))
        if node is None:
            node = OxmlElement(f"w:{margin}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_width(cell, width_cm):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_w = tc_pr.first_child_found_in("w:tcW")
    if tc_w is None:
        tc_w = OxmlElement("w:tcW")
        tc_pr.append(tc_w)
    tc_w.set(qn("w:w"), str(int(width_cm * 567)))
    tc_w.set(qn("w:type"), "dxa")


def set_table_width(table, width_cm):
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.first_child_found_in("w:tblW")
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), str(int(width_cm * 567)))
    tbl_w.set(qn("w:type"), "dxa")
    table.autofit = False


def set_table_borders(table, size="6", color="000000"):
    borders = table._tbl.tblPr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        table._tbl.tblPr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = borders.find(qn(f"w:{edge}"))
        if element is None:
            element = OxmlElement(f"w:{edge}")
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), size)
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), color)


def set_row_height(row, height_cm):
    row.height = Cm(height_cm)
    row.height_rule = WD_ROW_HEIGHT_RULE.EXACTLY


def set_row_min_height(row, height_cm):
    row.height = Cm(height_cm)
    row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST


def add_header_cell(cell, lines):
    clear_cell(cell)
    set_cell_margins(cell, top=40, start=60, bottom=40, end=60)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
    for index, line in enumerate(lines):
        paragraph = cell.paragraphs[0] if index == 0 else cell.add_paragraph()
        set_paragraph(paragraph, WD_ALIGN_PARAGRAPH.CENTER, after=0, line_spacing=1.0)
        add_run(paragraph, line, bold=True)


def add_label(paragraph, text):
    add_run(paragraph, text, bold=True)


def add_italic(paragraph, text):
    add_run(paragraph, text, italic=True)


def add_cell_paragraph(cell, text="", align=WD_ALIGN_PARAGRAPH.LEFT, bold=False, italic=False, after=2):
    paragraph = cell.add_paragraph()
    set_paragraph(paragraph, align, after=after, line_spacing=1.0)
    add_run(paragraph, text, bold=bold, italic=italic)
    return paragraph


def add_labeled_line(cell, label, value=""):
    clear_cell(cell)
    set_cell_margins(cell)
    paragraph = cell.paragraphs[0]
    set_paragraph(paragraph, WD_ALIGN_PARAGRAPH.LEFT, after=0)
    add_label(paragraph, label)
    if value:
        add_run(paragraph, value)


def build_topic_content():
    raw_text = SOURCE_CONTENT.read_text(encoding="utf-8")
    return write_complete_proposal_content(raw_text)


def write_complete_proposal_content(raw_text):
    """Use noidung.txt as the source material, then rewrite it as a formal proposal."""
    normalized = raw_text.lower()
    has_security = "an ninh" in normalized
    has_dashboard = "dashboard" in normalized
    has_slot_monitoring = "slot" in normalized or "ô đỗ" in normalized

    parts = [
        (
            "Lý do chọn đề tài: Hiện nay, nhu cầu gửi xe tại các trường học, bệnh viện, trung tâm "
            "thương mại, khu dân cư và bãi xe công cộng ngày càng tăng. Nhiều bãi xe vẫn vận hành "
            "theo phương thức thủ công, phụ thuộc vào nhân viên trực cổng, vé giấy, quan sát camera "
            "rời rạc và ghi nhận thông tin bằng tay. Cách làm này dễ phát sinh sai sót khi quản lý "
            "biển số, khó kiểm soát số lượng xe theo thời gian thực, mất thời gian tìm vị trí đỗ, "
            "khó tra cứu xe và tiềm ẩn rủi ro về an ninh. Vì vậy, việc thiết kế hệ thống bãi đỗ xe "
            "thông minh là cần thiết nhằm tự động hóa quy trình quản lý phương tiện, giảm tải cho "
            "nhân viên vận hành và nâng cao trải nghiệm của người gửi xe."
        ),
        (
            "Mục tiêu đề tài: Đề tài hướng đến xây dựng mô hình hệ thống bãi đỗ xe thông minh có "
            "khả năng quản lý toàn bộ quá trình từ lúc xe đi vào, được cấp vị trí đỗ, được giám sát "
            "trong bãi cho đến khi xe rời khỏi bãi. Hệ thống cần tự động nhận diện biển số xe, phân "
            "loại phương tiện, kiểm tra số ô còn trống, điều phối vị trí đỗ tối ưu, theo dõi trạng "
            "thái từng ô đỗ, phát hiện hành vi đỗ sai quy định, hỗ trợ tìm kiếm xe nhanh chóng và "
            "cung cấp giao diện giám sát trực quan cho người quản lý."
        ),
        (
            "Phạm vi thực hiện: Hệ thống được thiết kế theo mô hình demo phục vụ đồ án tốt nghiệp, "
            "tập trung vào bốn nhóm chức năng chính: cổng kiểm soát tự động, quản lý và giám sát ô "
            "đỗ, dashboard quản lý tập trung, xử lý ngoại cảnh và an ninh. Tại cổng vào/ra, camera "
            "ghi nhận hình ảnh biển số, mô hình YOLO kết hợp OpenCV xử lý nhận diện, backend lưu "
            "thông tin biển số, loại xe, thời gian vào/ra và hình ảnh đối chứng. Khi bãi còn chỗ "
            "trống, hệ thống cho phép barrier mở và gợi ý khu vực, ô đỗ phù hợp; khi bãi đầy, hệ "
            "thống hiển thị cảnh báo và không cho xe vào."
        ),
        (
            "Nội dung triển khai: Bãi xe được chia thành nhiều khu vực hoặc tầng để dễ quản lý và "
            "mở rộng. Mỗi khu vực có thể bố trí camera giám sát, cảm biến siêu âm hoặc cảm biến từ "
            "kết hợp ESP32 để phát hiện trạng thái từng ô đỗ. Hệ thống theo dõi ô trống, ô đang sử "
            "dụng, ô bảo trì và ô có xe đỗ sai quy định. Khi xe đỗ lệch, đè vạch hoặc chiếm nhiều ô, "
            "hệ thống bật đèn cảnh báo, phát loa nhắc nhở và ghi nhận vi phạm để người quản lý xử lý."
        ),
    ]

    if has_dashboard:
        parts.append(
            "Dashboard quản lý: Giao diện quản trị hiển thị sơ đồ bãi xe theo thời gian thực, trạng "
            "thái từng slot bằng màu sắc, tổng số xe hiện tại, số ô trống, tỷ lệ lấp đầy, doanh thu "
            "và danh sách xe vi phạm. Người quản lý có thể tra cứu phương tiện theo biển số, xem khu "
            "vực và ô đỗ hiện tại, theo dõi thời gian gửi xe, kiểm tra xe đỗ quá lâu và hỗ trợ khách "
            "hàng tìm lại xe trong bãi."
        )

    if has_slot_monitoring:
        parts.append(
            "Điều phối và tìm kiếm phương tiện: Sau khi nhận diện xe tại cổng, hệ thống tính toán "
            "vị trí đỗ phù hợp dựa trên số ô trống, khu vực còn chỗ và loại phương tiện. Thông tin "
            "điều hướng có thể hiển thị trên màn hình LED như mã khu vực, mã ô đỗ hoặc hướng di "
            "chuyển. Khi cần tìm xe, người dùng hoặc nhân viên nhập biển số để hệ thống trả về vị "
            "trí xe, đồng thời đánh dấu ô đỗ trên bản đồ bãi xe."
        )

    if has_security:
        parts.append(
            "An ninh và điều kiện vận hành: Hệ thống lưu trữ dữ liệu phương tiện, hình ảnh lúc vào "
            "và lúc ra để phục vụ đối chiếu. Trong hướng phát triển mở rộng, hệ thống có thể hỗ trợ "
            "nhận diện tài xế, phát hiện xe nghi vấn, cảnh báo xe đỗ quá lâu và hoạt động trong điều "
            "kiện ban đêm hoặc thời tiết xấu bằng camera hồng ngoại, camera Starlight, đèn LED hỗ "
            "trợ, thiết bị đạt chuẩn IP66/IP67 và thuật toán tăng cường ảnh."
        )

    parts.extend(
        [
            (
                "Công nghệ sử dụng: Phần mềm dự kiến sử dụng Python, OpenCV, YOLO, Flask hoặc Django, "
                "ReactJS, PostgreSQL/MySQL và MQTT hoặc WebSocket để cập nhật dữ liệu thời gian thực. "
                "Phần cứng gồm camera AI, ESP32, barrier tự động, màn hình LED, đèn LED báo trạng "
                "thái, loa cảnh báo, cảm biến siêu âm hoặc cảm biến từ."
            ),
            (
                "Phương pháp thực hiện: Đề tài được thực hiện theo các bước gồm khảo sát nghiệp vụ "
                "bãi xe, phân tích yêu cầu, thiết kế kiến trúc tổng thể, thiết kế cơ sở dữ liệu, xây "
                "dựng backend, phát triển dashboard, tích hợp module nhận diện biển số, kết nối thiết "
                "bị IoT, xây dựng chức năng giám sát ô đỗ, kiểm thử các luồng xe vào/ra, kiểm thử "
                "chức năng tìm xe, cảnh báo vi phạm và hoàn thiện tài liệu báo cáo."
            ),
            (
                "Kết quả mong đợi: Hoàn thành một mô hình hệ thống bãi đỗ xe thông minh có thể trình "
                "bày trực quan trong buổi bảo vệ, gồm chức năng nhận diện biển số, phân loại phương "
                "tiện, kiểm tra chỗ trống, cấp phát vị trí đỗ, giám sát trạng thái ô đỗ, cảnh báo "
                "đỗ sai, tra cứu vị trí xe, thống kê tình trạng bãi xe và hỗ trợ quản lý an ninh. "
                "Đề tài có ý nghĩa thực tiễn trong việc giảm thao tác thủ công, tăng hiệu quả khai "
                "thác bãi xe, nâng cao an toàn phương tiện và tạo nền tảng mở rộng cho các hệ thống "
                "bãi đỗ xe thông minh trong thực tế."
            ),
        ]
    )

    return "\n".join(parts)


def build_plan_content():
    return (
        "Tuần 1: Khảo sát quy trình quản lý bãi xe, xác định các tác nhân sử dụng hệ thống và thu "
        "thập yêu cầu chức năng, phi chức năng.\n"
        "Tuần 2: Phân tích nghiệp vụ, thiết kế kiến trúc tổng thể, luồng xe vào/ra, luồng cấp phát "
        "ô đỗ, luồng tìm xe và luồng cảnh báo vi phạm.\n"
        "Tuần 3: Thiết kế cơ sở dữ liệu gồm bảng phương tiện, khách hàng, thẻ/vé, khu vực, tầng, "
        "ô đỗ, camera, phiên gửi xe, thanh toán và vi phạm.\n"
        "Tuần 4: Xây dựng backend, cấu trúc API, chức năng quản lý dữ liệu danh mục, lưu lịch sử "
        "gửi xe và xử lý trạng thái phiên gửi xe.\n"
        "Tuần 5: Tích hợp module nhận diện biển số bằng YOLO/OpenCV, xử lý ảnh từ camera, lưu ảnh "
        "đối chứng và kết quả nhận diện.\n"
        "Tuần 6: Kết nối ESP32 với RFID/NFC, barrier, cảm biến, đèn LED và loa cảnh báo; xây dựng "
        "API giao tiếp giữa thiết bị và backend.\n"
        "Tuần 7: Hoàn thiện luồng xe vào bãi: nhận diện biển số, kiểm tra chỗ trống, tạo phiên gửi "
        "xe, gợi ý vị trí đỗ và mở barrier.\n"
        "Tuần 8: Xây dựng module giám sát ô đỗ, cập nhật trạng thái slot, phát hiện xe đỗ sai, đè "
        "vạch hoặc đỗ không đúng vị trí được chỉ định.\n"
        "Tuần 9: Hoàn thiện luồng xe ra bãi: đối chiếu biển số/thẻ, tính phí gửi xe, cập nhật thời "
        "gian ra và giải phóng ô đỗ.\n"
        "Tuần 10: Phát triển dashboard quản lý gồm bản đồ bãi xe, danh sách xe đang gửi, tra cứu "
        "vị trí xe, thống kê doanh thu, ô trống và cảnh báo vi phạm.\n"
        "Tuần 11: Kiểm thử tích hợp toàn hệ thống, kiểm tra các kịch bản lỗi, hiệu chỉnh giao diện, "
        "thiết bị và dữ liệu demo.\n"
        "Tuần 12: Hoàn thiện báo cáo, slide thuyết trình, video demo, tài liệu hướng dẫn sử dụng và "
        "chuẩn bị kịch bản bảo vệ đồ án."
    )


def add_multiline_text(cell, text):
    for index, line in enumerate(text.splitlines()):
        paragraph = cell.paragraphs[0] if index == 0 and not cell.paragraphs[0].text else cell.add_paragraph()
        set_paragraph(paragraph, WD_ALIGN_PARAGRAPH.JUSTIFY, after=2, line_spacing=1.0)
        add_run(paragraph, line)


def create_document():
    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(0.7)
    section.bottom_margin = Cm(0.7)
    section.left_margin = Cm(1.4)
    section.right_margin = Cm(1.4)

    normal = doc.styles["Normal"]
    normal.font.name = FONT_NAME
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), FONT_NAME)
    normal.font.size = Pt(FONT_SIZE)

    header = doc.add_table(rows=1, cols=2)
    header.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_width(header, 16.8)
    set_table_borders(header, size="4")
    set_width(header.rows[0].cells[0], 8.4)
    set_width(header.rows[0].cells[1], 8.4)
    set_row_height(header.rows[0], 1.75)
    add_header_cell(
        header.rows[0].cells[0],
        ["TRƯỜNG ĐẠI HỌC BÌNH DƯƠNG", "VIỆN TRÍ TUỆ NHÂN TẠO VÀ", "CHUYỂN ĐỔI SỐ"],
    )
    add_header_cell(
        header.rows[0].cells[1],
        ["CỘNG HOÀ XÃ HỘI CHỦ NGHĨA VIỆT NAM", "Độc lập - Tự do - Hạnh phúc"],
    )

    title = doc.add_paragraph()
    set_paragraph(title, WD_ALIGN_PARAGRAPH.CENTER, before=8, after=10)
    add_run(title, "ĐỀ CƯƠNG ĐỒ ÁN TỐT NGHIỆP", bold=True)

    form = doc.add_table(rows=6, cols=1)
    form.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_width(form, 16.8)
    set_table_borders(form, size="8")
    for row in form.rows:
        set_width(row.cells[0], 16.8)
        set_cell_margins(row.cells[0], top=55, start=80, bottom=55, end=80)
        row.cells[0].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP

    set_row_height(form.rows[0], 0.65)
    set_row_height(form.rows[1], 0.65)
    set_row_height(form.rows[2], 0.65)
    set_row_height(form.rows[3], 1.85)
    set_row_min_height(form.rows[4], 7.1)
    set_row_min_height(form.rows[5], 4.95)

    add_labeled_line(form.rows[0].cells[0], "TÊN ĐỀ TÀI: ", "THIẾT KẾ HỆ THỐNG BÃI ĐỖ XE THÔNG MINH")
    add_labeled_line(form.rows[1].cells[0], "Cán bộ hướng dẫn (CBHD): ", "................................................................")
    add_labeled_line(
        form.rows[2].cells[0],
        "Thời gian thực hiện: ",
        "Từ ngày........................đến ngày........................",
    )

    student_cell = form.rows[3].cells[0]
    clear_cell(student_cell)
    set_cell_margins(student_cell)
    paragraph = student_cell.paragraphs[0]
    set_paragraph(paragraph, WD_ALIGN_PARAGRAPH.LEFT, after=8)
    add_label(paragraph, "Sinh viên thực hiện:")
    add_cell_paragraph(student_cell, "<Họ tên sinh viên 1 – MSSV>", after=8)
    add_cell_paragraph(student_cell, "<Họ tên sinh viên 2 – MSSV>", after=0)

    content_cell = form.rows[4].cells[0]
    clear_cell(content_cell)
    set_cell_margins(content_cell)
    paragraph = content_cell.paragraphs[0]
    set_paragraph(paragraph, WD_ALIGN_PARAGRAPH.LEFT, after=3)
    add_label(paragraph, "Nội dung đề tài: ")
    add_italic(
        paragraph,
        "(Mô tả chi tiết lý do, mục tiêu, phạm vi, ý nghĩa, đối tượng, phương pháp thực hiện, "
        "kết quả mong đợi của đề tài)",
    )
    add_multiline_text(content_cell, build_topic_content())

    plan_cell = form.rows[5].cells[0]
    clear_cell(plan_cell)
    set_cell_margins(plan_cell)
    paragraph = plan_cell.paragraphs[0]
    set_paragraph(paragraph, WD_ALIGN_PARAGRAPH.LEFT, after=3)
    add_label(paragraph, "Kế hoạch thực hiện: ")
    add_italic(paragraph, "(Mô tả kế hoạch làm việc và phân công công việc cho từng sinh viên tham gia)")
    add_multiline_text(plan_cell, build_plan_content())

    doc.add_paragraph()

    signature = doc.add_table(rows=1, cols=2)
    signature.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_width(signature, 16.8)
    set_table_borders(signature, size="4")
    set_width(signature.rows[0].cells[0], 6.7)
    set_width(signature.rows[0].cells[1], 10.1)
    set_row_height(signature.rows[0], 3.1)

    left = signature.rows[0].cells[0]
    right = signature.rows[0].cells[1]
    clear_cell(left)
    clear_cell(right)
    set_cell_margins(left)
    set_cell_margins(right)

    paragraph = left.paragraphs[0]
    set_paragraph(paragraph, WD_ALIGN_PARAGRAPH.CENTER, after=0)
    add_run(paragraph, "VIỆN TRƯỞNG", bold=True)
    paragraph = left.add_paragraph()
    set_paragraph(paragraph, WD_ALIGN_PARAGRAPH.CENTER, after=0)
    add_run(paragraph, "(Ký tên và ghi rõ họ tên)")

    paragraph = right.paragraphs[0]
    set_paragraph(paragraph, WD_ALIGN_PARAGRAPH.CENTER, after=0)
    add_run(paragraph, "Thành phố Hồ Chí Minh, ngày.....tháng .....năm.....", italic=True)
    paragraph = right.add_paragraph()
    set_paragraph(paragraph, WD_ALIGN_PARAGRAPH.CENTER, after=0)
    add_run(paragraph, "GV HƯỚNG DẪN", bold=True)
    paragraph = right.add_paragraph()
    set_paragraph(paragraph, WD_ALIGN_PARAGRAPH.CENTER, after=0)
    add_run(paragraph, "(Ký tên và ghi rõ họ tên)")

    return doc


if __name__ == "__main__":
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    document = create_document()
    document.save(OUTPUT)
    print(OUTPUT)
