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


if __name__ == '__main__':
    unittest.main()
