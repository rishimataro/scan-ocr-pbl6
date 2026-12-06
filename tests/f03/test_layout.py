"""T084: headings, two-column bands and figures from line geometry and the page image (no layout model)."""
import unittest

import cv2
import numpy as np

from scan_service.adapters.layout import find_columns, find_figures, heading_level, text_height

W, H = 1200, 1700


def line(x0, y0, x1, h=30, text='Dòng chữ thân bài bình thường của trang'):
    return {'bbox': [x0, y0, x1, y0 + h], 'height': float(h), 'text': text}


class TextHeightTests(unittest.TestCase):
    def test_tilted_polygon_gives_stroke_height_not_box_height(self):
        rect = ((600.0, 400.0), (800.0, 30.0), 6.0)              # 800 x 30 text line tilted 6 degrees
        poly = cv2.boxPoints(rect).tolist()
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        self.assertGreater(max(ys) - min(ys), 100)               # the bbox is inflated by the tilt
        self.assertAlmostEqual(text_height(poly, [min(xs), min(ys), max(xs), max(ys)]), 30.0, delta=1.0)

    def test_curved_polygon_gives_band_thickness(self):
        xs = np.linspace(0, 900, 31)
        top = [(x, 300 + 60 * np.sin(x / 900 * np.pi)) for x in xs]            # a line bent by 60 px
        poly = top + [(x, y + 30) for x, y in reversed(top)]
        ys = [p[1] for p in poly]
        self.assertGreater(max(ys) - min(ys), 80)
        self.assertAlmostEqual(text_height(poly, [0, min(ys), 900, max(ys)]), 30.0, delta=2.0)

    def test_without_polygon_the_box_height_is_used(self):
        self.assertEqual(text_height(None, [0, 10, 100, 42]), 32.0)


class HeadingTests(unittest.TestCase):
    def test_levels_from_height_ratio(self):
        body = 30.0
        self.assertEqual(heading_level([line(300, 100, 900, 52, 'THƯ ĐỀ ĐẠT NGUYỆN VỌNG HỌC BỔNG')], body), 1)
        self.assertEqual(heading_level([line(300, 100, 900, 41, 'Kết quả rèn luyện')], body), 2)
        self.assertIsNone(heading_level([line(100, 100, 1100, 33)], body))

    def test_with_page_width_a_heading_is_centred_or_capitals(self):
        body = 30.0
        self.assertEqual(heading_level([line(380, 100, 820, 41, 'Kết quả rèn luyện')], body, W), 2)       # centred
        self.assertEqual(heading_level([line(60, 100, 600, 41, '1. THÔNG TIN CÁ NHÂN')], body, W), 2)     # capitals
        self.assertIsNone(heading_level([line(500, 100, 900, 41, 'Thành phố Đà Nẵng')], body, W))         # a value

    def test_a_swollen_box_that_overlaps_its_neighbours_is_not_a_heading(self):
        body = 30.0
        swollen = line(300, 100, 900, 60, 'KÍNH GỬI BAN GIÁM ĐỐC')
        below = line(300, 140, 900, 30)
        self.assertIsNone(heading_level([swollen], body, W, [swollen, below]))
        clear = line(300, 100, 900, 50, 'KÍNH GỬI BAN GIÁM ĐỐC')
        self.assertEqual(heading_level([clear], body, W, [clear, line(300, 170, 900, 30)]), 1)

    def test_long_blocks_and_numbers_are_not_headings(self):
        body = 30.0
        tall_paragraph = [line(100, 100 + 50 * k, 1100, 45) for k in range(5)]
        self.assertIsNone(heading_level(tall_paragraph, body))
        self.assertIsNone(heading_level([line(100, 100, 300, 50, '2510 03 1 05523')], body))
        self.assertIsNone(heading_level([line(100, 100, 300, 50, 'ab')], body), 'too short to be a heading')


class ColumnTests(unittest.TestCase):
    def test_two_column_band_is_found(self):
        lines = [line(100, 100, 1100, 40, 'TIÊU ĐỀ TOÀN TRANG')]
        for k in range(10):
            lines.append(line(100, 200 + 45 * k, 560))
            lines.append(line(640, 200 + 45 * k, 1100))
        lines.append(line(100, 700, 1100))                          # full-width line under the band
        band = find_columns(lines, W)
        self.assertIsNotNone(band)
        self.assertEqual(len(band['columns']), 2)
        self.assertTrue(560 <= band['gutter'] <= 640)
        self.assertLessEqual(band['y0'], 200)
        self.assertGreaterEqual(band['y1'], 200 + 45 * 9 + 30)
        self.assertLess(band['y1'], 700)

    def test_administrative_header_and_single_column_are_not_columns(self):
        header = [line(80, 40, 500, 30, 'ĐẠI HỌC ĐÀ NẴNG'), line(620, 40, 1150, 30, 'CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM'),
                  line(80, 80, 500, 30, 'TRƯỜNG ĐẠI HỌC BÁCH KHOA'), line(620, 80, 1150, 30, 'Độc lập - Tự do - Hạnh phúc')]
        body = [line(100, 200 + 45 * k, 1100) for k in range(20)]
        self.assertIsNone(find_columns(header + body, W))
        self.assertIsNone(find_columns(body, W))

    def test_label_value_rows_are_not_columns(self):
        """'Họ và tên:    NGUYỄN ...' rows: short labels left, values right, same rows -> a form, not columns."""
        rows = []
        for k in range(8):
            rows.append(line(150, 200 + 45 * k, 380, 30, 'Họ và tên:'))
            rows.append(line(520, 200 + 45 * k, 900, 30, 'NGUYỄN VĂN A'))
        self.assertIsNone(find_columns(rows, W))


def page_with_photo(stamp=True, shade=False):
    img = np.full((H, W, 3), 245, np.uint8)
    if shade:                                  # uneven light: the right third of the sheet is in shadow
        img[:, 800:] = np.linspace(245, 150, W - 800)[None, :, None].astype(np.uint8)
    for k in range(14):
        cv2.putText(img, 'Dong chu van ban thuong', (420, 200 + 60 * k), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (30, 30, 30), 2)
    y, x = np.mgrid[0:360, 0:280]
    photo = np.stack([(60 + y // 3) % 256, (90 + x // 3) % 256, 120 + (x + y) % 80], -1).astype(np.uint8)
    cv2.circle(photo, (140, 140), 70, (40, 40, 40), -1)
    img[300:660, 80:360] = photo
    if stamp:
        cv2.circle(img, (900, 1300), 110, (40, 40, 220), 6)
    lines = [[420, 175 + 60 * k, 860, 210 + 60 * k] for k in range(14)]
    return img, lines


class FigureTests(unittest.TestCase):
    def test_photo_is_a_figure_stamp_ring_and_text_are_not(self):
        img, lines = page_with_photo()
        figures = find_figures(img, lines, [])
        self.assertEqual(len(figures), 1)
        x0, y0, x1, y1 = figures[0]
        self.assertLess(abs(x0 - 80), 25)
        self.assertLess(abs(y1 - 660), 25)

    def test_text_only_page_has_no_figure(self):
        img, lines = page_with_photo(stamp=False)
        img[300:660, 80:360] = 245
        self.assertEqual(find_figures(img, lines, []), [])

    def test_shadow_on_the_paper_is_not_a_figure(self):
        img, lines = page_with_photo(stamp=False, shade=True)
        figures = find_figures(img, lines, [])
        self.assertEqual(len(figures), 1)
        self.assertLess(figures[0][2], 420)

    def test_dark_corner_strip_is_not_a_figure(self):
        img, lines = page_with_photo(stamp=False)
        img[300:660, 80:360] = 245
        y, x = np.mgrid[0:500, 0:300]
        img[H - 500:, W - 300:] = np.clip(60 + (x + y) // 4 + (x * 7 % 23), 0, 255)[..., None].astype(np.uint8)
        self.assertEqual(find_figures(img, lines, []), [])

    def test_tables_are_excluded(self):
        img, lines = page_with_photo(stamp=False)
        self.assertEqual(find_figures(img, lines, [[60, 280, 380, 680]]), [])


if __name__ == '__main__':
    unittest.main()
