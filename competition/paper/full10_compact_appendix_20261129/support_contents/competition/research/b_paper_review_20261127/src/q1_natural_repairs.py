from pathlib import Path
import numpy as np,pandas as pd,sys
R=Path('competition/research/b_deep5h_20261126');sys.path.insert(0,str(R/'src'));from common import load_heats
hs={h['heat']:h for h in load_heats()}
def pred_inputs(raw,w,l,u):
 le,ri=raw[:,l-1].astype(float),raw[:,u+1].astype(float)
 coords=np.array([max(0,l-4),l-2,l-1,u+1,u+2,min(len(w)-1,u+4)])
 assert len(set([l-2,l-1,u+1,u+2]))==4
 X=np.log1p(raw[:,coords]);frac=(w[l:u+1]-w[l-1])/(w[u+1]-w[l-1]);b=le[:,None]*(1-frac)+ri[:,None]*frac
 return X,b
rows=[]
for name,h in hs.items():
 with np.load(R/'results/gain_natural_v1'/('natural_'+name+'.npz')) as z:rc=z['M3_gain_T31_W7_repair_rc'];re=z['M3_gain_T31_W7_repair_values']
 for i,j in rc:
  cols=set(rc[rc[:,0]==i,1]);l=u=int(j)
  while l-1 in cols:l-=1
  while u+1 in cols:u+=1
  # If another point in the same row is a repair candidate, withhold that whole contiguous run.
  key=re[(rc[:,0]==i)&(rc[:,1]==j)].item();Y=[];B=[];wt=[];X=[]
  for s,m in hs.items():
   if s==name or s[:2]!=name[:2]:continue
   a,b=pred_inputs(m['intensity'],m['wavelength_nm'],l,u);X.append(a);wt.append(np.full(len(a),1/len(a)));Y.append(np.log1p(m['intensity'][:,l:u+1])-np.log1p(b))
  X=np.concatenate(X);Y=np.concatenate(Y);wt=np.concatenate(wt);wt/=wt.sum()
  mu=wt@X;sc=np.maximum(np.sqrt(wt@(X-mu)**2),1e-8);a=(X-mu)/sc;ym=wt@Y
  cf=np.linalg.solve(a.T@(wt[:,None]*a)+.01*np.eye(a.shape[1]),a.T@(wt[:,None]*(Y-ym)))
  xx,bb=pred_inputs(h['intensity'],h['wavelength_nm'],l,u);k=j-l
  rpred=np.log1p(bb[:,k])+ym[k]+((xx-mu)/sc@cf)[:,k]
  raw=h['intensity'][:,j];orig=np.log1p(raw[i]);rep=np.log1p(key);bl=np.log1p(bb[i,k]);rp=rpred[i]
  other=(np.arange(len(raw))!=i)&(raw<65535)
  # Match context using only the observed bridge brightness. These controls give descriptive residual ranks.
  idx=np.flatnonzero(other);idx=idx[np.argsort(abs(np.log1p(bb[idx,k])-bl))[:min(100,len(idx))]]
  pctl=np.mean(abs(np.log1p(raw[idx])-rpred[idx])<abs(orig-rp))
  uidx=np.flatnonzero(other)
  rows.append((name,i,j,min(i,len(raw)-1-i)<15,u-l+1,orig,rep,rp,bl,abs(rep-rp)<abs(orig-rp),abs(rep-bl)<abs(orig-bl),pctl))
f=pd.DataFrame(rows,columns=['heat','i','j','edge','span','orig','rep','ridge','bridge','ridge_closer_to_repair','bridge_closer_to_repair','err_percentile'])
f['both']=f.ridge_closer_to_repair&f.bridge_closer_to_repair;f['neither']=~(f.ridge_closer_to_repair|f.bridge_closer_to_repair);f['unusual']=f.err_percentile>=.95
print(f.groupby('edge')[['ridge_closer_to_repair','bridge_closer_to_repair','both','neither','unusual']].agg(['count','sum']).to_string())
print('natural candidate absolute log discrepancies',f.assign(original_err=lambda z:abs(z.orig-z.ridge),replacement_err=lambda z:abs(z.rep-z.ridge)).groupby('edge')[['original_err','replacement_err','err_percentile']].median().round(4))
print('max simultaneous group width',f.span.max(),'first/last positions kept separately',f.groupby(['edge','span']).size().to_dict())
