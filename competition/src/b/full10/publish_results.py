"""Publish clearly named derived results, keeping all source attachments private."""
from pathlib import Path
import shutil,json,subprocess,sys
import pandas as pd
from refinement_common import ROOT,LOG,save,digest,load_heats,HGB
OUT=ROOT/'competition/results/b_full10_20261126'
def main():
 copies={
 'gas_offline_v1/offline_signals.csv':'continuous_signals_10heats.csv',
 'gas_offline_v1/oxygen_relations.csv':'oxygen_gas_correlations.csv',
 'gas_offline_v1/stage_slopes.csv':'oxygen_stage_slopes.csv',
 'gas_offline_v1/macro_metrics.csv':'gas_reconstruction_validation.csv',
 'oxygen_replay_v1/diagnostics.csv':'oxygen_fit_diagnostics.csv',
 'onset_local_v1/onset_predictions.csv':'onset_predictions_10heats.csv',
 'onset_local_v1/onset_macro.csv':'onset_validation_summary.csv',
 'featurebank93_v1/per_heat_metrics.csv':'prediction_scores_fixed_featurebank.csv',
 'featurebank93_v1/macro_metrics.csv':'prediction_macro_fixed_featurebank.csv',
 'causal_coarse_v1/per_heat_metrics.csv':'prediction_scores_coarse_featurebank.csv',
 'causal_coarse_v1/macro_metrics.csv':'prediction_macro_coarse_featurebank.csv',
 'fusion_fixed_v1/macro_metrics.csv':'model_fusion_comparison.csv',
 'common_horizon_v2/macro_metrics.csv':'common_target_horizon_comparison.csv',
 'common_horizon_v2/pooled_point_metrics.csv':'common_target_horizon_pooled.csv',
 'frozen_prelabel_scores.csv':'prelabel_frozen_prediction_validation.csv',
 'gas_candidate_blocks.csv':'gas_candidate_audit.csv',
 'gas_repair_audit.csv':'gas_repair_audit.csv'}
 for src,dst in copies.items():shutil.copy2(LOG/src,OUT/dst)
 d=pd.read_csv(LOG/'featurebank93_v1/oof_predictions.csv');d=d[(d.study=='fixed_featurebank93')&(d.training_policy=='full')&(d.budget.isin(['optical93','fusion93_process2']))].copy();d['input_setting']=d.budget
 c=pd.read_csv(LOG/'fusion_fixed_v1/oof_predictions.csv');c=c[(c.budget=='oxygen')&(c.strategy=='pooled_rows150')].copy();c['input_setting']='oxygen'
 cols=['heat','input_setting','target_time_s','co2_true','co_true','co2_pred_raw','co_pred_raw','quality_keep'];d=pd.concat([d[cols],c[cols]],ignore_index=True)
 d['co2_pred']=d.co2_pred_raw.clip(lower=0);d['co_pred']=d.co_pred_raw.clip(lower=0)
 assert len(d)==40767 and not d.duplicated(['heat','input_setting','target_time_s']).any()
 d.sort_values(['input_setting','heat','target_time_s']).to_csv(OUT/'prediction_curves_all10_primary.csv',index=False)
 meta=dict(problem='2026 APMCM B',labels=13589,heats=10,quality_masked_targets=13446,common_horizon_targets=12389,
  source_index='competition/data/derived/B_2026_updated_20261126/index.json',source_index_sha256=digest(ROOT/'competition/data/derived/B_2026_updated_20261126/index.json'),
  label_order=['CO2','CO'],gas_units='m3/s as explicitly stated in the problem',integral_units='m3 over the receiving observation window',
  spectral_grid='Native wavelength coordinates; distinct physical-bin feature definitions54/93 are retained',HGB=HGB,
  validation='Ten leave-one-heat-out fits train on the other nine. Inner3group splits only where settings are selected.',
  prediction_curves='All rows are out-of-fold, not fits trained on the target heat. Primary file contains fixed93optical,95fusion andC-only full-label row-weighted models.',
  scopes='Developmental comparisons; no new independent future deployment guarantee. Frozen prelabel single-heat check remains separate.',
  figure_backend='MATLAB R2026b; source m, native FIG, saved inputs and export records retained')
 save(OUT/'result_definitions.json',meta)
 (OUT/'使用说明.md').write_text('''# 十炉完整数据结果

`B_full10_detailed_solution_*.pdf`为三问完整技术解答，包含十炉全部六类连续曲线与整炉留出预测。它不是最终英文参赛论文。

- `continuous_signals_10heats.csv`：每炉原时间轴、离线供氧流率和累计量、气体原值/非负拟合、两气体窗口积分。
- `prediction_curves_all10_primary.csv`：40767行=3输入方案×13589帧，分别为累计氧、固定93维光谱、95维融合，全部是十炉整炉留出预测；不是用全数据训练后的样本内拟合。
- `prediction_scores_*.csv`与`prediction_macro_*.csv`：逐炉与等炉平均指标，54/70和93/95/109特征实验分开。
- `common_target_horizon_*.csv`：H=0—60s共同12389接收目标比较，包含累计氧强基线。pooled文件按全体留出点计算，与等炉平均分开。
- `prelabel_frozen_prediction_validation.csv`：补标签前保存的附件1预测现在的核验；只评分不重训，不与十炉开发平均相加。
- `oxygen_*.csv`与`onset_*.csv`：供氧关系、阶段斜率、起始事件拟合和验证；表观起始时间不等于已唯一识别的纯输运时延。

流量按题面m³/s，积分m³。质量屏蔽仅为预先声明的143行尾段情景，主结果保留全部数据。原始题目附件只读保留，不包含在本地派生成果的发布清单中。

全部模型源见`competition/src/b/full10`，图件在`competition/figures/b_full10_20261126`；原始计数、光谱及封顶数据不因新标签而改变。
''',encoding='utf8')
 print(dict(status='PASS',copied_tables=len(copies),primary_prediction_rows=len(d)),flush=True)
if __name__=='__main__':main()
