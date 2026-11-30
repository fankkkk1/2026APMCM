# Complete-ten-heat update: frozen execution contract

2026-11-26 Asia/Shanghai. User replaced attachment1 and requested a complete detailed answer to all three questions before resuming paper writing.

## Verified data change
The replacement 6B03205 has the same1479sequences, time axis,2047wavelengths, every spectral value and every cumulative oxygen value as the prior file. Only both gas columns changed. Its CO2 range0.06–21.74 and CO range0–59.04m3/s. All10heats now have labels (13589rows, mask13446). Source and field-level comparisons: input_update_audit.json; data index competition/data/derived/B_2026_updated_20261126/index.json.

## Data independence and preserved results
Never overwrite prior data, model results, or first-draft manuscript. Old9heat results are historical, not complete10heat claims. Q1 and oxygen-only reconstruction/validation may be inherited only after exact field equality and source hash checks, since their inputs contain no gas labels or cross-heat fitted objects. Q1’s ten cleaned surfaces,26,933candidate repairs, matched block tests and cap instability remain applicable; record inherited numeric files and current input-index hashes. Q2/Q3 gas-dependent aggregates and fits must be recomputed on all10. No remaining blind heat or no-truth statement.

## Q1 model and answer
Use the already independently checked temporal9MAD/coherence rule, caps and broad frames retained, local median repair, native-grid bilinear continuous surface, no extrapolation. Show all10 surfaces and preserve full audit. Compare linear/PCHIP/logrank8 using the already frozen same-block ten-heat results, bothrelativeL2 andRMSE. Report that these score held-out raw values, not cleaned truth. Retain20/100/300nonconvergence and no natural peak truth claims. No claim to reproduce the different gain-normalized external algorithm.

## Q2 model and answer
Nonnegative cubicB-spline oxygen flow integrated to cumulative oxygen with robust scaled Huber fit; use unchanged selected oxygen parameters and verify refit or dense integral agreement for all10. Gas max(0,GCV spline), positive-root exact integration, matched original-grid20point gaps vs linear/PCHIP. Fully recompute all10gas fits/gaps/relations/stage slopes. State physical units fixedm3/s, integralsm3 on receiver observation windows; no percent reinterpretation or closed material-balance claim.

Primary full data retained; mask only A5t>=376s andA7t>=717.5s as separately declared scenario. No deletion due to poor score. Preserve four parametric C–g/C–G relations at plateaus. Fixed-origin onset at10s uses0–10sOLS qearly; thresholds.5/1/2/3/5; models constant,nonnegativek/q,nonnegativeoffset+k/q. Ten LOHO (train9). All-ten descriptive k fits reported separately; apparent onset is not pure transport delay. Local FOPDT same100–220sreceiver window, linear vsquadratictrend, tau0–80by5,T0/2/5/10/20/40/60. Expanded available raw-counter clock tau0{0,10,20,30},k{0,50,100,150,250,400} on common sufficient-history support, training-group selection. Generalized inverse plateaus/history rules unchanged. If flat/boundary profiles persist, do not invent a unique physicaldelay.

### Explicit gas outlier audit and treatment
Use offline centered21pointmedian/MAD, standardized bymax(1.4826MAD,0.05m3/s). absz>6flags. Repair only a contiguous1–5pointreturning impulse bracketed on both sides within3s: endpoints differ by<=half pulse excursion, every pulse point exceeds both endpoints in the same direction by>3local scales. Replace with linear interpolation of its bounding retained endpoints; preserve persistent steps, wide changed tails and unsupported candidates. Record every candidateblock and every repair. Threshold4/6/8 and floor.02/.05/.1 are declared sensitivity, not score-based selection. Implemented gas_quality.py; real-data audit gas_quality_sensitivity.csv and gas_repair_audit.csv currently shows4flaggedpoints,zeroacceptedrepairs at primary6/.05, so no gas observation is deleted without support. This is not a claim that all gas data are clean. Q3 targets remain rawrecorded gas.

For each Q2heldgap, remove heldvalues first, apply this same rule solely to retained times/values, then fit linear/PCHIP/GCV to the same processedretaineddata; score only untouchedheldrawtargets. No full-data audit/mask,median,scale or replacement enters a missing-block fit. Newly createdgapbrackets longer3s cannot create a repaired pulse across thatgap. For fullcurvefits, apply the rule to all availableofflinevalues (zeroactualrepairs in mainaudit). Synthetic constantstep and ±twoframeimpulse fixtures verify implementation, not actual-data detection accuracy.

## Q3 models, forecasts and fusion
Two families only: PLS and shallow HGB. Main causal54optical/70fusion bank has physical-band quadrature and training-only grouped selection Tf{0,5,15,60}; PLScomponents4/8/12. Fixed93optical/95fusion is distinct: native-channel means in41physical16nmbins350–1006, trailingmedian5, fixedEMA4/20/60, brightness/contrasts/caps. Inputs from raw prefixes only. No Q1offline reconstruction or fitted full-heat q in online input. C-only, C+causalq10 baselines, optical-only, fused all reported.

All10outer leave-one-heat-out folds train on the other9. Hyperparameter/filter/PLS selection restricted to traininggroups, no random row split. Common horizon H0/10/20/30/40/60 uses all10same receiver targets v>=60 (12389rows). For main fixed bank train fullprimary; masked policy secondary, both evaluated full/masked separately. Metrics per heat RMSE,MAE,R2,windowvolume error; equal-heat macro and genuinely pooled-row scores labeled separately. Detailed per-heat score table and OOFcurves required. Do not select best horizon as physicaldelay.

Compare pooled equal-row/equal-heat against9single-heat experts average, budget1x150 vs9x150 plus9x17 approximate equalroundbudget; alltestheat excluded. Pooling/grouping rationale based on results. Prove prefix/future-modification invariance in minimal checks. Full-ten fit curves on trainingheats are not validation curves.

## Previously unobserved label check
Before any refit, all saved10prelabel candidates were scored on newly supplied6B03205truth, in frozen_prelabel_scores.csv; no feature/model selection or refitting. Emphasize fixed primarythree inputs, and report all candidates as sensitivity. One newly revealed heat is not a10independentheat final test. After using newtruth in model development it cannot be reused as untouchedfinaltruth. Preserve timestamps, old predictionhash and rawtruthhash.

## Outputs, checks, sources
Detailed current root题目分析报告.md and术语表格.md; all10reconstructioncurves, OOFpredictioncurves and metricsCSV; MATLABraw/process/resultfigures covering eachQ plus overallmodeldiagram; complete scripts/config/dependency/input/outputhashes. Reuse verified primary SciPy,scikit-learn,Huber,PLS,boosting sources in earlier sources, no need invent new literature. All paper/figure rules remain in force; no installs.

Review gates apply to changed scope: independent M1 delta before new globalfitting, P1 causalfeature/input/minimalfit before scale-up, P2 completeoutputs and detailedreport before delivery. Old M1/P1 results remain historical evidence for unchanged primitives, not blanket acceptance of new10heat outputs.
