"""T108: outside paragraph spacing from geometry; all fixtures below are synthetic."""
import copy
import importlib
import importlib.util
import io
import unittest

from docx import Document
from scan_service.export.docx_writer import write_docx
from scan_service.ir_builder import build_page
from .test_ir_builder import page


def element(key, ys, left=100, right=900, kind='paragraph', col=None, style=None):
    lines = [{'line_id': f'{key}-l{i}', 'bbox': [left, y, right, y+20],
              'text_raw': f'synthetic {key} line {i}', 'confidence': None} for i,y in enumerate(ys)]
    return {'element_id': key, 'kind': kind, 'bbox': [left,min(ys),right,max(ys)+20],
            'text_raw': ' '.join(l['text_raw'] for l in lines), 'text_corrected': None,
            'confidence': None, 'lines': lines, 'style': style or {},
            **({'attributes': {'col_id':col}} if col else {})}


class SpacingTests(unittest.TestCase):
    def apply(self, elements, **kw):
        self.assertIsNotNone(importlib.util.find_spec('scan_service.paragraph_spacing'), 'T108 spacing pass missing')
        return importlib.import_module('scan_service.paragraph_spacing').apply(elements, **kw)

    def body(self):
        return element('body', [100,130,160,190])

    def test_extra_gap_scaled_to_word_points_and_input_kept(self):
        source=[self.body(),element('next',[240],style={'alignment':'right'})]
        before=copy.deepcopy(source)
        result=self.apply(source)
        self.assertEqual(source,before)
        self.assertAlmostEqual(result[1]['style']['spacing_before_pt'],11.3,delta=0.05)
        self.assertEqual(result[0]['style']['spacing_after_pt'],0)
        self.assertEqual(result[1]['style']['alignment'],'right')

    def test_ordinary_gap_explicitly_has_zero_extra(self):
        result=self.apply([self.body(),element('next',[220])])
        self.assertEqual(result[1]['style']['spacing_before_pt'],0)

    def test_missing_baseline_leaves_styles_alone(self):
        source=[element('a',[100]),element('b',[200])]
        self.assertEqual(self.apply(source),source)
        self.assertEqual(self.apply([]),[])

    def test_missing_boxes_are_not_inferred(self):
        bad=element('bad',[300]);bad['lines'][0].pop('bbox')
        result=self.apply([self.body(),bad])
        self.assertNotIn('spacing_before_pt',result[1]['style'])

    def test_parallel_blocks_are_not_connected(self):
        source=[self.body(),element('side',[220],950,1250)]
        result=self.apply(source)
        self.assertNotIn('spacing_before_pt',result[1]['style'])

    def test_intervening_parallel_block_makes_boundary_uncertain(self):
        source=[self.body(),element('next',[240]),element('side',[220],950,1250)]
        result=self.apply(source)
        self.assertNotIn('spacing_before_pt',result[1]['style'])

    def test_non_text_boundaries_are_barriers(self):
        for kind in ('table','figure','header','footer','page_number'):
            with self.subTest(kind=kind):
                blocker=element('block',[220],kind=kind)
                result=self.apply([self.body(),blocker,element('next',[260])])
                self.assertNotIn('spacing_before_pt',result[2]['style'])
                self.assertNotIn('spacing_after_pt',result[0]['style'])

    def test_column_change_is_not_a_vertical_gap(self):
        a=element('a',[100,130,160,190],100,450,col='c1')
        b=element('b',[240],100,450,col='c1')
        c=element('c',[100,130,160,190],550,900,col='c2')
        result=self.apply([a,b,c])
        self.assertAlmostEqual(result[1]['style']['spacing_before_pt'],11.9,delta=0.05)
        self.assertNotIn('spacing_before_pt',result[2]['style'])

    def test_untagged_table_or_figure_in_column_blocks_a_geometric_gap(self):
        for kind in ('table', 'figure'):
            with self.subTest(kind=kind):
                a=element('a',[100,130,160,190],100,450,col='c1')
                b=element('b',[260],100,450,col='c1')
                blocker=element('block',[225],100,450,kind=kind)
                result=self.apply([a,b,blocker])
                self.assertNotIn('spacing_before_pt',result[1]['style'])

    def test_axes_remove_false_overlap_of_sloping_boxes(self):
        source=[self.body(),element('next',[240])]
        geometry={}
        for e in source:
            for line in e['lines']:
                b=line['bbox'];y=b[1]
                geometry[tuple(b)]={'axis':[100,y-30,900,y+50],'height':20}
        result=self.apply(source,geometry=geometry)
        self.assertAlmostEqual(result[1]['style']['spacing_before_pt'],11.3,delta=0.05)

    def test_obstacle_between_sloping_axes_is_not_hidden_by_box_centres(self):
        a=element('a',[0,30,60,90]);geometry={}
        for line in a['lines']:
            y=line['bbox'][1]
            line['bbox']=[100,y,900,y+340]
            geometry[tuple(line['bbox'])]={'axis':[100,y+10,900,y+330],'height':20}
        a['bbox']=[100,0,900,430]
        b=element('b',[250],100,450)
        blocker=element('table',[210],100,450,kind='table')
        result=self.apply([a,b,blocker],geometry=geometry)
        self.assertNotIn('spacing_before_pt',result[1]['style'])

    def test_code_lines_do_not_supply_the_ordinary_gap(self):
        source=[element('code',[100,130,160,190],style={'keep_lines':True}),element('next',[240])]
        self.assertEqual(self.apply(source),source)

    def test_only_outside_of_code_gets_spacing(self):
        code=element('code',[240,270],200,450,style={'keep_lines':True,'font_family':'Courier New'})
        result=self.apply([self.body(),code])
        self.assertAlmostEqual(result[1]['style']['spacing_before_pt'],11.3,delta=0.05)
        self.assertTrue(result[1]['style']['keep_lines'])
        self.assertFalse(any('style' in line for line in result[1]['lines']))


class ExportTests(unittest.TestCase):
    def document(self, elements):
        p={'page_id':'p','page_index':0,'status':'ready','width_px':1000,'warnings':[],
           'elements':elements,'reading_order':[e['element_id'] for e in elements]}
        return Document(io.BytesIO(write_docx({'pages':[p],'page_order':['p']})))

    def test_zero_overrides_normal_after_and_heading_before(self):
        doc=self.document([element('a',[100],style={'spacing_after_pt':0}),
                           element('b',[200],kind='heading',style={'heading_level':1,'spacing_before_pt':0})])
        self.assertIsNotNone(doc.paragraphs[0].paragraph_format.space_after)
        self.assertEqual(doc.paragraphs[0].paragraph_format.space_after.pt,0)
        self.assertIsNotNone(doc.paragraphs[1].paragraph_format.space_before)
        self.assertEqual(doc.paragraphs[1].paragraph_format.space_before.pt,0)

    def test_positive_spacing_is_written(self):
        doc=self.document([element('a',[100],style={'spacing_before_pt':11.5,'spacing_after_pt':2})])
        self.assertIsNotNone(doc.paragraphs[0].paragraph_format.space_before)
        self.assertEqual(doc.paragraphs[0].paragraph_format.space_before.pt,11.5)
        self.assertEqual(doc.paragraphs[0].paragraph_format.space_after.pt,2)

    def test_absent_spacing_keeps_template_defaults(self):
        doc=self.document([element('a',[100])])
        self.assertIsNone(doc.paragraphs[0].paragraph_format.space_after)
        self.assertEqual(doc.styles['Normal'].paragraph_format.space_after.pt,6)

    def test_pipeline_assigns_spacing_after_code_merge(self):
        lines=[{'bbox':[100,y,900,y+20],'text':f'Synthetic prose line {i}', 'confidence':1}
               for i,y in enumerate((100,130,160,190))]
        lines += [{'bbox':[200,y,450,y+20],'text':f'function_{i}();','confidence':1}
                  for i,y in enumerate((280,310))]
        result=page(lines=lines)
        result['regions']=[{'label':'text','bbox':[95,95,905,215]},
                           {'label':'algorithm','bbox':[190,270,460,340]}]
        built=build_page(result)
        code=[e for e in built['elements'] if (e.get('style') or {}).get('keep_lines')]
        self.assertEqual(len(code),1)
        self.assertIn('spacing_before_pt',code[0]['style'])
        self.assertGreater(code[0]['style']['spacing_before_pt'],0)
        self.assertEqual(len(code[0]['lines']),2)
