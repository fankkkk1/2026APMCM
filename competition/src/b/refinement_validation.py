"""Read-only metric, support and saved-artifact replay for refinement outputs."""
import json
from pathlib import Path
import hashlib
import numpy as np
import pandas as pd
from PIL import Image
import pymupdf as fitz
from refinement_common import load_heats

ROOT=Path(__file__).resolve().parents[3]
R=ROOT/'competition/logs/repro/b_refinement_20261126_1011'


def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def replay(run,keys,time_col):
    folder=R/run;pred=pd.read_csv(folder/'oof_predictions.csv');scores=pd.read_csv(folder/'per_heat_metrics.csv')
    truth={h['heat']:h for h in load_heats()};checked=0
    assert '6B03205' not in set(pred.heat)
    for key,a in pred.groupby(keys):
        a=a.sort_values(time_col);t=a[time_col].to_numpy();heat=a.heat.iloc[0]
        assert np.allclose(np.diff(t),.5,atol=1e-12,rtol=0)
        y=a[['co2_true','co_true']].to_numpy();indices=np.rint(t/.5).astype(int)
        assert np.allclose(y,truth[heat]['gas'][indices],rtol=0,atol=1e-10)
        q=t<{'6C02057':376,'6C02059':717.5}.get(heat,np.inf)
        assert np.array_equal(q,a.quality_keep)
        raw=a[['co2_pred_raw','co_pred_raw']].to_numpy();p=np.maximum(raw,0)
        for evaluation,mask in [('full',np.ones(len(t),dtype=bool)),('quality_masked',q)]:
            selected=scores[scores.evaluation==evaluation]
            for col,val in zip(keys,key if isinstance(key,tuple) else (key,)):selected=selected[selected[col]==val]
            assert len(selected)==2
            for j,gas in enumerate(['CO2','CO']):
                row=selected[selected.gas==gas].iloc[0];yy=y[mask,j];pp=p[mask,j];e=pp-yy
                actual=np.trapezoid(yy,t[mask]);estimate=np.trapezoid(pp,t[mask])
                values=dict(mae=np.abs(e).mean(),rmse=np.sqrt(np.mean(e**2)),
                    r2=1-np.sum(e**2)/np.sum((yy-yy.mean())**2),negative_raw_fraction=np.mean(raw[mask,j]<0),
                    observed_volume_m3=actual,predicted_volume_m3=estimate,
                    absolute_relative_volume_error=abs(estimate-actual)/actual)
                for field,value in values.items():
                    assert np.isclose(row[field],value,rtol=1e-10,atol=1e-8),(run,key,evaluation,field)
                checked+=1
    groups=[c for c in keys if c!='heat']+['evaluation','gas'];macro=pd.read_csv(folder/'macro_metrics.csv')
    for key,part in scores.groupby(groups):
        selected=macro
        for col,val in zip(groups,key):selected=selected[selected[col]==val]
        assert len(selected)==1
        for field in ['mae','rmse','r2','absolute_relative_volume_error']:
            assert np.isclose(selected.iloc[0][field],part[field].mean(),rtol=1e-11,atol=1e-10)
    return dict(run=run,rows=len(pred),score_records=checked,prediction_sha256=digest(folder/'oof_predictions.csv'))


def main():
    output={'status':'PASS','scope':'Saved output replay, no full model refits'}
    output['prediction_replays']=[replay('clock_expanded_v2',['heat','model'],'receipt_time_s'),
        replay('fusion_fixed_v1',['heat','budget','strategy'],'target_time_s')]
    new=pd.read_csv(R/'fusion_fixed_v1/oof_predictions.csv')
    previous=pd.read_csv(R/'featurebank93_v1/oof_predictions.csv')
    errors={}
    for budget in ['process2','optical93','fusion93_process2']:
        a=new[(new.budget==budget)&(new.strategy=='pooled_rows150')].sort_values(['heat','target_time_s'])
        b=previous[(previous.budget==budget)&(previous.study=='fixed_featurebank93')].sort_values(['heat','target_time_s'])
        assert len(a)==len(b)==12110
        errors[budget]=float(np.max(np.abs(a[['co2_pred_raw','co_pred_raw']].to_numpy()-b[['co2_pred_raw','co_pred_raw']].to_numpy())))
        assert errors[budget]==0
    output['same_pooled_predictions_max_difference']=errors
    choices=json.loads((R/'clock_expanded_v2/choices.json').read_text())
    original=json.loads((R/'clock_expanded_v1/choices.json').read_text())
    parameters=lambda rows:[(x['selected']['tau0_s'],x['selected']['k_m3']) for x in rows]
    assert parameters(choices)==parameters(original)
    record=json.loads((R/'clock_expanded_v2/run.json').read_text())
    assert record['PLS_fit_diagnostics']['fits']==666
    output['clock_numeric_recheck']=dict(same_selected_candidates=True,**record['PLS_fit_diagnostics'])
    spectral=pd.read_csv(R/'spectral_blocks_v2/block_errors.csv')
    assert spectral.success.all()
    expected=spectral.groupby(['heat','protocol','axis','method','scored'],as_index=False)[['relative_l2','mae','rmse']].mean()
    saved=pd.read_csv(R/'spectral_blocks_v2/per_heat_metrics.csv')
    merged=expected.merge(saved,on=['heat','protocol','axis','method','scored'],validate='one_to_one',suffixes=('_new','_saved'))
    assert len(merged)==len(saved)
    for field in ['relative_l2','mae','rmse']:
        assert np.allclose(merged[field+'_new'],merged[field+'_saved'],rtol=1e-12,atol=1e-10)
    diagnostics=json.loads((R/'spectral_blocks_v2/fit_diagnostics.json').read_text())
    lowrank=[d for d in diagnostics if d['method']=='log_rank8']
    output['Q1_saved_case_replay']=dict(score_rows=len(spectral),per_heat_rows=len(saved),lowrank_fits=len(lowrank),
        unconverged=sum(not d['converged'] for d in lowrank))
    blind=pd.read_csv(R/'blind_candidates_v1/heat_6B03205_candidates.csv')
    summaries=pd.read_csv(R/'blind_candidates_v1/prediction_summary.csv')
    for (budget,policy),part in blind.groupby(['input_budget','training_policy']):
        part=part.sort_values('target_time_s');t=part.target_time_s.to_numpy()
        assert len(t)==1479 and t[0]==0 and t[-1]==739 and np.all(np.diff(t)==.5)
        row=summaries[(summaries.budget==budget)&(summaries.training_policy==policy)].iloc[0]
        for gas in ['co2','co']:
            raw=part[gas+'_pred_raw'].to_numpy();p=np.maximum(raw,0)
            assert np.array_equal(p,part[gas+'_pred'].to_numpy())
            total=np.sum(.5*(p[1:]+p[:-1])*.5)
            assert abs(total-row[gas+'_window_pred_volume_m3'])<1e-8
            assert abs(total-part['G_'+gas+'_m3'].iloc[-1])<1e-8
    output['blind_candidates_checked']=6
    extra=pd.read_csv(R/'blind_oxygen_v1/heat_6B03205_oxygen_baselines.csv')
    extra_summary=pd.read_csv(R/'blind_oxygen_v1/prediction_summary.csv')
    for (policy,weighting),part in extra.groupby(['training_policy','weighting']):
        part=part.sort_values('target_time_s');t=part.target_time_s.to_numpy()
        assert len(part)==1479 and t[0]==0 and t[-1]==739 and np.all(np.diff(t)==.5)
        row=extra_summary[(extra_summary.training_policy==policy)&(extra_summary.weighting==weighting)].iloc[0]
        assert row.training_rows==(12110 if policy=='full' else 11967)
        assert abs(row.weight_sum-row.training_rows)<1e-8
        for name in ['co2','co']:
            p=np.maximum(part[name+'_pred_raw'].to_numpy(),0)
            assert np.array_equal(p,part[name+'_pred'].to_numpy())
            total=np.sum((p[1:]+p[:-1])*.25)
            assert abs(total-row[name+'_window_pred_volume_m3'])<1e-8
            assert abs(total-part['G_'+name+'_m3'].iloc[-1])<1e-8
    output['blind_oxygen_baselines_checked']=4
    budget=pd.read_csv(R/'saturation_budget_v1/budget_metrics.csv')
    artificial=json.loads((R/'spectral_blocks_v2/artificial_clipping.json').read_text())
    assert len(budget)==18 and budget.baseline20_max_abs_difference.eq(0).all()
    assert budget.final_bound_violations.eq(0).all()
    for original in artificial:
        case='artificial_'+str(original['fraction'])
        row=budget[(budget.heat==original['heat'])&(budget['case']==case)&(budget.budget==20)].iloc[0]
        assert abs(row.clipped_only_relative_l2-original['clipped_only_relative_l2'])<1e-12
    assert budget[budget['case']=='natural'].clipped_only_relative_l2.isna().all()
    output['saturation_budget_replay']=dict(checkpoint_rows=len(budget),twenty_iteration_scores_matched=4,
        unconverged_at_300=int((~budget[budget.budget==300].converged).sum()),all_final_bounds_satisfied=True)
    output['figures']=[]
    for name,height in [('B_REF_Q1',90),('B_REF_Q2',100),('B_REF_Q3',100)]:
        folder=ROOT/'competition/figures/b_refinement_20261126';png=folder/(name+'.png');svg=folder/(name+'.svg');pdf=folder/(name+'.pdf')
        with Image.open(png) as im:
            width_px,height_px=im.size
            assert abs(width_px/300*25.4-180)<.1 and abs(height_px/300*25.4-height)<.1
        xml=svg.read_text(encoding='utf8');assert '<image' not in xml
        doc=fitz.open(pdf);assert len(doc)==1
        # MATLAB vector exports round the outer canvas to integer points.
        # Accept at most that one-point quantization, and save actual sizes.
        assert abs(doc[0].rect.width-180/25.4*72)<=1
        assert abs(doc[0].rect.height-height/25.4*72)<=1
        output['figures'].append(dict(id=name,width_px=width_px,height_px=height_px,svg_raster_images=0,pdf_pages=1,
            actual_vector_width_mm=doc[0].rect.width/72*25.4,actual_vector_height_mm=doc[0].rect.height/72*25.4,
            vector_canvas_tolerance='One point due to MATLAB integer-point outer bounding box',sha256=digest(png)))
    (R/'extended_output_audit.json').write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(output,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
