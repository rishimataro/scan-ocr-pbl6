"""T081: ruled-table detection on synthetic pages (tilt, faint rulings, merged cells, cell assignment)."""
import unittest

import cv2
import numpy as np

from scan_service.adapters.tables import assign_lines, find_tables

W, H = 1200, 1600
XS = [150, 400, 700, 1000]                 # 3 columns
YS = [300, 380, 460, 540, 620]             # 4 rows


def rotate(img, degrees):
    matrix = cv2.getRotationMatrix2D((W / 2, H / 2), degrees, 1.0)
    return cv2.warpAffine(img, matrix, (W, H), borderValue=(255, 255, 255)), matrix


def draw_table(gaps=(), faint=170, degrees=0.0, text=True):
    """gaps: ('v', i, row) removes vertical ruling i inside row; ('h', j, col) removes horizontal ruling j inside col."""
    img = np.full((H, W, 3), 255, np.uint8)
    for i, x in enumerate(XS):
        for r in range(len(YS) - 1):
            if ('v', i, r) not in gaps:
                shade = 40 if i in (0, len(XS) - 1) else faint
                cv2.line(img, (x, YS[r]), (x, YS[r + 1]), (shade,) * 3, 2)
    for j, y in enumerate(YS):
        for c in range(len(XS) - 1):
            if ('h', j, c) not in gaps:
                shade = 40 if j in (0, len(YS) - 1) else faint
                cv2.line(img, (XS[c], y), (XS[c + 1], y), (shade,) * 3, 2)
    boxes = {}
    if text:
        for r in range(len(YS) - 1):
            for c in range(len(XS) - 1):
                x, y = XS[c] + 30, YS[r] + 55
                cv2.putText(img, f'r{r}c{c} 2024', (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (20, 20, 20), 2)
                boxes[(r, c)] = [x, y - 28, x + 190, y + 8]
    cv2.putText(img, 'Ket qua qua trinh ren luyen', (150, 250), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (20, 20, 20), 2)
    img, matrix = rotate(img, degrees)
    moved = {}
    for key, (x0, y0, x1, y1) in boxes.items():
        pts = cv2.transform(np.array([[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]], np.float32), matrix)[0]
        moved[key] = [float(pts[:, 0].min()), float(pts[:, 1].min()), float(pts[:, 0].max()), float(pts[:, 1].max())]
    return img, moved


def slots(table):
    return {(c['row'], c['col']): (c['rowspan'], c['colspan']) for c in table['cells']}


class FindTablesTests(unittest.TestCase):
    def test_plain_grid_with_faint_inner_rulings_and_tilt(self):
        for degrees in (0.0, 1.5, -2.0):
            with self.subTest(degrees=degrees):
                img, _ = draw_table(degrees=degrees)
                tables = find_tables(img)
                self.assertEqual(len(tables), 1)
                table = tables[0]
                self.assertEqual((table['rows'], table['cols']), (4, 3))
                self.assertEqual(len(table['cells']), 12)
                self.assertTrue(all(span == (1, 1) for span in slots(table).values()))
                x0, y0, x1, y1 = table['bbox']
                self.assertLess(abs(x0 - 150), 40)
                self.assertLess(abs(y1 - 620), 40)

    def test_merged_cells_from_rulings_that_stop(self):
        # cell (0,0) spans two columns; cell (1,2) spans two rows
        img, _ = draw_table(gaps={('v', 1, 0), ('h', 2, 2)}, degrees=1.0)
        table = find_tables(img)[0]
        self.assertEqual((table['rows'], table['cols']), (4, 3))
        spans = slots(table)
        self.assertEqual(spans[(0, 0)], (1, 2))
        self.assertEqual(spans[(1, 2)], (2, 1))
        self.assertNotIn((0, 1), spans)
        self.assertNotIn((2, 2), spans)
        self.assertEqual(sum(rs * cs for rs, cs in spans.values()), 12, 'cells cover every grid slot once')
        self.assertEqual(table['status'], 'valid')

    def test_page_without_table(self):
        img = np.full((H, W, 3), 255, np.uint8)
        for k in range(12):
            cv2.putText(img, 'Dong chu thuong khong co bang ' * 2, (80, 200 + 60 * k), cv2.FONT_HERSHEY_SIMPLEX,
                        0.9, (20, 20, 20), 2)
        cv2.line(img, (100, 1000), (1100, 1000), (30, 30, 30), 2)          # a lone rule is not a table
        self.assertEqual(find_tables(img), [])

    def test_cell_bboxes_are_inside_table_bbox(self):
        img, _ = draw_table(degrees=1.5)
        table = find_tables(img)[0]
        x0, y0, x1, y1 = table['bbox']
        for cell in table['cells']:
            a, b, c, d = cell['bbox']
            self.assertTrue(x0 <= a < c <= x1 and y0 <= b < d <= y1, cell)


class AssignLinesTests(unittest.TestCase):
    def test_lines_go_to_their_cell_and_outside_lines_stay_free(self):
        img, boxes = draw_table(gaps={('v', 1, 0)}, degrees=1.5)
        tables = find_tables(img)
        keys = sorted(boxes)
        line_boxes = [boxes[k] for k in keys] + [[150, 225, 700, 260]]     # last one: the caption above the table
        placed = assign_lines(tables, line_boxes)
        self.assertIsNone(placed[-1])
        cells = tables[0]['cells']
        for (r, c), hit in zip(keys, placed):
            self.assertIsNotNone(hit, (r, c))
            table_index, cell_index, straddle = hit
            cell = cells[cell_index]
            self.assertEqual(table_index, 0)
            self.assertTrue(cell['row'] <= r < cell['row'] + cell['rowspan']
                            and cell['col'] <= c < cell['col'] + cell['colspan'], ((r, c), cell))
            self.assertFalse(straddle)

    def test_line_across_a_column_ruling_is_marked(self):
        img, boxes = draw_table()
        tables = find_tables(img)
        wide = [XS[0] + 20, YS[1] + 20, XS[2] - 20, YS[1] + 60]             # spans columns 0 and 1
        (hit,) = assign_lines(tables, [wide])
        self.assertTrue(hit[2])



class AcceptTablesTests(unittest.TestCase):
    """A grid that does not fit its text (curved page, stray strokes) is dropped, not exported as a table."""

    def test_good_table_is_kept(self):
        from scan_service.adapters.tables import accept
        img, boxes = draw_table(degrees=1.0)
        tables = find_tables(img)
        placed = assign_lines(tables, [boxes[k] for k in sorted(boxes)])
        self.assertEqual(accept(tables[0], 0, placed), (True, ''))

    def test_mostly_empty_columns_or_straddling_lines_are_rejected(self):
        from scan_service.adapters.tables import accept
        img, boxes = draw_table(degrees=1.0)
        table = find_tables(img)[0]
        only_first_column = [boxes[(r, 0)] for r in range(4)]
        ok, reason = accept(table, 0, assign_lines([table], only_first_column))
        self.assertFalse(ok)
        self.assertEqual(reason, 'empty_columns')
        wide = [[XS[0] + 20, YS[r] + 20, XS[2] - 20, YS[r] + 60] for r in range(4)]
        ok, reason = accept(table, 0, assign_lines([table], wide + [boxes[(r, 2)] for r in range(4)]))
        self.assertFalse(ok)
        self.assertEqual(reason, 'lines_cross_cells')


class RepairTablesTests(unittest.TestCase):
    def test_merged_cell_with_lines_in_two_rows_is_split(self):
        """A faint row ruling missed by the border test: the text shows two rows, so the cell is split."""
        from scan_service.adapters.tables import split_by_lines
        img, boxes = draw_table(gaps={('h', 2, 0)})                 # column 0: rows 1 and 2 look merged
        table = find_tables(img)[0]
        self.assertEqual(slots(table)[(1, 0)], (2, 1))
        lines = [boxes[k] for k in sorted(boxes)]
        repaired = split_by_lines(table, lines)
        spans = slots(repaired)
        self.assertEqual(spans[(1, 0)], (1, 1))
        self.assertEqual(spans[(2, 0)], (1, 1))
        self.assertEqual(sum(rs * cs for rs, cs in spans.values()), 12)
        placed = assign_lines([repaired], lines)
        self.assertEqual(len({hit[1] for hit in placed}), 12)

    def test_grid_made_mostly_of_merged_cells_is_rejected(self):
        from scan_service.adapters.tables import accept
        img, boxes = draw_table(gaps={('v', i, r) for i in (1, 2) for r in range(3)})     # rows 0-2: one wide cell each
        table = find_tables(img)[0]
        ok, reason = accept(table, 0, assign_lines([table], [boxes[k] for k in sorted(boxes)]))
        self.assertEqual((ok, reason), (False, 'too_many_merges'))


def draw_grade_sheet(sub_pieces=False, overshoot=0, split_row=False):
    """A grade sheet like the real 3031/3032 pages: columns TT | Name | 10 | 4 | Chu, a two-level header
    ("Thang diem" over 10/4/Chu, partial ruling under it) and a full-width "Ket qua" row in the middle.

    sub_pieces: the 10|4 and 4|Chu rulings are drawn as two pieces, the lower one shifted 9 px (a curved page);
    overshoot: the lower piece of 4|Chu runs this many px past the bottom border (a letter stem joined to it);
    split_row: one row ruling is drawn as two pieces 8 px apart in y.
    Returns (image, {name: line box})."""
    img = np.full((H, W, 3), 255, np.uint8)
    xs = [100, 180, 560, 680, 800, 920]
    top, mid, head, bottom = 300, 350, 400, 760
    rows = [400, 470, 540, 600, 680, 760]              # 540-600: the merged "Ket qua" row
    ink = (40, 40, 40)
    for y in (top, head, 470, 540, 600, bottom):
        cv2.line(img, (xs[0], y), (xs[-1], y), ink, 2)
    if split_row:
        cv2.line(img, (xs[0], 680), (xs[2], 680), ink, 2)
        cv2.line(img, (xs[2], 688), (xs[-1], 688), ink, 2)
    else:
        cv2.line(img, (xs[0], 680), (xs[-1], 680), ink, 2)
    cv2.line(img, (xs[2], mid), (xs[-1], mid), ink, 2)  # under "Thang diem" only
    for x in (xs[0], xs[1], xs[2], xs[-1]):
        cv2.line(img, (x, top), (x, 540), ink, 2)
        cv2.line(img, (x, 600), (x, bottom), ink, 2)
    cv2.line(img, (xs[0], 540), (xs[0], 600), ink, 2)
    cv2.line(img, (xs[-1], 540), (xs[-1], 600), ink, 2)
    shift = 9 if sub_pieces else 0
    for k, x in enumerate((xs[3], xs[4])):
        cv2.line(img, (x, mid), (x, 540), ink, 2)
        end = bottom + (overshoot if k == 1 else 0)
        cv2.line(img, (x + shift, 600), (x + shift, end), ink, 2)
    boxes = {}

    def put(name, text, x, y, scale=0.8):
        cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, (20, 20, 20), 2)
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, 2)
        boxes[name] = [x, y - th, x + tw, y + 4]
    put('h_tt', 'TT', xs[0] + 15, 365)
    put('h_name', 'TEN HOC PHAN', xs[1] + 60, 365)
    put('h_scale', 'THANG DIEM', xs[2] + 70, 335, 0.7)
    put('h_10', '10', xs[2] + 40, 385, 0.7)
    put('h_4', '4', xs[3] + 50, 385, 0.7)
    put('h_chu', 'CHU', xs[4] + 30, 385, 0.7)
    for r, (y0, y1) in enumerate(zip(rows[:-1], rows[1:])):
        base = (y0 + y1) // 2 + 12
        if y0 == 540:
            put('result', 'Ket qua: 18 TC, diem TBC 3.47', xs[0] + 20, base)
            continue
        put(f'tt{r}', str(r + 1), xs[0] + 25, base)
        put(f'name{r}', f'Hoc phan so {r + 1}', xs[1] + 20, base)
        put(f'p10_{r}', '8.5', xs[2] + 30, base)
        put(f'p4_{r}', '3.5', xs[3] + 30, base)
        put(f'chu{r}', 'B+', xs[4] + 30, base)
    cv2.putText(img, 'BANG DIEM QUA TRINH HOC TAP', (150, 230), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (20, 20, 20), 2)
    return img, boxes


class HeaderAndSubColumnTests(unittest.TestCase):
    """06/12 field run: 3031/3032 lost the header row and mixed up the 10/4/Chu columns, 3039 got a fifth
    column out of letter stems."""

    def test_header_row_above_the_body_rulings_is_part_of_the_table(self):
        img, boxes = draw_grade_sheet()
        tables = find_tables(img)
        self.assertEqual(len(tables), 1)
        table = tables[0]
        self.assertEqual((table['rows'], table['cols']), (7, 5))
        spans = slots(table)
        self.assertEqual(spans[(0, 0)], (2, 1), 'TT spans both header rows')
        self.assertEqual(spans[(0, 1)], (2, 1))
        self.assertEqual(spans[(0, 2)], (1, 3), '"Thang diem" spans 10/4/Chu')
        self.assertEqual([spans[(1, c)] for c in (2, 3, 4)], [(1, 1)] * 3)
        self.assertEqual(spans[(4, 0)], (1, 5), '"Ket qua" row is one cell')
        self.assertEqual(table['status'], 'valid')
        names = ['h_tt', 'h_name', 'h_scale', 'h_10', 'h_4', 'h_chu']
        placed = assign_lines(tables, [boxes[n] for n in names])
        cells = table['cells']
        got = [(cells[hit[1]]['row'], cells[hit[1]]['col']) if hit else None for hit in placed]
        self.assertEqual(got, [(0, 0), (0, 1), (0, 2), (1, 2), (1, 3), (1, 4)])

    def test_sub_column_rulings_in_shifted_pieces_give_one_column_each(self):
        img, boxes = draw_grade_sheet(sub_pieces=True, overshoot=30, split_row=True)
        table = find_tables(img)[0]
        self.assertEqual((table['rows'], table['cols']), (7, 5))
        spans = slots(table)
        for r in (2, 3, 5, 6):                         # body rows: five single cells each
            self.assertEqual([spans.get((r, c)) for c in range(5)], [(1, 1)] * 5, r)
        self.assertEqual(sum(rs * cs for rs, cs in spans.values()), 35)
        placed = assign_lines([table], [boxes[f'{k}{r}'] for r in (3, 4) for k in ('p10_', 'p4_', 'chu')])
        cols = [table['cells'][hit[1]]['col'] for hit in placed]
        self.assertEqual(cols, [2, 3, 4, 2, 3, 4], 'score, 4-scale and letter grade stay in their own columns')

    def test_letter_stems_lined_up_down_the_page_are_not_a_column(self):
        img, boxes = draw_table()
        x = 520                                        # inside column 1, through the text above and the table
        for y in range(100, 700, 30):
            cv2.line(img, (x, y), (x, y + 18), (20, 20, 20), 2)
        tables = find_tables(img)
        self.assertEqual(len(tables), 1)
        table = tables[0]
        self.assertEqual((table['rows'], table['cols']), (4, 3))
        self.assertTrue(all(span == (1, 1) for span in slots(table).values()))


def curl(img, boxes, sag, bow):
    """A curled page after flattening (3029, 3032, 3034): rows sag by up to `sag` px in the middle, columns
    bow outward by up to `bow` px. Box coordinates move with the page."""
    cx, cy, hw, hh = W / 2, (YS[0] + YS[-1]) / 2, W / 2, (YS[-1] - YS[0]) / 2

    def dy(x, y):
        return sag * (1 - ((x - cx) / hw) ** 2)

    def dx(x, y):
        return bow * (1 - ((y - cy) / hh) ** 2) * ((x - cx) / hw)
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    out = cv2.remap(img, xs - dx(xs, ys), ys - dy(xs, ys), cv2.INTER_LINEAR, borderValue=(255, 255, 255))
    moved = {}
    for key, (x0, y0, x1, y1) in boxes.items():
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        moved[key] = [x0 + dx(mx, my), y0 + dy(mx, my), x1 + dx(mx, my), y1 + dy(mx, my)]
    return out, moved


class CurvedPageTests(unittest.TestCase):
    """06/12 field run: on curled pages straight fits of the rulings cross each other, rows and columns
    swap cells, and 3029 came out as a wrong 5x6 Word table."""

    @staticmethod
    def read(sag, bow):
        img, boxes = curl(*draw_table(degrees=1.0), sag, bow)
        tables = find_tables(img)
        keys = sorted(boxes)
        placed = assign_lines(tables, [boxes[k] for k in keys])
        if not tables:
            return None, 0, placed
        cells = tables[0]['cells']
        right = sum(1 for key, hit in zip(keys, placed)
                    if hit and (cells[hit[1]]['row'], cells[hit[1]]['col']) == key)
        return tables[0], right, placed

    def test_rulings_follow_a_curled_page(self):
        for sag, bow in ((30, 15), (40, 20)):
            with self.subTest(sag=sag, bow=bow):
                table, right, _ = self.read(sag, bow)
                self.assertIsNotNone(table)
                self.assertEqual((table['rows'], table['cols']), (4, 3))
                self.assertTrue(all(span == (1, 1) for span in slots(table).values()))
                self.assertEqual(right, 12, 'every line in its own cell')

    def test_a_grid_that_misses_the_text_is_never_exported(self):
        from scan_service.adapters.tables import accept
        for sag, bow in ((30, 15), (40, 20), (60, 25), (80, 30)):
            with self.subTest(sag=sag, bow=bow):
                table, right, placed = self.read(sag, bow)
                if table is None:
                    continue
                kept, _reason = accept(table, 0, placed)
                good = (table['rows'], table['cols']) == (4, 3) and right == 12
                self.assertTrue(good or not kept, ((table['rows'], table['cols']), right))


if __name__ == '__main__':
    unittest.main()
