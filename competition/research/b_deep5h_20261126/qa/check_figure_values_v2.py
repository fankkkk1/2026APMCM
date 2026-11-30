"""Match every plotted native data series to independent saved/raw calculations."""
from pathlib import Path
import json,hashlib
import numpy as np
import pandas as pd
from scipy.io import loadmat

QA=Path(__file__).resolve().parent;S=QA.parent;ROOT=S.parents[2];O=QA/'figure_component_v2';F=S/'figure_inputs'
figs={r['file'][:-4]:r for r in json.loads((O/'native_objects.json').read_text(encoding='utf8'))}
used=[];checks=[]
def read(n):return pd.read_csv(F/n,float_precision='round_trip')
def axes(n):return sorted(figs[n]['axes'],key=lambda a:(-a['position'][1],a['position'][0]))
def objs(a,t):return[o for o in a['objects'] if o['type']==t]
def close(a,b):
 a=np.asarray(a,dtype=float).ravel();b=np.asarray(b,dtype=float).ravel()
 return a.shape==b.shape and np.allclose(a,b,rtol=1e-10,atol=1e-9,equal_nan=True)
def match(a,typ,x,y):
 candidate=[o for o in objs(a,typ) if id(o)not in used and close(o['xdata'],x) and close(o['ydata'],y)]
 assert len(candidate)==1,(a['title'],typ,np.asarray(x).shape,np.asarray(y).shape,len(candidate))
 used.append(id(candidate[0]));return candidate[0]
def done(name,expected):
 actual=sum(o['type']in['line','scatter','image','stem','patch'] for a in figs[name]['axes'] for o in a['objects'])
 assert actual==expected,(name,actual,expected)
 checks.append(dict(figure=name,native_data_objects=actual,status='PASS'))

# Independently regenerate saved raw-spectrum profile inputs from original heats.
index=json.loads((ROOT/'competition/data/derived/B_2026_updated_20261126/index.json').read_text(encoding='utf8'));heats=[]
for rec in index:
 with np.load(ROOT/rec['path']) as z:h={k:z[k].copy() for k in ['intensity','wavelength_nm','time_s']}
 h.update(heat=rec['heat']);heats.append(h)
mat=loadmat(F/'phase1_raw_spectra.mat',squeeze_me=True);h=heats[2];x=h['intensity'];w=h['wavelength_nm'];bright=x.mean(1)
ratios=np.zeros(len(bright))
for i in range(20,len(bright)-20):ratios[i]=bright[i]/max(np.median(bright[i-4:i+5]),1)
i=int(ratios.argmax());assert mat['flare_absolute_time_s']==h['time_s'][i]
np.testing.assert_allclose(mat['flare_event'],x[i],rtol=0,atol=0)
np.testing.assert_allclose(mat['flare_reference'],np.median(x[i-4:i+5],axis=0),rtol=0,atol=0)
sel=np.abs(h['time_s']-h['time_s'][i])<=10
for label,lo,hi in [('uv',350,400),('nir',850,1000)]:
 signal=x[:,(w>=lo)&(w<=hi)].mean(1);expected=signal[sel]/np.median(signal[sel])
 np.testing.assert_allclose(mat['flare_'+label],expected,rtol=1e-6,atol=1e-7)
profile_counts=[]
for band,lo,hi in [('na',570,610),('k',750,785)]:
 grid=np.linspace(lo,hi,701);profiles=[]
 for hh in heats:
  take=(hh['wavelength_nm']>=lo)&(hh['wavelength_nm']<=hi);raw=hh['intensity'];good=~np.any(raw[:,take]==65535,axis=1)
  med=np.median(raw[good][:,take],axis=0);med=med/max(med.max(),1)
  profiles.append(np.interp(grid,hh['wavelength_nm'][take],med));profile_counts.append(dict(heat=hh['heat'],band=band,kept_frames=int(good.sum()),excluded_capped_frames=int((~good).sum())))
 profiles=np.column_stack(profiles)
 np.testing.assert_allclose(mat[band+'_w'],grid,rtol=0,atol=0)
 np.testing.assert_allclose(mat[band+'_profiles'],profiles,rtol=1e-10,atol=1e-12)
 np.testing.assert_allclose(mat[band+'_B'],np.median(profiles[:,:4],axis=1),rtol=1e-10,atol=1e-12)
 np.testing.assert_allclose(mat[band+'_C'],np.median(profiles[:,4:],axis=1),rtol=1e-10,atol=1e-12)
counts=read('peak_profile_counts.csv').drop(columns='normalization').sort_values(['heat','band']).reset_index(drop=True)
pd.testing.assert_frame_equal(counts,pd.DataFrame(profile_counts).sort_values(['heat','band']).reset_index(drop=True),check_dtype=False)
name='raw_q1_coherent_change';a,b=axes(name)
match(a,'line',mat['flare_w'],mat['flare_reference']);match(a,'line',mat['flare_w'],mat['flare_event'])
match(b,'line',mat['flare_relative_t'],mat['flare_uv']);match(b,'line',mat['flare_relative_t'],mat['flare_nir']);done(name,4)
name='raw_q3_band_boundaries'
for a,band in zip(axes(name),['na','k']):
 match(a,'line',mat[band+'_w'],mat[band+'_B']);match(a,'line',mat[band+'_w'],mat[band+'_C'])
done(name,4)

name='result_q1_gap_scale';df=read('gap_errors.csv');df=df[df.scoring=='all']
for a,dim,sizes in zip(axes(name),['time','wavelength'],[[1,3,11],[3,9,25]]):
 for mi,method in enumerate(['linear','PCHIP']):
  for k,size in enumerate(sizes,1):
   z=df[(df.axis==dim)&(df['size']==size)&(df.method==method)];assert len(z)==10;v=z.relative_l2.to_numpy();pos=k+(mi-.5)*.18
   match(a,'scatter',pos+np.linspace(-.035,.035,10),v);match(a,'line',pos,np.mean(v))
done(name,24)

name='raw_q2_tail_events';df=read('tail_windows.csv')
for row in range(3):
 for j,(heat,cut) in enumerate([('6C02057',376),('6C02059',717.5)]):
  a=axes(name)[row*2+j];z=df[df.heat==heat];t=z.time_s.to_numpy()-cut
  if row==0:
   match(a,'line',t,z.co2_m3_s);match(a,'line',t,z.co_m3_s)
  elif row==1:match(a,'stem',t,z.counter_increment_m3)
  else:match(a,'line',t,z.brightness/np.median(z.brightness[(t>=-10)&(t<0)]))
done(name,8)

name='process_q2_regularization';Q=read('oxygen_parameter_curves.csv');Q=Q[Q.variant=='raw'];ref=read('frozen_continuous_signals.csv')
for a,heat in zip(axes(name),['6C02057','6C02058']):
 z=Q[Q.heat==heat];lo=z.groupby('time_s').q_fit.min();hi=z.groupby('time_s').q_fit.max();t=lo.index.to_numpy();zz=ref[ref.heat==heat]
 match(a,'patch',np.r_[t,t[::-1]],np.r_[lo.to_numpy(),hi.to_numpy()[::-1]])
 match(a,'line',zz.time_s,zz.q_m3_s)
done(name,4)

name='process_q3_residual_change';df=read('residual_pairwise.csv')
for a,gas in zip(axes(name),['CO2','CO']):
 z=df[df.gas==gas].sort_values('heat');assert len(z)==10
 match(a,'scatter',z.delta_rmse,np.arange(1,11))
done(name,2)

name='result_q3_information_blocks';df=read('ablation_macro.csv');df=df[(df.protocol=='full_H0')&(df.evaluation=='full')]
models=['oxygen','process2','contrasts6','brightness4','shape82','optical93','fusion95','fusion_brightness6']
for j,gas in enumerate(['CO2','CO']):
 zz=df[df.gas==gas].set_index('model');v=np.array([zz.loc[m,'rmse']/zz.loc['oxygen','rmse']for m in models])
 match(axes(name)[0],'scatter',v,np.arange(1,9)+(j-.5)*.18)
done(name,2)

name='result_q3_cross_domain';df=read('domain_macro.csv');df=df[(df.horizon_s==0)&(df.evaluation=='full')]
for a,gas in zip(axes(name),['CO2','CO']):
 for j,model in enumerate(['optical93','fusion95']):
  v=[]
  for dim in ['6B_to_6C','6C_to_6B']:
   z=df[(df.gas==gas)&(df.protocol==dim)].set_index('model');v.append(z.loc[model,'rmse']/z.loc['oxygen','rmse'])
  match(a,'scatter',v,np.arange(1,3)+(j-.5)*.16)
done(name,4)

name='process_q1_gain_stress';df=read('phase2_gain.csv');methods=['M0_raw_T9','M1_gain_T9','M2_gain_T5_W7','M3_gain_T31_W7'];cases=['L1_M0p25','L1_M1p5','L1_M4p0','L5_M0p25','L5_M1p5','L5_M4p0']
for a,metric in zip(axes(name),['repair_recall','recovery_rmse_ratio']):
 values=np.array([[df[(df.method==m)&(df['case']==c)][metric].mean()for c in cases]for m in methods]);im=objs(a,'image');assert len(im)==1
 assert close(im[0]['cdata'],values);used.append(id(im[0]));assert values.min()>=a['clim'][0] and values.max()<=a['clim'][1]
 text=objs(a,'text');assert len(text)==24
 for ii in range(4):
  for jj in range(6):
   cell=[o for o in text if close(o['position'][:2],[jj+1,ii+1])];assert len(cell)==1 and cell[0]['string']==f'{values[ii,jj]:.2f}'
done(name,2)

name='result_q1_lowrank_blocks';df=read('phase2_lowrank.csv');df=df[df.scoring=='all']
for ai,a in enumerate(axes(name)):
 metric='relative_l2'if ai<2 else'rmse';dim='time'if ai%2==0 else'wavelength';sizes=[1,3,11]if dim=='time'else[3,9,25]
 for mi,method in enumerate(['linear','PCHIP','SVD_nested_linear']):
  for k,size in enumerate(sizes,1):
   z=df[(df.axis==dim)&(df['size']==size)&(df.method==method)];assert len(z)==10;v=z[metric].to_numpy();pos=k+(mi-1)*.18
   match(a,'scatter',pos+np.linspace(-.025,.025,10),v);match(a,'line',pos,v.mean())
done(name,72)

name='result_q2_curvature_limits';df=read('phase2_curvature.csv')
for a,heat in zip(axes(name),['6C02057','6C02058']):
 assert a['xscale']=='log'
 for spacing in [2.5,5,10,20]:
  z=df[(df.heat==heat)&(df.spacing_s==spacing)].sort_values('eta');assert len(z)==6;match(a,'line',z.eta,z.q_max)
done(name,8)

name='process_q3_representation_controls';df=read('phase2_representations.csv');df=df[(df.horizon_s==0)&(df.evaluation=='full')]
for panel,a in enumerate(axes(name)):
 models=['base93','quad93','edge93','uv93','contrast6','optical']if panel==0 else['base95','quad95','edge95','uv95','C_brightness5','fusion']
 for j,gas in enumerate(['CO2','CO']):
  z=df[df.gas==gas].set_index(['kind','model']);base=z.loc[('fixed','base93'if panel==0 else'oxygen'),'rmse']
  v=[z.loc[('fixed'if k<5 else'nested',model),'rmse']/base for k,model in enumerate(models)]
  match(a,'scatter',v,np.arange(1,7)+(j-.5)*.18)
done(name,4)

name='result_q3_axis_jitter';df=read('phase2_jitter.csv');df=df[df.evaluation=='full']
for a,gas in zip(axes(name),['CO2','CO']):
 for model in ['base93','edge93','contrast6','C_contrast7']:
  z=df[(df.gas==gas)&(df.model==model)].sort_values('delta_nm');assert len(z)==5;match(a,'line',z.delta_nm,z.rmse/z.rmse_nominal)
done(name,8)

name='flow_overall_model';r=figs[name];assert not r['axes'] and len(r['annotation_text'])==14
assert any('Raw prefix features'in str(z['string'])for z in r['annotation_text'])
assert any('Saturation lower bound'in str(z['string'])for z in r['annotation_text'])
checks.append(dict(figure=name,native_data_objects=0,status='PASS_SCHEMATIC',annotation_text_nodes=14,
    scope='Three parallelQ1/Q2/Q3 branches; no centeredQ1repair-to-onlineQ3link; visual arrow direction checked separately'))
assert sum(r['native_data_objects']for r in checks)==len(used)
result=dict(status='PASS_COMPONENT',overall_P2_status='NOT_SIGNED',figures=14,native_data_objects_matched=len(used),
    raw_profile_rows_checked=20,raw_flare_heat=h['heat'],raw_flare_time_s=float(mat['flare_absolute_time_s']),checks=checks,
    scope='All native saved-series data matched to supplied/recomputed inputs. Scientific claims still require captions and finalreport. Native reopen may recalculate auto limits; actualPNG/PDF inspected separately.')
(O/'value_checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
