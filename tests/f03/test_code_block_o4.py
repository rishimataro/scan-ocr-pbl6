"""Synthetic O4: syntax plus local geometry, preserving paragraph boundaries."""
import copy
import io
import unittest

from docx import Document
from scan_service import code_block
from scan_service.export.docx_writer import write_docx
from .test_code_block import para, line


class OutsideTests(unittest.TestCase):
    def merge(self, elements, regions=None, mapping=None):
        return code_block.merge(elements, regions or [], mapping or {}, 1200)

    def sample(self):
        return [para('intro',[line(100,900,100)],['The following example defines a new object.']),
                para('declaration',[line(100,300,250)],['class Sample']),
                para('members',[line(180,600,310),line(180,650,370)],['// Data members','// Member functions']),
                para('mixed',[line(180,650,430),line(100,900,490)],['// Method definitions','This paragraph explains the result of the example.'])]

    def test_group_crosses_text_regions_without_merging_paragraphs(self):
        es=self.sample();regions=[{'label':'text','bbox':[0,0,1000,1200]}]*3
        out=self.merge(es,regions,{'intro':0,'declaration':0,'members':1,'mixed':2})
        self.assertEqual([bool((e.get('style') or {}).get('keep_lines')) for e in out],[False,True,True,True,False])
        self.assertEqual([l for e in out for l in e['lines']],[l for e in es for l in e['lines']])
        self.assertEqual(len(out),5)

    def test_no_layout_regions_still_recognizes_code_and_does_not_mutate(self):
        es=self.sample();before=copy.deepcopy(es)
        out=self.merge(es)
        self.assertTrue(out[1]['style'].get('keep_lines'))
        self.assertEqual(es,before)
        self.assertGreater(out[2]['style'].get('indent_pt',0),0)

    def test_standalone_call_is_code_but_inline_mention_is_prose(self):
        es=[para('p',[line(100,900,100)],['Please call save(value); after checking all the inputs.']),
            para('call',[line(150,450,200)],['stream.flush():'])]
        out=self.merge(es)
        self.assertFalse(out[0]['style'].get('keep_lines',False))
        self.assertTrue(out[1]['style'].get('keep_lines'))

    def test_standalone_function_declaration_keeps_ocr_characters(self):
        es=[para('a',[line(100,700,200)],['virtual void paint(int x, int y) -- 0:'])]
        out=self.merge(es)
        self.assertTrue(out[0]['style'].get('keep_lines'))
        self.assertEqual(out[0]['lines'],es[0]['lines'])

    def test_comments_and_punctuation_cannot_seed_a_group(self):
        for text in ('// A note to the reader','I/ A list item','{','1','* List item','y = x + 1','class Discussion of this chapter'):
            with self.subTest(text=text):
                es=[para('a',[line(100,500,200)],[text])]
                self.assertEqual(self.merge(es),es)

    def test_prose_with_parenthetical_or_function_name_is_unchanged(self):
        for text in ('The result follows (see example):','Use save(value);','A mathematical expression f(x) = x + 1;', '1. Check read(value);'):
            with self.subTest(text=text):
                es=[para('a',[line(100,800,200)],[text])]
                self.assertEqual(self.merge(es),es)

    def test_wrapped_inline_call_in_a_prose_paragraph_is_not_standalone(self):
        es=[para('p',[line(100,800,100),line(100,400,160)],
                 ['The next step is to call','save(value);'],'justify')]
        self.assertEqual(self.merge(es),es)

    def test_short_prose_or_letter_does_not_follow_a_standalone_statement(self):
        for text in ('and','the','A'):
            with self.subTest(text=text):
                es=[para('p',[line(100,300,100)],[text]),
                    para('call',[line(100,400,160)],['save(value);']),
                    para('tail',[line(100,300,220)],[text])]
                out=self.merge(es)
                self.assertEqual(out[0],es[0])
                self.assertTrue(out[1]['style'].get('keep_lines'))
                self.assertEqual(out[2],es[2])

    def test_column_change_and_nonparagraph_are_barriers(self):
        for kind in ('heading','table','figure'):
            es=self.sample()[1:3];es[1]['kind']=kind
            self.assertEqual(self.merge(es),es)
        es=self.sample()[1:3]
        es[0]['attributes']={'col_id':'c1'};es[1]['attributes']={'col_id':'c2'}
        self.assertEqual(self.merge(es),es)

    def test_corrected_and_intervening_prose_are_not_absorbed(self):
        es=self.sample();es[2]['text_corrected']='Existing user correction'
        self.assertEqual(self.merge(es),es)

    def test_far_or_backward_lines_do_not_complete_a_class_group(self):
        for y in (100,900):
            es=[para('c',[line(100,400,300)],['class Sample']),para('x',[line(180,500,y)],['// Member declarations'])]
            self.assertEqual(self.merge(es),es)

    def test_word_uses_code_font_line_breaks_and_shared_indent(self):
        out=self.merge(self.sample())
        page={'page_id':'p','page_index':0,'status':'ready','width_px':1000,'warnings':[],
              'elements':out,'reading_order':[e['element_id'] for e in out]}
        doc=Document(io.BytesIO(write_docx({'pages':[page],'page_order':['p']})))
        self.assertEqual([p.text for p in doc.paragraphs],['The following example defines a new object.','class Sample','// Data members\n// Member functions','// Method definitions','This paragraph explains the result of the example.'])
        self.assertEqual({r.font.name for r in doc.paragraphs[2].runs},{'Courier New'})
        first_indent=doc.paragraphs[1].paragraph_format.left_indent
        self.assertGreater(doc.paragraphs[2].paragraph_format.left_indent.pt,first_indent.pt if first_indent else 0)
        self.assertNotIn('Courier New',{r.font.name for r in doc.paragraphs[-1].runs})
