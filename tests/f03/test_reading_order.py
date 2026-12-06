"""T089: reading order and paragraphs from line geometry (two-block header, label/value rows, curled paper)."""
import unittest

import cv2
import numpy as np

from scan_service.adapters.layout import text_axis, text_height
from scan_service.ir_builder import build_page

W, H = 1500, 2000
ART = {'artifact_id': 'art-0', 'sha256': 'a' * 64, 'mime': 'image/png'}


def tilted(x0, x1, y_left, slope, h=30):
    """Polygon of a straight text line from x0 to x1 whose centre starts at y_left and rises by slope."""
    y_right = y_left + slope * (x1 - x0)
    return [[x0, y_left - h / 2], [x1, y_right - h / 2], [x1, y_right + h / 2], [x0, y_left + h / 2]]


def line(text, poly=None, box=None, conf=0.95):
    """A recognised line as the pipeline hands it over: box, text, and height + axis from its polygon."""
    if box is None:
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        box = [min(xs), min(ys), max(xs), max(ys)]
    return {'bbox': [float(v) for v in box], 'text': text, 'confidence': conf, 'height': text_height(poly, box),
            'axis': text_axis(poly, box)}


def flat(text, x0, y0, x1, h=30):
    return line(text, [[x0, y0], [x1, y0], [x1, y0 + h], [x0, y0 + h]])


def page(lines):
    result = {'page_id': '00000000-0000-4000-8000-000000000000', 'page_index': 0, 'status': 'ready',
              'width': W, 'height': H, 'source_width': W, 'source_height': H, 'original': ART, 'selected': ART,
              'matrix': [[1, 0, 0], [0, 1, 0], [0, 0, 1]], 'lines': lines, 'tables': [], 'figures': [],
              'columns': None, 'layout': {'headings': True}, 'warnings': []}
    return build_page(result)


def paragraphs(ir):
    return [' '.join(l['text_raw'] for l in e['lines']) for e in ir['elements']]


def texts(ir):
    return [l['text_raw'] for e in ir['elements'] for l in e['lines']]


class TextAxisTests(unittest.TestCase):
    def test_axis_runs_through_the_middle_of_a_tilted_line(self):
        poly = tilted(100, 1300, 200, -0.08)
        xl, yl, xr, yr = text_axis(poly, None)
        self.assertAlmostEqual(xl, 100, delta=1)
        self.assertAlmostEqual(yl, 200, delta=1)
        self.assertAlmostEqual(xr, 1300, delta=1)
        self.assertAlmostEqual(yr, 200 - 0.08 * 1200, delta=1)

    def test_axis_of_a_rotated_rectangle_ignores_point_order(self):
        poly = cv2.boxPoints(((700.0, 500.0), (1000.0, 30.0), -4.0)).tolist()
        xl, yl, xr, yr = text_axis(poly, None)
        self.assertLess(xl, xr)
        self.assertAlmostEqual((yl + yr) / 2, 500, delta=1)
        self.assertAlmostEqual((yr - yl) / (xr - xl), np.tan(np.radians(-4.0)), delta=0.01)

    def test_without_polygon_the_box_centre_line_is_used(self):
        self.assertEqual(text_axis(None, [10, 20, 110, 60]), [10.0, 40.0, 110.0, 40.0])


class HeaderBlockTests(unittest.TestCase):
    """Administrative header: agency block on the left, national motto block on the right, both centred."""

    def lines(self):
        return [flat('CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM', 810, 46, 1356, 40),
                flat('ĐẠI HỌC ĐÀ NẴNG', 264, 52, 519, 40),
                flat('Độc lập - Tự do - Hạnh phúc', 920, 90, 1240, 36),
                flat('TRƯỜNG ĐẠI HỌC BÁCH KHOA', 184, 94, 592, 32),
                flat('KẾT QUẢ RÈN LUYỆN', 560, 240, 1000, 48)]

    def test_left_block_is_read_before_the_right_block(self):
        self.assertEqual(texts(page(self.lines())),
                         ['ĐẠI HỌC ĐÀ NẴNG', 'TRƯỜNG ĐẠI HỌC BÁCH KHOA', 'CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM',
                          'Độc lập - Tự do - Hạnh phúc', 'KẾT QUẢ RÈN LUYỆN'])

    def test_header_lines_are_not_joined_across_blocks(self):
        for text in paragraphs(page(self.lines())):
            self.assertFalse('NẴNG' in text and 'CỘNG' in text, text)
            self.assertFalse('KHOA' in text and 'Độc lập' in text, text)


class LabelValueTests(unittest.TestCase):
    """A label/value form: each row is one paragraph "label value"; rows are never reflowed together."""

    ROWS = [('Họ và tên:', 'NGUYỄN THÁI NGỌC THẢO'), ('Ngày sinh:', '15/7/2005'), ('Nơi sinh:', 'Thành phố Đà Nẵng'),
            ('Lớp:', '23T_Nhat2'), ('Ngành đào tạo:', 'Công nghệ Thông tin'), ('Hệ đào tạo:', 'Chính quy')]

    def lines(self):
        out = []
        for k, (label, value) in enumerate(self.ROWS):
            y = 340 + 40 * k
            out.append(flat(value, 567, y - 2, 567 + 22 * len(value), 34))     # value box first: detector order
            out.append(flat(label, 272, y, 272 + 16 * len(label), 32))     # 16 px a character, as on IMG_3030
        out.append(flat('Kết quả quá trình rèn luyện:', 285, 340 + 40 * 6 + 22, 860, 32))
        return out

    def test_each_row_is_one_paragraph_label_then_value(self):
        self.assertEqual(paragraphs(page(self.lines()))[:6], [f'{a} {b}' for a, b in self.ROWS])

    def test_line_after_the_form_is_its_own_paragraph(self):
        self.assertEqual(paragraphs(page(self.lines()))[6:], ['Kết quả quá trình rèn luyện:'])

    def test_label_set_larger_than_its_value_stays_on_its_row(self):
        lines = self.lines()
        lines[7] = flat('Lớp:', 264, 456, 349, 48)            # IMG_3030: "Lớp:" box 48 px, value 34 px
        self.assertIn('Lớp: 23T_Nhat2', paragraphs(page(lines)))

    def test_curled_form_pairs_labels_and_values_in_order(self):
        """IMG_3029: after flattening, the label column still sits ~0.6 row lower than the value column."""
        lines = []
        for k, (label, value) in enumerate(self.ROWS):
            y = 240 + 47 * k
            lines.append(line(value, tilted(494, 494 + 22 * len(value), y, -0.025, 34)))
            lines.append(line(label, tilted(193, 193 + 16 * len(label), y + 30, -0.06, 34)))
        lines.append(line('Kết quả quá trình rèn luyện:', tilted(183, 593, 240 + 47 * 6 + 40, -0.05, 34)))
        self.assertEqual(paragraphs(page(lines)),
                         [f'{a} {b}' for a, b in self.ROWS] + ['Kết quả quá trình rèn luyện:'])

    def test_numbered_items_and_a_row_with_two_fields(self):
        lines = [flat('1. Họ tên: NGUYỄN THÁI NGỌC THẢO', 30, 870, 600, 34), flat('Giới tính: Nữ', 640, 872, 820, 32),
                 flat('2. Ngày, tháng, năm sinh: 15/07/2005', 30, 918, 640, 34),
                 flat('3. Nơi sinh: Bệnh viện Đà Nẵng', 30, 966, 520, 34),
                 flat('Xã/ Phường/ Đặc khu: Phường Hải Châu', 100, 1014, 640, 34)]
        self.assertEqual(paragraphs(page(lines)),
                         ['1. Họ tên: NGUYỄN THÁI NGỌC THẢO Giới tính: Nữ', '2. Ngày, tháng, năm sinh: 15/07/2005',
                          '3. Nơi sinh: Bệnh viện Đà Nẵng', 'Xã/ Phường/ Đặc khu: Phường Hải Châu'])


class CentredTitleTests(unittest.TestCase):
    def test_centred_title_lines_do_not_swallow_the_body(self):
        lines = [flat('THƯ ĐỀ ĐẠT NGUYỆN VỌNG HỌC BỔNG', 310, 412, 1130, 40),
                 flat('Loại học bổng:', 560, 460, 800, 34),
                 flat('Học bổng SCG Sharing The Dream - Năm 2026', 330, 505, 1140, 36),
                 flat('Kính gửi: - Ban Giám đốc Nhà Văn hóa Sinh viên TP. Hồ Chí Minh.', 20, 600, 1200, 34)]
        self.assertEqual(len(paragraphs(page(lines))), 4)


class CurledPaperTests(unittest.TestCase):
    """Lines that rise to the right on curled paper: their boxes overlap, the order must still follow the text."""

    BODY = ['- Tham gia Hội trại truyền thống 50 năm - Tự hào Tuổi trẻ Bách khoa do trường Đại học',
            'Bách khoa - Đại học Đà Nẵng tổ chức (đảm nhiệm vai trò Trưởng Ban Trang trí - Dựng cổng',
            'trại, lều trại, tham gia là trại sinh của Liên Chi đoàn Khoa Công nghệ Thông tin).',
            '- Tham gia Workshop Kỹ năng truyền thông trong trường Đại học năm 2024 do trường Đại',
            'học Bách khoa - Đại học Đà Nẵng tổ chức.']

    def lines(self, slope):
        ends = [1300, 1310, 1100, 1300, 700]
        out = [line(text, tilted(30 + k, end, 120 + 44 * k, slope, 30)) for k, (text, end) in enumerate(zip(self.BODY, ends))]
        return [out[1], out[0], out[3], out[2], out[4]]          # the detector's row order is already wrong

    def test_lines_keep_their_order(self):
        for slope in (-0.08, 0.06):
            self.assertEqual(texts(page(self.lines(slope))), self.BODY, slope)

    def test_list_items_are_paragraphs_and_wrapped_lines_are_joined(self):
        self.assertEqual(paragraphs(page(self.lines(-0.08))),
                         [' '.join(self.BODY[:3]), ' '.join(self.BODY[3:])])


class PlainParagraphTests(unittest.TestCase):
    def test_justified_paragraph_with_short_last_line_is_one_paragraph(self):
        lines = [flat('Đây là dòng đầu tiên của một đoạn văn bản dài được căn đều hai bên trang giấy', 140, 300, 1300),
                 flat('dòng thứ hai tiếp tục nội dung của đoạn văn bản và cũng chạm lề phải trang', 100, 345, 1300),
                 flat('dòng cuối ngắn.', 100, 390, 420),
                 flat('Đoạn tiếp theo bắt đầu ở dòng mới sau dòng cuối ngắn của đoạn trước trên trang', 140, 435, 1300),
                 flat('và kết thúc ở đây.', 100, 480, 480)]
        self.assertEqual(len(paragraphs(page(lines))), 2)

    def test_standing_text_in_the_margin_does_not_split_a_paragraph(self):
        lines = [flat('Ban Tổ chức cuộc thi Hùng biện Tiếng Nhật 2026 do Liên Chi đoàn Khoa Công nghệ Thông', 90, 760, 1304),
                 flat('tin tổ chức (đảm nhiệm vai trò Trưởng Ban tổ chức).', 90, 805, 787),
                 line('1.122221', box=[1447, 748, 1485, 885])]           # stamp text standing at the page edge
        self.assertEqual(paragraphs(page(lines)),
                         ['Ban Tổ chức cuộc thi Hùng biện Tiếng Nhật 2026 do Liên Chi đoàn Khoa Công nghệ Thông '
                          'tin tổ chức (đảm nhiệm vai trò Trưởng Ban tổ chức).', '1.122221'])

    def test_body_line_swollen_by_the_curl_is_not_cut_off_as_a_heading(self):
        first = 'Ban Tổ chức cuộc thi Hùng biện Tiếng Nhật 2026 do Liên Chi đoàn Khoa Công nghệ Thông'
        lines = [flat(first, 84, 725, 1304, 57), flat('tin tổ chức (đảm nhiệm vai trò Trưởng Ban tổ chức).', 90, 790, 787, 44)]
        self.assertEqual(len(paragraphs(page(lines))), 1)

    def test_heading_close_above_body_text_is_still_split(self):
        lines = [flat('KẾT QUẢ RÈN LUYỆN', 560, 240, 1000, 56),
                 flat('Năm học 2024 - 2025 sinh viên đạt kết quả rèn luyện xuất sắc trong toàn bộ học kỳ', 100, 305, 1300, 34),
                 flat('và được khen thưởng.', 100, 350, 500, 34)]
        self.assertEqual(paragraphs(page(lines))[0], 'KẾT QUẢ RÈN LUYỆN')

    def test_fragment_beyond_the_right_margin_does_not_split_paragraphs(self):
        body = ['- Ban Tổ chức cuộc thi Hùng biện Tiếng Nhật 2026 do Liên Chi đoàn Khoa Công nghệ Thông',
                'tin tổ chức (đảm nhiệm vai trò Trưởng Ban tổ chức).',
                '- Ban Tổ chức sự kiện Xuân tình nguyện 2026 Gùi xuân gieo bản nhỏ do Liên Chi đoàn',
                'Khoa Công nghệ Thông tin tổ chức (đảm nhiệm vai trò Trưởng Ban Hậu cần).',
                '- Ban Tổ chức sự kiện Giải đấu trò chơi trực tuyến IT ESPORTS 2026 do Liên Chi đoàn',
                'Khoa Công nghệ Thông tin tổ chức (đảm nhiệm vai trò thành viên Ban Ghi hình).']
        ends = [1304, 787, 1272, 1093, 1253, 1139]
        lines = [flat(text, 90, 760 + 46 * k, end, 36) for k, (text, end) in enumerate(zip(body, ends))]
        lines.append(line('CE', box=[1453, 881, 1483, 917]))              # stamp ink past the right margin
        self.assertEqual(paragraphs(page(lines)),
                         [' '.join(body[0:2]), ' '.join(body[2:4]), ' '.join(body[4:6]), 'CE'])

    def test_short_form_lines_are_not_joined_when_the_page_has_a_wider_margin(self):
        rows = ['1. Họ tên: NGUYỄN THÁI NGỌC THẢO', '2. Ngày, tháng, năm sinh: 15/07/2005',
                '3. Nơi sinh: Bệnh viện Đà Nẵng', 'Xã/ Phường/ Đặc khu: Phường Hải Châu',
                'Tỉnh/ Thành phố: Thành phố Đà Nẵng', '4. Dân tộc: Kinh', '5. Địa chỉ thường trú: K62/21 Hoàng Hoa Thám',
                'Xã/ Phường/ Đặc khu: Phường Hải Châu', 'Tỉnh/ Thành phố: Thành phố Đà Nẵng']
        lines = [flat(text, 100 if text[0] in 'XT' else 30, 300 + 48 * k, (100 if text[0] in 'XT' else 30) + 16 * len(text), 34)
                 for k, text in enumerate(rows)]
        lines += [flat('Tôi xin cam đoan những thông tin trên là đúng sự thật và xin chịu trách nhiệm trước', 30, 760, 1300, 34),
                  flat('nhà trường về những thông tin đã khai trong thư đề đạt nguyện vọng học bổng này.', 30, 808, 1250, 34)]
        self.assertEqual(paragraphs(page(lines))[:len(rows)], rows)


if __name__ == '__main__':
    unittest.main()
