"""Translate the sealed final DOCX without changing its scientific objects."""
from pathlib import Path
from copy import deepcopy
from collections import Counter
import hashlib
import json
import re
import shutil
from zipfile import ZipFile
from lxml import etree
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.text.paragraph import Paragraph

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
SOURCE = ROOT / 'competition/paper/full10_final_draft_20261129/Bapmcm26308942.docx'
OUTPUT = HERE / '最终论文_中文审查版_完整.docx'
EXPECTED_SHA = '1f41e06f567d5ec90ba847b6f76bce4b7144e175d08ffabe6766770114e08bb4'
TOKEN = re.compile(r'\[\[M\d+\]\]')

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def paragraph_text(p):
    chunks = []
    k = 0
    for child in p:
        if child.tag in (qn('m:oMath'), qn('m:oMathPara')):
            chunks.append(f'[[M{k}]]')
            k += 1
        elif child.tag != qn('w:pPr'):
            chunks.extend(t.text or '' for t in child.iter(qn('w:t')))
    return ''.join(chunks)

def normalized_math(doc):
    return [etree.tostring(e, method='c14n') for e in doc._element.xpath('.//m:oMath')]

def code_lines(doc):
    return [p.text for p in doc.paragraphs if p.style.style_id == 'SourceCode']

def font_settings(rpr, east='SimSun'):
    font = rpr.find(qn('w:rFonts'))
    if font is None:
        font = OxmlElement('w:rFonts')
        rpr.insert(0, font)
    for attr in list(font.attrib):
        if attr.endswith('Theme'):
            del font.attrib[attr]
    for attr, value in [('ascii', 'Times New Roman'), ('hAnsi', 'Times New Roman'),
                        ('eastAsia', east), ('cs', 'Times New Roman')]:
        font.set(qn('w:' + attr), value)
    lang = rpr.find(qn('w:lang'))
    if lang is None:
        lang = OxmlElement('w:lang')
        rpr.append(lang)
    lang.set(qn('w:val'), 'en-US')
    lang.set(qn('w:eastAsia'), 'zh-CN')

def replace_paragraph(p, translation):
    maths = [deepcopy(e) for e in p if e.tag in (qn('m:oMath'), qn('m:oMathPara'))]
    tokens = TOKEN.findall(translation)
    assert tokens == [f'[[M{k}]]' for k in range(len(maths))]
    assert not p.xpath('.//w:drawing | .//w:fldChar | .//w:instrText')
    oldrun = next((c for c in p if c.tag == qn('w:r') and c.find(qn('w:t')) is not None), None)
    oldrpr = oldrun.find(qn('w:rPr')) if oldrun is not None else None
    rpr = deepcopy(oldrpr) if oldrpr is not None else OxmlElement('w:rPr')
    font_settings(rpr)
    bookmarks = [deepcopy(c) for c in p if c.tag in (qn('w:bookmarkStart'), qn('w:bookmarkEnd'))]
    for c in list(p):
        if c.tag != qn('w:pPr'):
            p.remove(c)
    for b in bookmarks:
        if b.tag == qn('w:bookmarkStart'):
            p.append(b)
    for part in re.split(r'(\[\[M\d+\]\])', translation):
        if TOKEN.fullmatch(part):
            p.append(maths[int(part[3:-2])])
        elif part:
            run = OxmlElement('w:r')
            run.append(deepcopy(rpr))
            text = OxmlElement('w:t')
            text.set(qn('xml:space'), 'preserve')
            text.text = part
            run.append(text)
            p.append(run)
    for b in bookmarks:
        if b.tag == qn('w:bookmarkEnd'):
            p.append(b)

def main():
    if OUTPUT.exists():
        raise FileExistsError('Archive the existing review DOCX before rebuilding; it may contain review annotations.')
    assert sha(SOURCE) == EXPECTED_SHA, 'Source is not the sealed final'
    units = json.loads((HERE / 'evidence/translation_units.json').read_text(encoding='utf8'))
    translated = {}
    for line in (HERE / 'src/translations_zh.txt').read_text(encoding='utf8').splitlines():
        key, value = line.split(' | ', 1)
        assert key not in translated, key
        translated[key] = value
    retained = []
    for u in units:
        if u['id'] not in translated:
            english = u['english']
            assert re.fullmatch(r'(?:A\d+ / )?6[BC]\d+|m³; m³; m³/s|s; s; s; m³', english), u
            translated[u['id']] = english
            retained.append({'id': u['id'], 'text': english, 'reason': 'Original heat identifier or physical unit'})
    assert len(translated) == len(units) == 364
    doc = Document(SOURCE)
    before_math = normalized_math(doc)
    before_code = code_lines(doc)
    paras = doc._element.xpath('.//w:body//w:p')
    changed = []
    numeric_flags = []
    for u in units:
        p = paras[u['paragraph_index']]
        assert paragraph_text(p) == u['english'], u['id']
        zh = translated[u['id']]
        assert TOKEN.findall(zh) == TOKEN.findall(u['english']), u['id']
        replace_paragraph(p, zh)
        assert paragraph_text(p) == zh, u['id']
        # The physical digits must all survive. Spelled English quantities may
        # legitimately become Chinese words or Arabic digits and are reviewed.
        en_nums = Counter(re.findall(r'\d+(?:[.,]\d+)*', TOKEN.sub('', u['english'])))
        zh_nums = Counter(re.findall(r'\d+(?:[.,]\d+)*', TOKEN.sub('', zh)))
        if en_nums != zh_nums:
            numeric_flags.append({'id': u['id'], 'english_only': dict(en_nums - zh_nums),
                                  'chinese_only': dict(zh_nums - en_nums)})
        changed.append({**u, 'chinese': zh})
        if u['id'] == 'U364':
            Paragraph(p, doc._body).paragraph_format.page_break_before = True
        if 'U358' <= u['id'] <= 'U363':
            para = Paragraph(p, doc._body)
            para.alignment = WD_ALIGN_PARAGRAPH.LEFT
            para.paragraph_format.line_spacing = 1.05
            para.paragraph_format.space_after = Pt(4)
    # The source-code style is intentionally untouched. The reading copy uses
    # Chinese body text with the same native equations and original figures.
    for style in doc.styles:
        if style.type == 1 and style.style_id != 'SourceCode':
            font_settings(style.element.get_or_add_rPr())
    normal = doc.styles['Normal']
    normal.paragraph_format.line_spacing = 1.15
    normal.font.size = Pt(11)
    # Set CJK fonts in generated TOC entries as well; Word replaces their text.
    for p in paras:
        style = p.find(qn('w:pPr'))
        ps = style.find(qn('w:pStyle')) if style is not None else None
        if ps is not None and ps.get(qn('w:val'), '').lower().startswith('toc'):
            for run in p.findall(qn('w:r')):
                font_settings(run.get_or_add_rPr())
    doc.core_properties.title = translated['U004'] + '（中文审查译稿）'
    doc.core_properties.subject = '根据封存英文最终稿制作的中文审查译本'
    doc.core_properties.language = 'zh-CN'
    doc.core_properties.author = ''
    doc.core_properties.last_modified_by = ''
    assert before_math == normalized_math(doc), 'Native mathematics changed'
    assert before_code == code_lines(doc) and len(before_code) == 9400
    doc.save(OUTPUT)
    with ZipFile(SOURCE) as a, ZipFile(OUTPUT) as b:
        media = [n for n in a.namelist() if n.startswith('word/media/')]
        assert len(media) == 22
        assert all(a.read(n) == b.read(n) for n in media)
    shutil.copy2(OUTPUT, HERE / 'evidence/chinese_before_word_fields.docx')
    (HERE / 'evidence/translation_alignment.json').write_text(json.dumps(changed, ensure_ascii=False, indent=2), encoding='utf8')
    (HERE / 'qa/translation_build_checks.json').write_text(json.dumps({
        'status': 'PASS', 'source_sha256': sha(SOURCE), 'output': str(OUTPUT),
        'translation_units': len(units), 'retained_technical_labels': retained,
        'math_objects': len(before_math), 'native_math_xml_unchanged_before_word': True,
        'scientific_figures_unchanged': len(media), 'source_lines_exact': len(before_code),
        'numeric_token_review': numeric_flags,
    }, ensure_ascii=False, indent=2), encoding='utf8')
    print(json.dumps({'output': str(OUTPUT), 'units': len(units), 'retained': len(retained),
                      'math': len(before_math), 'source_lines': len(before_code),
                      'numeric_flags': numeric_flags}, ensure_ascii=False))

if __name__ == '__main__':
    main()
