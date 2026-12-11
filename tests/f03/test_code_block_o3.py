"""O3 synthetic regressions: prose boundaries without losing code/comments."""
import copy
import io
import unittest
from docx import Document
from scan_service import code_block
from scan_service.export.docx_writer import write_docx
from .test_code_block import para, line

REG=[{'label':'algorithm','bbox':[80,100,950,700]}]
PROSE='Các bước thực hiện được giải thích trong đoạn văn tiếp theo.'


class BoundaryTests(unittest.TestCase):
    def merge(self, elements, regions=REG, mapping=None):
        return code_block.merge(elements,regions,mapping or {e['element_id']:0 for e in elements},1000)

    def test_tail_prose_is_removed_and_single_call_keeps_code_font(self):
        elements=[para('c',[line(200,450,500)],['write(value);']),
                  para('p',[line(100,800,620)],[PROSE])]
        before=copy.deepcopy(elements)
        out=self.merge(elements)
        self.assertEqual(elements,before)
        self.assertTrue(out[0]['style'].get('keep_lines'))
        self.assertFalse(out[1]['style'].get('keep_lines',False))
        page={'page_id':'p','page_index':0,'status':'ready','width_px':1000,'warnings':[],
              'elements':out,'reading_order':[e['element_id'] for e in out]}
        doc=Document(io.BytesIO(write_docx({'pages':[page],'page_order':['p']})))
        self.assertEqual({r.font.name for r in doc.paragraphs[0].runs},{'Courier New'})
        self.assertNotIn('Courier New',{r.font.name for r in doc.paragraphs[1].runs})

    def test_mixed_paragraph_splits_without_changing_line_ids_or_text(self):
        mixed=para('m',[line(100,400,300),line(100,900,380),line(100,400,460)],
                   ['read(value);',PROSE,'write(value);'],'justify')
        out=self.merge([mixed])
        self.assertEqual(len(out),3)
        self.assertEqual([bool(e['style'].get('keep_lines')) for e in out],[True,False,True])
        self.assertEqual([l for e in out for l in e['lines']],mixed['lines'])
        self.assertEqual(len({e['element_id'] for e in out}),3)

    def test_different_algorithm_regions_do_not_merge(self):
        elements=[para('a',[line(100,400,200)],['read(value);']),para('b',[line(100,400,400)],['write(value);'])]
        out=self.merge(elements,REG*2,{'a':0,'b':1})
        self.assertEqual(len(out),2)
        self.assertTrue(all(e['style'].get('keep_lines') for e in out))

    def test_long_comment_and_braces_stay_inside_code(self):
        elements=[para('a',[line(100,400,200)],['read(value);']),
                  para('b',[line(100,990,280)],['// '+PROSE],'justify'),
                  para('c',[line(100,150,360)],['}'])]
        out=self.merge(elements)
        self.assertEqual(len(out),1)
        self.assertEqual([l['text_raw'] for l in out[0]['lines']],['read(value);','// '+PROSE,'}'])

    def test_inline_code_mention_outside_algorithm_is_unchanged(self):
        # O4 now recognizes standalone statements; an inline prose mention stays prose.
        elements=[para('a',[line(100,800,200)],['Please use read(value); after checking the input.'])]
        self.assertEqual(self.merge(elements,[{'label':'text','bbox':[0,0,1000,1000]}]),elements)

    def test_short_prose_with_colon_does_not_become_singleton_code(self):
        e=para('a',[line(100,400,200)],['Các bước tiếp theo:'])
        self.assertEqual(self.merge([e]),[e])

    def test_corrected_mixed_text_is_not_silently_discarded(self):
        e=para('a',[line(100,400,200),line(100,900,300)],['read(value);',PROSE],'justify')
        e['text_corrected']='An existing user correction'
        self.assertEqual(self.merge([e]),[e])

    def test_declaration_with_operator_after_parenthesis_is_not_prose(self):
        e=para('a',[line(100,800,600),line(100,180,660)],
               ['Result compute(int first, int second) - 0;','};'])
        out=self.merge([e])
        self.assertTrue(out[0]['style'].get('keep_lines'))
        self.assertEqual(out[0]['lines'],e['lines'])

    def test_late_short_line_keeps_existing_top_down_order_when_prose_removed(self):
        elements=[para('body',[line(100,1000,0)],['body']),
                  para('a',[line(100,400,200)],['read(value);']),
                  para('p',[line(100,800,620)],[PROSE]),
                  para('brace',[line(100,140,500)],['{'])]
        out=self.merge(elements,mapping={'body':None,'a':0,'p':0,'brace':0})
        self.assertEqual([l['text_raw'] for e in out for l in e['lines']],['body','read(value);','{',PROSE])

    def test_ocr_damaged_quoted_string_is_not_reclassified_as_prose(self):
        text='stream?42 - ?Message with several words in the value:'
        elements=[para('body',[line(100,1000,0)],['body']),
                  para('c',[line(100,800,600),line(100,400,660)],[text,'read(value);'])]
        out=self.merge(elements,mapping={'body':None,'c':0})
        self.assertTrue(out[-1]['style'].get('keep_lines'))
        self.assertEqual([l['text_raw'] for l in out[-1]['lines']],[text,'read(value);'])

    def test_interleaved_paragraphs_fall_back_instead_of_reordering_source_lines(self):
        elements=[para('body',[line(100,1000,0)],['body']),
                  para('a',[line(100,400,200),line(100,800,620)],['read(value);',PROSE]),
                  para('b',[line(100,400,500)],['write(value);'])]
        out=self.merge(elements,mapping={'body':None,'a':0,'b':0})
        self.assertEqual([l['text_raw'] for e in out for l in e['lines']],['body','read(value);','write(value);',PROSE])

    def test_empty_paragraph_is_left_untouched(self):
        e=para('a',[line(100,400,200)],['x'])
        e['lines']=[];e['text_raw']=''
        self.assertEqual(self.merge([e]),[e])

    def test_parenthetical_prose_is_not_a_function_call(self):
        e=para('a',[line(100,800,620)],['The following steps explain the result (see example):'],'justify')
        self.assertEqual(self.merge([e]),[e])

    def test_multiline_comment_continuation_keeps_code_format(self):
        elements=[para('body',[line(100,1000,0)],['body']),
                  para('a',[line(100,400,500)],['/*']),
                  para('b',[line(100,800,620)],[PROSE]),
                  para('c',[line(100,150,680)],['*/'])]
        out=self.merge(elements,mapping={'body':None,'a':0,'b':0,'c':0})
        self.assertEqual(len(out),2)
        self.assertTrue(out[1]['style'].get('keep_lines'))
        self.assertEqual([l['text_raw'] for l in out[1]['lines']],['/*',PROSE,'*/'])

    def test_order_fallback_cannot_join_different_regions(self):
        elements=[para('body',[line(100,1000,0)],['body']),
                  para('a',[line(100,400,200),line(100,800,620)],['read(value);',PROSE]),
                  para('b',[line(100,400,500)],['write(value);'])]
        out=self.merge(elements,REG*2,{'body':None,'a':0,'b':1})
        for block in out:
            ids={l['line_id'].split('-l')[0] for l in block['lines']}
            self.assertFalse('a' in ids and 'b' in ids)
