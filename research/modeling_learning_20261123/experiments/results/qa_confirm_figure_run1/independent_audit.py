"""Read-only independent learning QA; writes only this fresh evidence directory."""
from pathlib import Path
import csv
import datetime as dt
import difflib
from fractions import Fraction
import hashlib
import json
import math
import statistics
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image
from pypdf import PdfReader
from scipy.stats import t

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
RESULTS = BASE / 'experiments/results'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def close(a, b):
    assert np.allclose(a, b, rtol=1e-11, atol=1e-13), (a, b)


out = {'not_competition_evidence': True, 'status': 'PASS'}
assessment = json.loads((RESULTS/'assessment_boundary_run1/results.json').read_text())
replica = json.loads((RESULTS/'qa_assessment_boundary_run1/results.json').read_text())
assert assessment == replica
close(assessment['pca']['retained_variance_ratio'], float(Fraction(10000,10001)))
# Complete conditional distributions, independently of SVD or fitted regression.
points = assessment['pca']['population_points']
ys = assessment['pca']['target']
population_risk = 0.0
for x1 in [-10,10]:
    targets = [y for x,y in zip(points,ys) if x[0] == x1]
    best = sum(targets)/len(targets)
    population_risk += .5 * sum((y-best)**2 for y in targets)/len(targets)
assert population_risk == 1
assert all(y == 10*x[1] for x,y in zip(points,ys))
for w in [(Fraction(99,100),Fraction(1,200),Fraction(1,200)),
          (Fraction(1,10),Fraction(2,5),Fraction(1,2))]:
    assert sum(w) == 1
    a = [[wi/wj for wj in w] for wi in w]
    assert all(a[i][j]*a[j][k] == a[i][k] for i in range(3) for j in range(3) for k in range(3))
    assert all(sum(a[i][j]*w[j] for j in range(3)) == 3*w[i] for i in range(3))
# Explicit scalar formula for this fixed vector-normalized TOPSIS construction.
wa,wb=.51,.49
before=[wb,wa]
dx=3*wa/math.sqrt(114)
dy=3*wb/math.sqrt(90)
a_minus=7*wb/math.sqrt(90)
b_minus=math.hypot(dx,4*wb/math.sqrt(90))
after=[a_minus/(a_minus+dx),b_minus/(b_minus+dy),0.]
close(before,assessment['topsis']['original_closeness'])
close(after,assessment['topsis']['after_addition_closeness'])
out['assessment']={'replica_identical':True,'population_risk':population_risk,'retained_variance_ratio':float(Fraction(10000,10001)),
                   'topsis_before':before,'topsis_after':after,'largest_illustrative_AHP_ratio':198,
                   'scope':'Finite constructed population; no holdout study or all-implementation TOPSIS claim.'}

v1=BASE/'experiments/snapshots/cluster_coverage_study_v1.py'
current=BASE/'experiments/cluster_coverage_study.py'
assert sha(v1)=='f9efe916a1b3d18209127ec9289891fbc9460f657fe81e73a67dc1fa839c682c'
diff=''.join(difflib.unified_diff(v1.read_text().splitlines(True),current.read_text().splitlines(True)))
(HERE/'source_diff.txt').write_text(diff,encoding='utf-8')
root=RESULTS/'cluster_confirm_run1'
summary=json.loads((root/'results.json').read_text())
assert summary['status']=='completed' and summary['seed']==20261124
assert summary['repetitions_requested_per_case']==12000 and summary['bootstrap_resamples']==1999
assert summary['script_sha256']==sha(current)
assert len(summary['cases'])==9
z=statistics.NormalDist().inv_cdf(.975)
checks=[]
for c in summary['cases']:
    p=root/c['metrics_file']
    assert sha(p)==c['metrics_sha256']
    with np.load(p,allow_pickle=False) as a:
        cover=a['covered']; widths=a['width']; means=a['estimated_mean']; ses=a['standard_errors']
    n=12000
    assert c['completed_repetitions']==n
    assert cover.dtype==np.bool_ and cover.shape==widths.shape==(n,4)
    assert means.shape==(n,) and ses.shape==(n,2)
    assert np.isfinite(widths).all() and np.isfinite(means).all() and np.isfinite(ses).all()
    assert (widths>=0).all() and (ses>=0).all()
    for j,m in enumerate(summary['methods']):
        q=float(cover[:,j].mean()); vals=c['methods'][m]
        close(q,vals['empirical_coverage'])
        close(math.sqrt(q*(1-q)/n),vals['coverage_mcse'])
        center=(q+z*z/(2*n))/(1+z*z/n)
        radius=z*math.sqrt(q*(1-q)/n+z*z/(4*n*n))/(1+z*z/n)
        close([center-radius,center+radius],vals['coverage_wilson_95_interval'])
        close(float(widths[:,j].mean()),vals['mean_width'])
        close(float(widths[:,j].std(ddof=1)/math.sqrt(n)),vals['mean_width_mcse'])
    close(float(means.var(ddof=1)),c['empirical_mean_variance'])
    close(ses.mean(axis=0),[c['mean_row_se'],c['mean_group_se']])
    delta=cover[:,1].astype(float)-cover[:,0].astype(float)
    close(float(delta.mean()),c['paired_cluster_minus_row_coverage']['difference'])
    close(float(delta.std(ddof=1)/math.sqrt(n)),c['paired_cluster_minus_row_coverage']['mcse'])
    g,rho=c['groups'],c['rho']
    variance=(1+19*rho)/(20*g)
    close(variance,c['theoretical_mean_variance'])
    half=t.ppf(.975,g-1)*ses[:,1]
    normal_half=z*math.sqrt(variance)
    assert np.array_equal(np.abs(means)<=half,cover[:,2])
    assert np.array_equal(np.abs(means)<=normal_half,cover[:,3])
    close(2*half,widths[:,2]); close(np.full(n,2*normal_half),widths[:,3])
    with np.load(root/f"{c['case_id']}_first_dataset.npz",allow_pickle=False) as a:
        data=a['data']; intervals=a['intervals']
    assert data.shape==(g,20) and intervals.shape==(4,2)
    close(data.mean(),means[0])
    close([data.std(ddof=1)/math.sqrt(g*20),data.mean(axis=1).std(ddof=1)/math.sqrt(g)],ses[0])
    close(intervals[:,1]-intervals[:,0],widths[0])
    assert np.array_equal((intervals[:,0]<=0)&(0<=intervals[:,1]),cover[0])
    children=np.random.SeedSequence([summary['seed'],g,int(round(rho*10000)),0]).spawn(3)
    rng=np.random.default_rng(children[0])
    actual=math.sqrt(rho)*rng.standard_normal((g,1))+math.sqrt(1-rho)*rng.standard_normal((g,20))
    assert np.array_equal(actual,data)
    for j,values in enumerate([data.ravel(),data.mean(axis=1)]):
        rng=np.random.default_rng(children[j+1])
        idx=rng.integers(0,len(values),size=(1999,len(values)))
        ci=np.quantile(values[idx].mean(axis=1),[.025,.975])
        close(ci,intervals[j])
    checks.append({'case':c['case_id'],'n':n,'all_saved_statistics_match':True,
                   'coverage':cover.mean(axis=0).tolist(),'first_dataset_and_bootstraps_match':True})
out['confirmation']={'cases':checks,'elapsed_seconds':summary['elapsed_seconds'],
                     'scope':'All saved statistics recomputed; t/known-variance intervals reconstructed for every repetition; only first dataset/bootstrap per case regenerated.'}

folder=BASE/'figures/coverage_v2'
source=json.loads((RESULTS/'cluster_main_run1/results.json').read_text())
rows=list(csv.DictReader((folder/'coverage_input.csv').open(newline='',encoding='utf-8')))
assert len(rows)==36
run=json.loads((folder/'plot_run.json').read_text())
assert run['input_rows']==36 and len(run['plotted_rows'])==36
lookup={}
for c in source['cases']:
    for j,m in enumerate(source['methods'],1):
        v=c['methods'][m]
        lookup[(c['groups'],c['rho'],m)]=[v['empirical_coverage'],*v['coverage_wilson_95_interval']]
for r in rows:
    key=(int(r['groups']),float(r['rho']),r['method'])
    assert int(r['repetitions'])==2000
    close([float(r[k]) for k in ['coverage','mc_low','mc_high']],lookup[key])
seen=set()
for g,rho,j,p,lo,hi in run['plotted_rows']:
    key=(int(g),rho,source['methods'][int(j)-1])
    assert key not in seen;seen.add(key)
    close([p,lo,hi],lookup[key])
assert len(seen)==36
im=Image.open(folder/'L001_cluster_coverage.png')
png={'pixels':list(im.size),'dpi':im.info.get('dpi'),'mode':im.mode}
dpi=im.info['dpi'];png['physical_mm']=[im.width/dpi[0]*25.4,im.height/dpi[1]*25.4]
assert min(dpi)>299
preview=Image.open(folder/'L001_final_size_96dpi.png')
preview_meta={'pixels':list(preview.size),'dpi':preview.info.get('dpi')}
svg=ET.parse(folder/'L001_cluster_coverage.svg').getroot()
tags={}
for node in svg.iter():
    k=node.tag.split('}')[-1];tags[k]=tags.get(k,0)+1
assert tags.get('image',0)==0 and tags.get('text',0)==0 and tags.get('path',0)>0
pdf=PdfReader(folder/'L001_cluster_coverage.pdf')
page=pdf.pages[0]
pdf_mm=[float(page.mediabox.width)*25.4/72,float(page.mediabox.height)*25.4/72]
resources=page.get('/Resources',{})
xobjects=resources.get('/XObject',{})
if hasattr(xobjects,'get_object'):xobjects=xobjects.get_object()
pdf_images=sum(1 for obj in xobjects.values() if obj.get_object().get('/Subtype')=='/Image')
assert pdf_images==0
assert max(abs(a-b) for a,b in zip(png['physical_mm'],[180,88]))<.3
assert max(abs(a-b) for a,b in zip(pdf_mm,[180,88]))<.3
record=json.loads((folder/'L001.figure_record.json').read_text(encoding='utf-8'))
assert record['sources'][0]['sha256']==sha(RESULTS/'cluster_main_run1/results.json')
assert record['plotting']['script_sha256']==sha(BASE/'experiments/plot_cluster_coverage.m')
assert record['transformations'][0]['output_sha256']==sha(folder/'coverage_input.csv')
assert record['caption']['text']==(folder/'caption.md').read_text(encoding='utf-8').strip()
old=json.loads((BASE/'figures/coverage_v1/L001.figure_record.json').read_text(encoding='utf-8'))
assert old['iteration_status']=='superseded_for_export_size_mismatch'
assert sha(BASE/'figures/coverage_v1/plot_cluster_coverage.m')==old['plotting']['script_sha256']
out['figure']={'source':'cluster_main_run1: 2000 repetitions, not confirmation','csv_to_record_rows_match':True,
 'png':png,'preview_96dpi':preview_meta,'svg_attributes':svg.attrib,'svg_element_counts':tags,
 'pdf_page_mm':pdf_mm,'pdf_image_xobjects':pdf_images,'record_reviews_at_audit':record['reviews'],
 'record_exports_at_audit':record['exports'],'editable_SVG_text':False,'v1_source_snapshot_matches':True}
paths=[BASE/'评价与降维方法学习.md',BASE/'experiments/assessment_boundary_checks.py',RESULTS/'qa_assessment_boundary_run1/results.json',
 current,v1,BASE/'experiments/覆盖率独立确认设计.md',root/'results.json',BASE/'experiments/plot_cluster_coverage.m',
 folder/'coverage_input.csv',folder/'L001_cluster_coverage.png',folder/'L001_cluster_coverage.svg',folder/'L001_cluster_coverage.pdf',folder/'L001_cluster_coverage.fig',folder/'L001.figure_record.json',folder/'caption.md']
out['sha256']={str(p.relative_to(BASE)):sha(p) for p in paths}
output=HERE/'audit.json'
if output.exists():raise FileExistsError(output)
output.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(out,ensure_ascii=False))
