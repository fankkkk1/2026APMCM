"""Build and bind the actual final dimensional formulas via the installed skill."""
from pathlib import Path
import ast
import json
import os
import sys
from docx import Document

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]
sys.path.insert(0,'C:/Users/DELL/.codex/skills/math-modeling/tools/docx/scripts')
from equations import markdown_to_docx,verify_conversion

def main():
    paths=json.loads((ROOT/'setup_validation/environment_paths.json').read_text(encoding='utf8'))
    os.environ['PATH']=str(Path(paths['pandoc']).parent)+os.pathsep+os.environ['PATH']
    tree=ast.parse((HERE/'src/paper_content.py').read_text(encoding='utf8'))
    eq=[ast.literal_eval(x.args[0]) for x in ast.walk(tree) if isinstance(x,ast.Call)
        and isinstance(x.func,ast.Attribute) and x.func.attr=='eq']
    assert len(eq)==19
    source=HERE/'evidence/final_equation_bank.md';target=HERE/'evidence/final_equation_bank.docx'
    source.write_text('\n\n'.join('$$\n'+x+'\n$$' for x in eq),encoding='utf8')
    markdown_to_docx(str(source),str(target),timeout=120)
    verify=verify_conversion(target);assert verify['passed'],verify
    assert len(Document(target)._element.xpath('//m:oMath'))==19
    (HERE/'qa/final_equation_conversion.json').write_text(json.dumps(verify,indent=2),encoding='utf8')
    builder=HERE/'src/document_builder.py';s=builder.read_text(encoding='utf8')
    s=s.replace("HERE/'evidence/equation_bank.docx'", "HERE/'evidence/final_equation_bank.docx'")
    # Skill small-subset converter remains suitable for table/inline math.
    builder.write_text(s,encoding='utf8')
    print('19 final native dimensional equations generated; conversion warnings0')

if __name__=='__main__':main()
