"""Audit native Q1 arrays and saved experiments without rerunning detectors/SVD."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib
import json
import time

import numpy as np
import pandas as pd
from scipy.io import loadmat
from scipy.interpolate import PchipInterpolator

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2];OUT=HERE/'checks'
PAPER=ROOT/'competition/paper/full10_third_draft_20261128'
DEEP=ROOT/'competition/research/b_deep5h_20261126'


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_raw():
    index=json.loads((ROOT/'competition/data/derived/B_2026_updated_20261126/index.json').read_text(encoding='utf8'))
    raw={}
    for row in index:
        assert sha(ROOT/row['path'])==row['sha256']
        with np.load(ROOT/row['path']) as z:
            raw[row['heat']]={k:z[k] for k in ['intensity','time_s','wavelength_nm']}
    return raw


def natural(raw):
    # CSV literals round-trip to the MAT binary values. The default pandas
    # parser can differ by one ULP, which is not an array or audit mismatch.
    audit=pd.read_csv(PAPER/'results/q1_final_node_decisions.csv',float_precision='round_trip')
    records=[]
    for heat,h in raw.items():
        file=PAPER/'figure_inputs'/f'continuous_spectrum_{heat}.mat'
        z=loadmat(file,squeeze_me=True)
        np.testing.assert_array_equal(z['time_s'].reshape(-1),h['time_s'])
        np.testing.assert_array_equal(z['wavelength_nm'].reshape(-1),h['wavelength_nm'])
        clean=z['repaired_intensity'];original=h['intensity']
        assert clean.shape==original.shape and np.isfinite(clean).all()
        assert clean.min()>=0 and clean.max()<=65535
        np.testing.assert_array_equal(z['capped_mask'].astype(bool),original==65535)
        np.testing.assert_array_equal(clean[original==65535],original[original==65535])
        subset=audit[audit.heat==heat]
        assert not subset.duplicated(['row_index0','channel_index0']).any()
        expected=original.copy()
        for _,r in subset.iterrows():
            i,j=int(r.row_index0),int(r.channel_index0)
            assert original[i,j]==r.original
            expected[i,j]=r.final
        np.testing.assert_array_equal(clean,expected)
        changes=np.argwhere(clean!=original)
        kept=subset[subset.adopted]
        np.testing.assert_array_equal(changes,kept[['row_index0','channel_index0']].to_numpy())
        np.testing.assert_array_equal(np.asarray(z['repair_rc_index0']).reshape(-1,2),changes)
        np.testing.assert_array_equal(np.asarray(z['repair_values']).reshape(-1),clean[changes[:,0],changes[:,1]])
        records.append(dict(heat=heat,nodes=original.size,changed_nodes=len(changes),
                            retained_veto_nodes=int((~subset.adopted).sum()),
                            capped_nodes=int((original==65535).sum()),
                            broad_capped_frames=int(((original==65535).mean(axis=1)>=.1).sum()),
                            full_native_array_matches_audit=True,mat_sha256=sha(file)))
    assert sum(r['changed_nodes'] for r in records)==46
    assert sum(r['retained_veto_nodes'] for r in records)==7
    assert sum(r['capped_nodes'] for r in records)==14805
    assert sum(r['broad_capped_frames'] for r in records)==25
    return dict(status='PASS_NATIVE_ARRAY_BINDING',rows=records,total_nodes=sum(r['nodes'] for r in records),
                serialization_note='Round-trip CSV parsing is used for bit-exact comparison with MAT. The first default-parser audit stopped on 939.4410870970952 versus literal/MAT 939.4410870970951; independent Python float parsing matched MAT exactly. No scientific file changed.')


def unpack(z,key,shape):
    return np.unpackbits(z[key])[:int(np.prod(shape))].reshape(shape).astype(bool)


def reference_matches(raw,z,heat):
    h=raw[heat];indices=np.rint(z['time_s']/.5).astype(int)
    np.testing.assert_array_equal(z['time_s'],h['time_s'][indices])
    np.testing.assert_array_equal(z['wavelength_nm'],h['wavelength_nm'])
    np.testing.assert_array_equal(z['reference'],h['intensity'][indices])


def gains(raw):
    base=DEEP/'results/gain_compare_v1';table=pd.read_csv(base/'matched_cases.csv')
    max_differences={};count=0;checked=0
    for file,subset in table.groupby('window_file',sort=True):
        with np.load(base/(file+'.npz')) as z:
            heat=subset.heat.iloc[0];reference_matches(raw,z,heat)
            reference=z['reference'];shape=reference.shape
            interior=np.zeros(shape,bool);interior[30:-30]=True
            for _,row in subset.iterrows():
                key=row['case']+'_'+row['method']
                a=unpack(z,key+'_A',shape);d=unpack(z,key+'_D',shape)
                dp=unpack(z,key+'_Dp',shape);tp=unpack(z,key+'_Tp',shape)
                ae=unpack(z,key+'_Aeval',shape)
                np.testing.assert_array_equal(ae,a&interior)
                inj=reference.copy();ix=z[key+'_injection_rc'].astype(int)
                inj[ix[:,0],ix[:,1]]=z[key+'_injection_values']
                clean=inj.copy();rc=z[key+'_repair_rc'].astype(int)
                clean[rc[:,0],rc[:,1]]=z[key+'_repair_values']
                assert np.isfinite(clean).all() and clean.min()>=0 and clean.max()<=65535
                assert np.all(clean[inj==65535]==65535)
                novelty=ae&~d;e=clean[ae]-reference[ae];before=inj[ae]-reference[ae]
                actual=dict(total_injected=int(a.sum()),scored_injected=int(ae.sum()),
                    repair_recall=float(dp[ae].mean()),
                    incremental_recall=float(dp[novelty].mean()) if novelty.any() else np.nan,
                    raw_threshold_recall=float(tp[ae].mean()),
                    off_injection_new_repairs=int((dp&~d&~a&interior).sum()),
                    off_injection_new_repairs_all_rows=int((dp&~d&~a).sum()),
                    rmse_recovery=float(np.sqrt(np.mean(e*e))),
                    rmse_unprocessed=float(np.sqrt(np.mean(before*before))),
                    relative_l2=float(np.sqrt((e@e)/(reference[ae]@reference[ae]))))
                for field,value in actual.items():
                    if np.isnan(value):assert np.isnan(row[field]);continue
                    difference=abs(value-float(row[field]));checked+=1
                    max_differences[field]=max(max_differences.get(field,0.),difference)
                    assert difference<=1e-8+1e-12*abs(value),(file,key,field,difference)
                count+=1
        if count%272==0:print('saved gain cases audited',count,flush=True)
    assert count==len(table)
    return dict(status='PASS_SAVED_PERTURBATION_SCORES',case_method_rows=count,
                scalar_scores_checked=checked,maximum_differences=max_differences,
                reference_windows=int(table.window_file.nunique()),detectors_rerun=0)


def cases(raw,t,w):
    for length in [1,3,11]:
        hidden=np.zeros(len(t),bool);hidden[68-length//2:69+length//2]=True
        yield 'time',length,68,t,hidden,raw
    for wavelength in [450,589,767,770,900]:
        center=int(np.argmin(abs(w-wavelength)))
        for length in [3,9,25]:
            hidden=np.zeros(len(w),bool);hidden[center-length//2:center+length//2+1]=True
            yield 'wavelength',length,wavelength,w,hidden,raw.T


def blocks(raw):
    base=DEEP/'results/lowrank_blocks_v1';old=pd.read_csv(base/'block_metrics.csv')
    columns=['heat','window','axis','size','location','method','scoring']
    assert not old.duplicated(columns).any()
    old=old.set_index(columns)
    choices=json.loads((base/'choices.json').read_text(encoding='utf8'))
    lookup={(c['heat'],int(c['window']),c['axis'],int(c['size']),float(c['location'])):c for c in choices}
    count=0;gaps=0;max_rmse=0.;max_relative=0.
    for file in sorted(base.glob('cases_*_predictions.npz')):
        stem=file.stem.removesuffix('_predictions');heat=stem.split('_')[1];window=int(stem.rsplit('w',1)[1])
        with np.load(DEEP/'results/injection_v1'/(stem+'.npz')) as reference, np.load(file) as saved:
            reference_matches(raw,reference,heat)
            a,t,w=reference['reference'],reference['time_s'],reference['wavelength_nm']
            for number,(axis,length,location,coord,hidden,data) in enumerate(cases(a,t,w)):
                key=(heat,window,axis,length,float(location));selection=lookup[key]
                np.testing.assert_array_equal(saved[f'case{number}_hidden_indices'],np.flatnonzero(hidden))
                losses={int(k):v for k,v in selection['loss_by_rank'].items()}
                selected=min(k for k,v in losses.items() if v<=min(losses.values())+1e-12)
                assert selected==selection['selected_rank']
                keep=~hidden;target=data[hidden]
                predictions={f'SVD{rank}_linear':saved[f'case{number}_rank{rank}_prediction'] for rank in [2,4,8,16]}
                predictions['SVD_nested_linear']=saved[f'case{number}_rank{selected}_prediction']
                predictions['linear']=np.column_stack([np.interp(coord[hidden],coord[keep],column) for column in data[keep].T])
                predictions['PCHIP']=PchipInterpolator(coord[keep],data[keep],axis=0,extrapolate=False)(coord[hidden])
                for method,pred in predictions.items():
                    assert pred.shape==target.shape and np.isfinite(pred).all()
                    for score,mask in [('all',np.ones(target.shape,bool)),('uncapped',target!=65535)]:
                        rowkey=(*key,method,score)
                        n=int(mask.sum())
                        if n==0:
                            if rowkey in old.index:assert int(old.loc[rowkey,'n'])==0
                            continue
                        row=old.loc[rowkey];e=pred[mask]-target[mask]
                        rmse=float(np.sqrt(np.mean(e*e)));relative=float(np.linalg.norm(e)/np.linalg.norm(target[mask]))
                        assert int(row.n)==n
                        dr=abs(rmse-row.rmse);dl=abs(relative-row.relative_l2)
                        max_rmse=max(max_rmse,dr);max_relative=max(max_relative,dl)
                        assert dr<1e-7 and dl<1e-10,(rowkey,dr,dl)
                        count+=1
                gaps+=1
    assert gaps==720 and len(lookup)==720
    return dict(status='PASS_SAVED_BLOCK_SCORES',outer_gaps=gaps,score_rows=count,
                maximum_rmse_difference=max_rmse,maximum_relative_l2_difference=max_relative,
                SVD_fits_rerun=0,selected_rank_recomputed_from_saved_inner_profiles=True)


if __name__=='__main__':
    start=time.perf_counter();raw=load_raw()
    report=dict(started_utc=datetime.now(timezone.utc).isoformat(),source_sha256=sha(__file__),scope='Saved-array and score binding, not a new detector/SVD performance experiment or natural clean truth.')
    for name,function in [('native',natural),('gain_stress',gains),('blocks',blocks)]:
        report[name]=function(raw)
        (OUT/'q1_saved_array_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
        print(name,json.dumps(report[name],ensure_ascii=False)[:1800],flush=True)
    report.update(status='PASS',elapsed_s=time.perf_counter()-start)
    (OUT/'q1_saved_array_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print('COMPLETE',report['elapsed_s'],flush=True)
