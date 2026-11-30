"""Resolve the one recorded PLS iteration-cap warning without altering old runs."""
from pathlib import Path
import warnings
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from feasibility import CONFIG,LOG,load_heats,fit_pls,metrics,save_json,digest
from representation_study import features,assemble,choose


def main():
    out=LOG/'representation_convergence_recheck_v1'
    out.mkdir(exist_ok=False)
    CONFIG['pls_max_iter']=2000
    heats=load_heats()
    cache={h['heat']:features(h,'shape_brightness') for h in heats}
    x,y,groups,t,_=assemble(heats,cache,0)
    test=groups=='6C02108';train=~test
    with threadpool_limits(limits=4),warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        k,inner=choose(x[train],y[train],groups[train])
        fitted=fit_pls(x[train],y[train],k)
        pred=fitted.predict(x[test])
    old=pd.read_csv(LOG/'representation_development_v1/oof_predictions.csv')
    old=old[(old.variant=='shape_brightness')&(old.horizon_s==0)&(old.heat=='6C02108')]
    assert np.array_equal(old.origin_time_s.to_numpy(),t[test])
    oldraw=old[['co2_pred_raw','co_pred_raw']].to_numpy()
    result={'status':'PASS' if not caught else 'unresolved_warning','max_iter':2000,
            'selected_components':k,'inner':inner,'warnings':[str(w.message) for w in caught],
            'outer_iterations':fitted.n_iter_,'metrics':metrics(y[test],pred),
            'max_abs_raw_prediction_change':float(np.max(np.abs(pred-oldraw))),
            'code_sha256':digest(Path(__file__)),
            'scope':'Numerical warning recheck of one predefined affected development fold; no new model design'}
    pd.DataFrame({'origin_time_s':t[test],'co2_pred_raw':pred[:,0],'co_pred_raw':pred[:,1]}).to_csv(out/'predictions.csv',index=False)
    save_json(out/'result.json',result)
    print(result,flush=True)
    if caught:raise RuntimeError('Iteration warning remains')


if __name__=='__main__':main()
