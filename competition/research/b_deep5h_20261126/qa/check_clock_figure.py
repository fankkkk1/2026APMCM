"""Independent read-only saved-figure data/export inspection."""
from pathlib import Path
import json,hashlib
import numpy as np
import pandas as pd
import pymupdf as fitz
from PIL import Image
Q=Path(__file__).resolve().parent;S=Q.parent;R=S.parents[2];O=Q/'clock_figure_v1'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
d=json.loads((O/'native_objects.json').read_text(encoding='utf8'))
P=pd.read_csv(S/'figure_inputs/phase2_clock_profiles.csv')
C=pd.read_csv(S/'figure_inputs/phase2_clock_choices.csv').sort_values('heat')
D=pd.read_csv(S/'figure_inputs/phase2_clock_paired.csv');D=D[D.evaluation=='full']
matched=[]
for a in d['axes']:
 for x in a['objects']:
  if x['type']=='image':
   expected=P.groupby(['tau0_s','k_m3']).relative_excess_loss.mean().unstack().to_numpy()*100
   np.testing.assert_allclose(x['cdata'],expected,rtol=1e-12,atol=1e-12);matched.append(dict(type='heatmap',values=24,unit='percent'))
  elif x['type']=='bar':
   np.testing.assert_array_equal(x['ydata'],C.near_optimal_count);assert a['ylim'][0]==0
   matched.append(dict(type='bar',values=10,unit='candidate count'))
  elif x['type']=='scatter':
   g=x['displayname'];e=D[D.gas==g].sort_values('heat')
   np.testing.assert_allclose(x['xdata'],e.delta_rmse,rtol=1e-12,atol=1e-12)
   np.testing.assert_allclose(x['ydata'],np.arange(1,11)+(-.08 if g=='CO2' else .08))
   matched.append(dict(type='scatter',gas=g,values=10,unit='m3/s'))
assert len(matched)==4
files=[S/'src/plot_phase2.m',Q/'inspect_clock_figure.m',Path(__file__)]
files += [S/'figure_inputs'/('phase2_clock_'+n+'.csv') for n in ['profiles','choices','paired']]
files += [S/'figures'/('result_q2_clock_profiles.'+n) for n in ['png','pdf','svg','fig']]
files += [S/'figures/_qa/result_q2_clock_profiles_grayscale.png',O/'native_objects.json']
with fitz.open(S/'figures/result_q2_clock_profiles.pdf') as doc:
 assert len(doc)==1;p=doc[0]
 sizes=sorted(set(float(s['size']) for b in p.get_text('dict')['blocks'] for l in b.get('lines',[]) for s in l['spans']))
 metadata=dict(width_mm=p.rect.width*25.4/72,height_mm=p.rect.height*25.4/72,font_sizes_pt=sizes)
 p.get_pixmap(matrix=fitz.Matrix(150/72,150/72),alpha=False).save(O/'native_pdf150.png')
 assert abs(metadata['width_mm']-160)<.2
with Image.open(S/'figures/result_q2_clock_profiles.png') as im:
 metadata['png_pixels']=list(im.size);metadata['png_dpi']=im.info.get('dpi');assert im.width>=1889
out=dict(status='PASS_DATA_AND_EXPORT_METADATA',matched=matched,export_metadata=metadata,
 bound=[dict(path=str(p.relative_to(R)),sha256=sha(p)) for p in files],
 visual_acceptance='Separate actual image viewing, not implied by this numerical script')
(O/'data_export_checks.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(out,ensure_ascii=False,indent=2))
