"""Build the final English draft from inherited and replayed ten-heat evidence."""
import argparse
import importlib.metadata
import json
import sys
import pandas as pd
from pathlib import Path
from document_builder import Paper,HERE,ROOT,TEAM

FIG=ROOT/'competition/figures/full10_final_paper_20261129'
DIAG=HERE/'results/diagnostics_v4'
REPLAY=HERE/'runs/full_replay_final'
N=json.loads((HERE/'evidence/paper_numbers.json').read_text(encoding='utf8'))

def figure(p,name,caption):p.fig(FIG/(name+'.png'),caption)
def rowof(key,**criteria):return next(r for r in N[key] if all(r.get(k)==v for k,v in criteria.items()))
def num(v,n=3):return f'{v:.{n}f}'

def build(name):
    accepted=json.loads((HERE/'qa/W1.json').read_text(encoding='utf8'))
    assert accepted['status']=='PASS'
    p=Paper()
    p.front('Complementary Flame and Oxygen Records for Converter Gas Soft Sensing',
    '''Converter gas soft sensing requires distinguishing coherent optical changes from isolated faults and separating process progress from downstream response. We study all ten supplied heats, comprising 13,589 observations at 0.5 s intervals and 2,047 spectral channels per observation. Offline reconstruction and real-time prediction use separate information budgets.

    For spectral reconstruction, a log-domain frame-gain estimate and two-direction robust screening protect coherent flame fluctuations while repairing isolated candidates. Screening proposes 53 replacements; a boundary spectral-consensus rule retains seven original records, leaving 46 nodes repaired. A native-grid bilinear surface preserves the repaired nodes and each cell's value range; capped nodes remain marked rather than being assigned unverified peak heights. Matched tests show that same-grid neighboring-band regression improves wavelength-gap recovery, while whole-frame gaps remain substantially harder.

    Oxygen flow is represented by a nonnegative spline and cumulative oxygen by its integral. Nonnegative gas curves are integrated on the receiving analyzer's time axis. The first receiver CO2 crossing has ten-heat mean absolute error 3.214 s under inverse flow, against 7.067/4.850 s for mean/median constant baselines. Removing the sole high-flow heat reverses the ranking: 3.384 against 1.806/1.694 s. This event scale combines reaction development and downstream response.

    For real-time soft sensing, cumulative oxygen and four causal brightness histories feed an equal-heat pooled tree and a progress-matched historical reference. Their fixed half-and-half fusion achieves ten-heat macro RMSE of 2.004 m3/s for CO2 and 5.777 m3/s for CO, compared with 2.195 and 6.053 m3/s for the matched oxygen-only architecture. Thirty-second volume RMSE falls from 62.05/172.76 to 55.19/161.35 m3. Whole-heat CO volume error is nearly unchanged, and cross-domain CO2 transfer remains weaker than oxygen alone. All results are developmental evaluations of ten repeatedly studied heats.''')

    p.h('1 Introduction')
    p.p(r'''The supplied converter records combine a dense time-resolved flame spectrum, cumulative oxygen supply and downstream CO2 and CO measurements [1]. The three tasks require a continuous spectral representation, reconstruction and comparison of oxygen and gas signals, and a model that estimates gas from real-time process information. These tasks share observations but have different information constraints. An offline reconstruction may use samples on both sides of a time point. A deployable soft sensor may use only the current and preceding observations.

    Flame-spectrum features have been used to predict converter temperature and carbon [2], while a physics-aware framework addresses cumulative decarburization [3]. Their different targets do not supply comparable gas-flow benchmarks. Here, one data path constructs offline continuous signals; the other extracts raw-history features and withholds complete heats for prediction evaluation. Figure 1 links both paths to the three questions. Cumulative oxygen is an explicit auxiliary input; a spectrum-only control quantifies performance without it.

    We therefore preserve coherent optical transients, couple oxygen flow to its integral, and evaluate predictions with complete heats withheld.''')
    figure(p,'flow_overall_model','Measurement and information paths. (a) Schematic device positions follow the problem [1]; mouth spectra and downstream gas observe different stages of the response. (b) Q1/Q2 use full records retrospectively. Q3 uses current and past target spectra and oxygen with source-fitted tree/reference predictors. Target gas enters scoring only; centered offline repairs and spline derivatives are excluded from online inputs.')

    p.h('2 Data, Assumptions and Notation')
    p.h('2.1 Observation windows and measurement conventions',2)
    p.p(r'''Every heat has 2,047 spectral channels and a 0.5 s sampling interval. Intensity retains the problem-stated W/cm² unit; logarithms act on its supplied numerical values, without independent radiometric calibration. We set the first recorded frame to time zero. The supplied revision of Attachment 1 includes gas labels, so all ten heats enter evaluation. Table 1 lists observation windows, repairs and capped nodes. The native wavelength axes are nonuniform: the 6B group spans 340.535–1027.963 nm, while 6C spans 339.390–1023.303 nm. Channel spacings range from 0.285 to 0.377 nm and 0.285 to 0.374 nm, respectively. Calculations use supplied coordinates rather than a single average spacing.

    Although the source labels call the gas variables concentrations, the problem explicitly defines them as instantaneous volume flows in m3/s; oxygen volume is in m3. We follow that definition. Reported gas totals are integrals over the receiving window, and their absolute scale has not been independently reconciled by a carbon–oxygen balance.''')
    p.table('Ten-heat input coverage and Q1 interventions. A1–A10 denote attachment order; all windows start at 0 s.',
        ['ID / heat','Frames','End (s)','Repaired nodes','Capped nodes'],
        [[f"A{r['attachment']} / {r['heat']}",r['rows'],f"{r['end_s']:.1f}",r['repaired'],r['capped']] for r in N['data']],
        [4.8,1.7,2.1,2.8,3.2])
    p.p(r'''A recorded value of 65,535 is treated as a capped observation. There are 14,805 such nodes; 12,767 of them occur in 25 frames with at least 10% of channels capped. Thus, 86.23% of capped nodes are associated with broad frames, rather than isolated potassium peaks alone. Their latent uncapped values are not available. The observed cap can be a lower-bound constraint at a node, but it does not establish a finite upper bound or a lower-bound property between nodes.

    Repeated adjacent oxygen and gas values are common. They are retained on the original receiving timeline, rather than being interpreted as independent experiments or as proof of an exact hidden refresh clock. Two joint changes occur at 376.0 s in A5 and 717.5 s in A7. Gas values drop while oxygen increments rise. Their cause is unknown. Both tails remain in the primary analysis; excluding their 23 and 120 rows, respectively, is a declared sensitivity calculation rather than an accepted fault diagnosis.

    Candidate sodium and potassium windows are checked against NIST strong-line tables [4]. Those tables contain K lines near 766.490 and 769.896 nm and Na lines near 588.995 and 589.592 nm. Broad windows are used because this check does not calibrate the supplied instrument axes. Q1 keeps each native grid. Cross-heat optical features use wavelength-defined bins or an explicitly stated common grid, rather than matching channel indices.''')

    p.h('2.2 Information budgets and symbols',2)
    p.p(r'''The recorded gas flow at receiver time t is the supervised target. H=0 estimates the current analyzer readout; H>0 predicts its value H seconds ahead from the permitted prefix. Neither definition by itself recovers the true furnace-mouth flow. Table 2 distinguishes raw counters, offline curves and causal clocks. All macro prediction metrics first score individual heats and then average them equally.''')
    symbols=[
        (r't_i,\lambda_j','Native time and wavelength coordinates','s; nm; nonuniform wavelength grid'),
        (r'I_{ij},J_{ij},I_*','Recorded/repaired intensity and fixed log reference','W/cm² as supplied; I*=1 in this unit'),
        (r'S(t,\lambda)','Native-grid continuous spectrum','Defined only in the observed rectangle'),
        (r'a_i','Log-domain frame gain in Q1','Dimensionless; distinct from gas flow'),
        (r'C,\widehat C,q','Raw oxygen volume, fitted volume and offline flow','m3; m3; m3/s'),
        (r'g_g,\tilde g_g,\hat g_g','Recorded gas, offline reconstruction, online prediction','m3/s; gas index g is CO2 or CO'),
        (r'\tilde G_g','Integral of the offline gas reconstruction','m3; recorded receiver window'),
        (r'q_{\mathrm{early}},k_{\mathrm{on}}','Early oxygen slope and onset progress scale','m3/s; m3; fixed 10 s issue time'),
        (r'C^a,q^a','Available monotone counter and its derivative','m3; m3/s; separate from offline fit'),
        (r'v,u(v),\tau_0,k','Receiver time, aligned time and clock parameters','s; s; s; m3'),
        (r'x_b,x_5,x_6','Brightness history and fusion inputs','Four, five and six ordered inputs'),
        (r'H,\Delta t,R_g','Forecast lead, sample interval and heat-macro RMSE','s; s (0.5); m3/s')]
    p.table('Principal notation and units.', ['Symbol','Meaning','Unit or condition'],symbols,[2.5,6.1,6.0],math_columns=[0])

    p.h('3 Question 1: Conservative Spectral Reconstruction')
    p.h('3.1 Separate coherent gain from isolated candidates',2)
    p.p(r'''The raw spectra show changes across broad wavelength regions and neighboring frames. Figure 2 links a native-coordinate overview, one selected spectrum and its temporal band context. Deleting an entire bright frame would remove an observed broadband variation. We instead screen isolated deviations after accounting for a frame-wide multiplicative component.

    Let L be dimensionless log intensity, with I*=1 in the supplied intensity unit. This fixes the numerical transform without implying radiometric calibration. At capped positions, values are omitted only from the robust statistics, not from the recorded matrix. A 31-frame temporal median at each wavelength defines a local reference; the median deviation across available channels estimates the frame gain:''')
    p.eq(r'L_{ij}=\log(1+I_{ij}/I_*),\quad m_{ij}=\operatorname{med}_{r\in W_{31}(i)} L_{rj}.')
    p.eq(r'a_i=\operatorname{med}_j(L_{ij}-m_{ij}),\qquad R_{ij}=L_{ij}-a_i.')
    p.p(r'''Equations (1) and (2) separate the fixed log reference and frame gain. On R, temporal and wavelength medians use 31 frames and seven channels. Each robust score divides a deviation by the larger of 1.4826 times the corresponding median absolute deviation (MAD) and 0.005. A node becomes a candidate only when both absolute scores exceed six. Boundary windows repeat the available edge value. Invalid robust statistics trigger retention.

    A candidate is also retained if at least two of the four neighboring channels within distance two support a same-sign temporal score of magnitude at least three. A frame is protected when at least 25% of its channels exceed the temporal threshold. Capped nodes are always retained. The remaining candidates receive inverse-log temporal replacement proposals after restoring the frame gain, restricted to the recorded intensity range. Boundary proposals then undergo the spectral-consensus check below. Original values, replacements and reasons are retained for inspection.''')
    figure(p,'raw_q1_coherent_change','A3 (6B03270) around 691.0 s. (a) Native-coordinate overview of recorded log-intensity; (b) selected spectrum and local temporal median; (c) band histories relative to the event. Overview thinning retains endpoints, cap frames, Na/K windows and the full selected context. Intensity uses the problem-stated W/cm² scale. This coherent change motivates protection without assigning every bright frame a universal physical cause.')
    p.p(r'''Matched perturbations compare four complete rule variants: raw temporal M0, log/gain temporal M1, and log/gain two-direction M2/M3 with temporal widths five/31. All share broad-frame and same-sign-neighbor protection; their transformation, scale-floor and cap-statistic differences are specified in Appendix A. Figure 3 therefore compares complete rules rather than isolating gain normalization alone. For a 1.5-fold perturbation, M3 repair recall is about 0.14 over one frame and 0.06 over five frames, so mild or persistent deviations can remain. Screening proposes 53 replacements, including 47 in the first or last 15 frames, which contain 2.21% of all frames. At these boundaries, compare absolute log-intensity distances to a same-frame wavelength bridge and a ridge estimate trained on other same-grid heats. Veto a temporal replacement when neither context distance improves; ties retain the record. This leaves 46 repairs, including 40 boundary nodes. Table 10 records the seven retained originals and rejected proposals. In a separate paired test, 320 unique boundary positions receive three multipliers, giving 960 node interventions across 60 damaged windows. Proposal/final recall coincides at multipliers 0.5/1.5/2.5: 39.69%/14.69%/49.38%, with recovery RMSE ratios 0.759/0.910/0.674. These tests target recorded references, not natural clean truth.''')
    figure(p,'process_q1_gain_stress','Complete-rule perturbation comparison. M0 is raw temporal; M1 uses log/gain temporal screening; M2/M3 add wavelength screening at temporal widths five/31. All share coherence safeguards; scale floors and cap-statistic treatment also differ. Left: repair recall. Right: repaired / untreated RMSE at injected positions. M3 precedes the boundary-consensus veto. These are recorded-reference perturbation tests.')

    p.h('3.2 Native-grid continuous surface and capped regions',2)
    p.p(r'''For a cell bounded by adjacent times and native wavelengths, let the fractional coordinates be a and b. Bilinear interpolation of the repaired values gives the required continuous surface:''')
    p.eq(r'a=\frac{t-t_i}{t_{i+1}-t_i},\qquad b=\frac{\lambda-\lambda_j}{\lambda_{j+1}-\lambda_j}.')
    p.eq(r'S=(1-a)(1-b)J_{ij}+a(1-b)J_{i+1,j}+(1-a)bJ_{i,j+1}+abJ_{i+1,j+1}.')
    p.p(r'''In Equations (3) and (4), the four weights are nonnegative and sum to one inside a cell. Therefore S matches every repaired node and remains within the four-corner value range. Adjacent cells agree along their shared edges, so the surface is continuous. Its first derivatives need not be continuous. It is not extrapolated outside the observed rectangle.

    Figures 4 and 5 show ten native-grid surfaces as $\log_{10}(1+J/I_*)$, using Equation (1)'s reference. Full repaired matrices define the model. Displays retain every fifth frame and eighth channel, endpoints/capped frames, repaired rows/columns and complete Na/K windows. Magenta cap flags use a fixed display level; latent peak heights remain unknown.''')
    figure(p,'result_q1_surfaces_1','Continuous recorded-domain spectra for A1–A5. Each panel uses its native time/wavelength coordinates and a shared log10(1+J/I*) scale. Magenta flags capped records at a display-marker level, without inferring uncapped peak heights. The full model retains every native node; display sampling preserves cap frames, repaired positions and Na/K windows.')
    figure(p,'result_q1_surfaces_2','Continuous recorded-domain spectra for A6–A10, with the same coordinates, shared scale and cap convention as Figure 4. Broad capped frames remain visible. The surfaces represent the repaired records within their observed domains and do not establish sub-sampling flame dynamics.')

    p.h('3.3 Matched temporal and wavelength block validation',2)
    p.p(r'''Random isolated omissions underestimate the difficulty of reconstructing an entire missing time interval. We therefore compare linear interpolation, shape-preserving piecewise cubic Hermite interpolation (PCHIP) [5] and singular value decomposition (SVD) projection with linearly interpolated factors on identical continuous blocks. Forty reference windows produce 720 outer gaps. Temporal gaps contain one, three or 11 frames; wavelength gaps contain three, nine or 25 channels near five designated wavelengths. The hidden block is excluded from fitting and scaling. SVD dimension is selected from 2, 4, 8 and 16 using two additional legal inner blocks. Retained observations are unchanged; only hidden SVD predictions are clipped to 0–65,535 for recorded-domain scoring.

    Figure 6 reports heat-averaged relative L2 errors and boundary diagnostics. The relative error divides the residual norm on the hidden nodes by the norm of their recorded reference values. The mean errors for one-frame gaps are 0.3153, 0.2881 and 0.3274 for linear, PCHIP and selected SVD, respectively. For three-channel wavelength gaps they are 0.0315, 0.0290 and 0.0293. At 25 channels, selected SVD is slightly lower (0.0741) than linear (0.0763) and PCHIP (0.0768). Temporal reconstruction is much harder, and the ranking changes with gap size. These errors target hidden records, including caps, rather than latent noiseless spectra.

    The conservative primary representation remains bilinear because it preserves the available nodes and creates no new within-cell extrema. PCHIP is a useful short-gap alternative; the experiments do not support a single universal interpolation winner. No natural saturated peak is assigned a quantitative extrapolated value. Under a clipping map, arbitrarily large latent intensities can yield the same capped record, so a finite upper estimate would require additional physical or calibration information.''')
    p.p(r'''For wavelength gaps, an additional ridge estimator predicts the log-intensity residual relative to the linear bridge. Its eight predictors are the two bracketing intensities and means over three bands on each side, of widths 5, 10 and 15 channels. Standardization and regression use only the other same-grid heats with equal heat weights, a scale floor of 10⁻⁶ and fixed penalty 0.01. The intercept is the source-weighted mean residual. The four evaluation windows and five designated band centers exactly match the interpolation tests. At widths 3/9/25, relative L2 error is 0.0214/0.0331/0.0423 versus 0.0315/0.0690/0.0763 for linear interpolation, with improvement in every heat at every width. Ridge predictions fill only hidden bands and are clipped to the recorded range. The experiment provides no uncapped peak truth.''')
    figure(p,'result_q1_lowrank_blocks','Q1 validation at the actual tested gap lengths. (a) Time gaps; (b) spectral gaps. Curves average within heat and then equally across ten heats. (c) Coincident proposal/final recall on 960 paired boundary perturbations, 320 per multiplier. (d) Boundary/interior counts: 53 proposals and 46 adopted repairs. Seven vetoed proposals retain their records. Injection references are not natural clean truth.')

    p.h('4 Question 2: Continuous Oxygen and Gas Signals')
    p.h('4.1 Nonnegative flow fitted through its integral',2)
    p.p(r'''Directly differentiating a counter that repeats and then jumps amplifies its sampling pattern. We parameterize oxygen flow as a nonnegative cubic B-spline and fit the corresponding cumulative curve. With nonnegative basis functions and coefficients, both nonnegative flow and monotone accumulated volume follow from the same representation:''')
    p.eq(r'q(t)=Q_s\sum_r\beta_r B_r(t),\quad \beta_r\geq0,\qquad \widehat C(t)=C(0)+\int_0^tq(s)\,ds.')
    p.p(r'''The numerical scale sC is the larger of 0.01 m3 and the median positive increment constructed from the retained counter input; Qs=sC/(0.5 s). This is a numerical scale, not an estimated sensor-noise standard deviation. Using the Huber loss with transition 1.345 [6], the fitted coefficients minimize''')
    p.eq(r'\frac{1}{|O|}\sum_{i\in O}\rho_{1.345}\!\left(\frac{\widehat C(t_i)-C_i}{s_C}\right)+\frac{\lambda}{2}\operatorname{mean}[(D_2\beta)^2].')
    p.p(r'''Equations (5) and (6) couple the nonnegative flow to the counter fit. Here O is the retained fitting set and D2 is the coefficient second-difference operator. Knot spacings of 5, 10 and 20 s and penalties 10−5, 10−3 and 10−1 are compared. Fits reaching the prescribed iteration limit are not accepted as converged candidates. During validation, hidden counter values do not enter the residuals or numerical scale; any full-grid initialization uses interpolation of retained inputs. The delivered curves use the selected parameterization and its analytic antiderivative, without an extra flow smoother that would break integral consistency. Table 14 lists the delivered settings.

    An outer validation hides 20 adjacent samples at each of four locations along the recorded time/frame axis (fractions 0.2, 0.4, 0.6 and 0.8). The integrated model selects its smoothing parameters from retained-data inner gaps; the linear baseline uses the same outer points. The integrated model's heat-averaged cumulative-volume RMSE is 3.545 m3 versus 3.618 m3 for linear interpolation (Table 3). A separate physical-curvature penalty with 5 s knots achieves 3.371 m3 under its own search budget. That sensitivity result does not measure the delivered curves or true instantaneous-flow accuracy. The counter fixes interval integrals; narrow pulses of increasing height can share the same integral, so peak flow requires additional smoothness assumptions.''')

    p.h('4.2 Gas reconstruction and exact positive-part integration',2)
    p.p(r'''Gas cleaning uses a 21-point median/MAD rule with threshold six and scale floor 0.05 m3/s. A candidate is repaired only if it is a short returning impulse: at most five points and no more than 3 s between the bracketing observations, with a nearby baseline return and sufficient separation from both endpoints. Persistent steps and the two unexplained tails are retained. The applied repair count in these ten heats is zero; candidate screening is not reported as successful removal of natural faults.

    A natural cubic smoothing spline with generalized cross-validation (GCV) [7] is fitted to each gas record. Nonnegativity and cumulative gas volume are then defined together:''')
    p.eq(r'\tilde g_g(t)=\max(0,s_g(t)),\qquad \tilde G_g(t)=\int_0^t\max(0,s_g(r))\,dr.')
    p.p(r'''Equation (7) defines the offline reconstruction, distinct from the online prediction. Integrating the untruncated spline would be inconsistent with the displayed nonnegative flow. Instead, polynomial segments are split at spline knots and real roots. The ordinary polynomial antiderivative is used only on positive segments. Across the 20 gas curves, the largest discrepancy from a separate 0.05 s trapezoidal integration is below 0.000773 m3. This tests the implementation of the integral, not the accuracy of the gas sensor.

    Gas smoothers are compared using the same routine outer gaps without fitting hidden target values. Table 3 also includes gaps centered on the two joint changes. For these gaps an offline split is located from the still-observed oxygen jump, using retained gas on both sides. Its error reduction covers only two independent events. Moving that split by 0.5 s substantially worsens recovery. The primary curves retain the unexplained changes; this pressure test does not determine their cause.''')
    rows=[['Oxygen counter: linear','3.618','m3'],['Oxygen: integrated nonnegative spline','3.545','m3'],
        ['Oxygen: physical curvature, 5 s knots','3.371','m3; separate sensitivity'],
        ['CO2: linear / PCHIP / GCV','0.0862 / 0.1010 / 0.0814','m3/s'],
        ['CO: linear / PCHIP / GCV','0.2079 / 0.2758 / 0.2108','m3/s'],
        ['A5 event: GCV / split','3.369 / 0.068; 7.743 / 0.755','CO2; CO, m3/s'],
        ['A7 event: GCV / split','3.226 / 0.046; 8.444 / 0.828','CO2; CO, m3/s']]
    p.table('Matched-gap RMSE against hidden recorded observations. Routine rows average ten heats. Event rows separately hide 20 frames at the A5/A7 joint changes and compare the gas spline with an offline oxygen-landmark split. Oxygen rows score cumulative volume.', ['Target and method','RMSE','Unit / interpretation'],rows,[7.5,3.9,3.2])
    p.p(r'''Figures 7 and 8 show the six requested curves for an ordinary-flow heat (A3) and the high-flow heat (A5): oxygen flow, oxygen volume, two gas flows and their two integrals. Raw oxygen and gas values are distinguished from fitted curves. A5 retains its late joint change. Appendix A supplies the remaining eight heat displays and all receiving-window totals, completing the ten-heat reconstruction.''')
    figure(p,'result_q2_six_6B03270','Six signals for A3 (6B03270). Light gray shows raw oxygen-volume and gas-flow observations; colored curves show fits and their integrals. Oxygen flow and volume share one spline. Gas integrals start at the first frame. In affected heat displays, green dashed vertical lines mark retained-tail sensitivity boundaries.')
    figure(p,'result_q2_six_6C02057','Six signals for high-flow A5 (6C02057), using the raw/fitted conventions of Figure 7. The green dashed line marks 376.0 s, the retained-tail sensitivity boundary. The unexplained joint change remains in the primary record; retaining it does not assign a physical cause.')

    p.h('4.3 Oxygen progress and gas relationships',2)
    p.p(r'''Figure 9 plots instantaneous gas flow and integrated volume against fitted oxygen progress, keeping time as the underlying parameter. The CO2-flow Pearson correlation with oxygen ranges from −0.199 to 0.249 across heats; the CO-flow range is 0.537–0.930. CO2 flow is generally nonmonotone and cannot be summarized by a universal positive linear dependence. In contrast, correlations with accumulated CO2 and CO volumes are 0.992–0.999 and 0.958–0.985. Both quantities accumulate as the process proceeds, so a high correlation is not independent evidence of a causal response or material balance.

    Where oxygen flow is positive, the chain rule gives a useful local interpretation:''')
    p.eq(r'\frac{d\tilde G_g}{d\widehat C}=\frac{\tilde g_g(t)}{q(t)},\qquad q(t)>0.')
    p.p(r'''Equation (8) shows that a lower gas-volume slope per unit oxygen can therefore reflect a higher oxygen rate as well as a change in gas flow. At oxygen plateaus the inverse progress mapping is not assumed unique; the parametric curve is retained. The CO fraction of the two recorded gas totals ranges from 63.80% to 72.68%. These fractions apply to the supplied observation windows and the stated gas units, rather than the complete unobserved production cycle.''')
    figure(p,'result_q2_progress_relations','Gas flow and accumulated receiver-window volume versus fitted oxygen progress for all ten heats. Curves remain time-parametric at plateaus. The high cumulative correlations describe common progress and do not validate a carbon–oxygen balance.')

    p.h('4.4 Receiver crossing times under different flow regimes',2)
    p.p(r'''For a reproducible flow-dependent timing estimate, define the event as the first recorded receiver CO2 crossing of 1 m3/s. The forecast is issued at 10 s and uses only the oxygen counter from 0 to 10 s. An intercept-inclusive ordinary least-squares slope gives the early oxygen rate. The onset time is measured from the first recorded frame, not as an additional waiting period after the issue time. We compare source-mean and source-median constants with an inverse-flow progress model:''')
    p.eq(r'\widehat t_{\mathrm{on}}=\frac{k_{\mathrm{on}}}{q_{\mathrm{early}}},\qquad k_{\mathrm{on}}\geq0.')
    p.p(r'''In Equation (9), for each held heat, nonnegative least squares fits the coefficient on the other nine records. Mean and median source onset times supply constant baselines. Inverse-flow MAE is 3.214 s, against 7.067/4.850 s for mean/median constants. All ten predictions occur after the 10 s issue time. Removing A5 from fitting and evaluation and repeating nine-heat validation gives 3.384 versus 1.806/1.694 s. Figure 10 shows the dependence on the sole high-flow heat; Table 15 reports both constants across thresholds.

    A descriptive fit to all ten heats gives kon=110.869 m3, yielding Table 4. It is distinct from the mean raw oxygen counter at crossing (116.930 m3) and the mean counter increment from the first frame (115.368 m3). Varying the crossing threshold from 0.5 to 5 m3/s changes the fitted progress scale from 103.526 to 143.494 m3. Reaching a higher gas threshold includes more reaction development; the event is not a pure tracer-arrival experiment.''')
    kon=rowof('onset_descriptive',threshold_m3_s=1.0)['k_on_m3']
    p.table('Descriptive first receiver-crossing scenarios from the all-ten fit at CO2=1 m3/s. The 3–6.5 m3/s cases interpolate across an unsampled flow regime.',
        ['Early oxygen flow (m3/s)','Onset time (s)','Support'],
        [[f'{q:g}',f'{kon/q:.1f}','Observed ordinary regime' if q==2.4 else ('Unsampled regime interpolation' if q<7.198 else ('Extrapolation; before issue time' if q==12 else 'Extrapolation'))] for q in [2.4,3,4,5,6.5,9,12]], [5.0,3.1,6.5])
    p.p(r'''Nine early rates span 1.999–2.512 m3/s; only A5 reaches 7.198 m3/s. No heat samples the intervening flow regime. The 9 and 12 m3/s cases are extrapolations. At 12 m3/s the 9.24 s descriptive onset precedes the 10 s issue time, so that entry cannot be interpreted as a future-event prediction issued at 10 s. At the same numerical threshold, CO crosses 48–67.5 s after CO2 in the nine ordinary heats and 2 s after it in A5. Reaction initiation, threshold development, transport, mixing and analyzer response remain combined in this event scale.''')
    figure(p,'result_q2_onset','Receiver CO2 threshold timing. (a) Measured first-10-s oxygen rates and the all-ten descriptive fit; the shaded early-flow interval contains no observed heat. A5 is the only high-flow heat. (b) Held-heat MAE for inverse flow and two constant baselines, including source-mean and source-median constants. A5 removal repeats fitting and evaluation on nine heats; Table 15 gives threshold sensitivity. Crossing time combines reaction development and downstream response.')

    p.h('4.5 Later oxygen-progress clock and identifiability',2)
    p.p(r'''A separate clock tests alignment later in the record, after enough history has accumulated. Define the available counter as the nondecreasing envelope of the raw oxygen record. For a receiver decision v and a positive progress shift k, map to an earlier optical state by''')
    p.eq(r'C^a(t)=\max_{r\leq t}C(r),\qquad u(v)=(C^a)^{-1}\{C^a(v-\tau_0)-k\}.')
    p.p(r'''The inverse in Equation (10) is the first-hit generalized inverse of a nondecreasing piecewise-linear counter. Duplicate levels are not collapsed in a way that interpolates through a plateau. For k=0, u(v)=v−τ₀ is defined directly. If the required history is absent, the pair remains missing; it is not clipped to the initial frame. Optical interpolation uses no right bracket later than the receiver decision. Under a constant rate on this same counter, the apparent difference reduces to τ₀+k/qᵃ.

    The comparison fixes a 686-dimensional instantaneous optical state: 683 log-spectrum values on a 1 nm PCHIP grid from 341 to 1023 nm, standardized within frame, plus its mean, standard deviation and capped-channel proportion. The grid uses τ₀ in {0,10,20,30} s and k in {0,50,100,150,250,400} m3. All candidates share the same 10,785 valid receiving targets. Three-fold grouped inner validation minimizes the equal-heat mean absolute error over both gases, scaled by each inner-training gas standard deviation (sample denominator n−1; floor 0.01 m3/s). An eight-component partial least-squares (PLS) responder [8] and a tree responder with the fixed budget in Section 5.1 use that same state. The clock itself uses oxygen, so this aligned-state comparison is not oxygen-free.

    Figure 11 and Table 5 show that alignment improves the tree responder relative to its own zero-clock control, from 3.448/12.662 to 3.034/10.704 m3/s for CO2/CO. However, oxygen alone is better on exactly this support. All ten tree folds select 20 s and 250 m3, but each inner 5%-near-optimal set contains six to 11 grid points; the PLS choices differ. Repetition of a grid minimizer therefore does not establish a uniquely identifiable physical delay. The onset coefficient and this later alignment parameter answer different statistical questions and are not combined.''')
    ck=[]
    for m,label in [('oxygen_same_support','Oxygen only'),('zero_state686','Tree, zero clock'),('state686','Tree, training-selected clock')]:
        ck.append([label,num(rowof('clock',model=m,evaluation='full',gas='CO2')['rmse']),num(rowof('clock',model=m,evaluation='full',gas='CO')['rmse'])])
    for m,label in [('zero_clock','PLS, zero clock'),('selected_clock','PLS, training-selected clock')]:
        ck.append([label,num(rowof('clock_pls',model=m,evaluation='full',gas='CO2')['rmse']),num(rowof('clock_pls',model=m,evaluation='full',gas='CO')['rmse'])])
    p.table('Later-clock diagnostic on the same 10,785 receiver targets. Heat-averaged RMSE is in m3/s; these scores use a different support and feature state from the complete H=0 model.', ['Responder / alignment','CO2 RMSE','CO RMSE'],ck,[8.4,3.1,3.1])
    figure(p,'result_q2_clock_profiles','Clock diagnostics using the same 686-dimensional optical state and 10,785 receiver targets. (a) Mean excess loss at the tested k and tau0 coordinates, without an interpolated loss field. (b) Candidates within 5% of each inner minimum; this is not a confidence interval. (c) Aligned-minus-zero-clock held-heat RMSE. Negative values favor alignment; broad near-optimal sets do not identify a unique physical delay.')
    p.p(r'''There is also a structural ambiguity. If a response is an unrestricted function of shifted progress, translating that function can compensate for a change in k and preserve the same output. Local delayed first-order fits near flow changes additionally mix transport, reaction and baseline-trend choices. Without an independently observed source signal or controlled tracer excitation, the data support predictive alignment and apparent onset timing, rather than a calibrated duct volume or a unique pure transport lag.''')

    p.h('5 Question 3: Causal Gas Soft Sensing and Heat Fusion')
    p.h('5.1 Raw-prefix optical features and input choices',2)
    p.p(r'''Q1 preserves broadband coherence and motivates brightness histories; Q2 supplies oxygen progress and tests alignment, which remains weaker than oxygen alone on that support (Section 4.5). Online features use raw prefixes, since centered Q1 repair and Q2 spline derivatives require future observations. Each of 41 adjacent 16 nm bins spanning 350–1006 nm averages its native-channel intensities. A trailing five-frame median filters each bin, initially padding with its first frame. Equally average the 41 filtered values, divide by $I_*$, floor at one and take the natural logarithm to define dimensionless brightness $\ell$. This empirical feature does not measure absolute temperature.

    At sampling interval $\Delta t=0.5\,\mathrm{s}$, brightness histories use exponential moving averages with time constants $T$ of 4, 20 and 60 s, and a fall from the running peak:''')
    p.eq(r'z_{T,i}=(1-\alpha_T)z_{T,i-1}+\alpha_T\ell_i,\qquad \alpha_T=1-e^{-\Delta t/T}.')
    p.eq(r'x_{b,i}=[z_{4,i},z_{20,i},z_{60,i},z_{20,i}-\max_{r\leq i}z_{20,r}].')
    p.p(r'''Equations (11) and (12) define the causal brightness state. The EMA starts at the first known brightness. These operations preserve the causal prefix: changing future frames cannot change earlier features. The optional oxygen slope q10 uses counter endpoints from the latest 10 s; before 10 s it uses the available interval from zero, and at zero it is defined as zero. The ordered candidate inputs are''')
    p.eq(r'x_5=[C/(1000\,\mathrm{m}^3),x_b],\qquad x_6=[x_b,C/(1000\,\mathrm{m}^3),q_{10}/(10\,\mathrm{m}^3/\mathrm{s})].')
    p.p(r'''Equation (13) fixes the input ordering. The six-input spectrum-only control uses 4 s and 20 s EMAs of three log contrasts, comparing 763–772 with 780–800 nm, 586–592 with 600–620 nm, and 900–1000 with 450–550 nm. A 95-input control additionally includes binned spectral shapes and process variables. Both controls use the same causal median. The oxygen-only control uses the same dimensionless counter scaling.

    Each gas uses histogram gradient-boosted trees (HGB) [9]: 150 iterations, learning rate 0.05, at most seven leaves, at least 50 samples per leaf and L2 regularization one. Early stopping is disabled; random_state is 20261126. Inputs are float32; predictions are clipped at zero. Equal-heat row weights are $N/(|\mathcal S|n_h^{\mathrm{train}})$, with source set $\mathcal S$, per-heat training count $n_h^{\mathrm{train}}$ under the current support, and total training count N. Equal-row controls use unit weights.''')

    p.h('5.2 Progress-matched reference and whole-heat validation',2)
    p.p(r'''Historical source-heat gas curves supply a second predictor. For each source, bin its nondecreasing oxygen counter to the nearest 5 m3 and smooth sums and counts with a Gaussian kernel of bandwidth 40 or 120 m3, truncated at five standard deviations. Their ratio gives gas, 20 s brightness and running-peak-drop reference curves. Retain grid points within 5 m3 of the source range and with denominator above 10⁻¹⁰. Linear interpolation reads the target's current progress; outside a source range its endpoint is used. The oxygen-range penalty increases with excursion; total optical mismatch and normalized weight need not be monotone.

    The source mismatch $D_h$ is the squared distance outside its oxygen range divided by (120 m3)². The optical weighting option adds squared differences in 20 s log brightness and running-peak drop, each divided by 0.8². The process-only option omits both optical differences. With source-reference values $m_{hg}$, normalized weights and the reference predictor are''')
    p.eq(r'\omega_h(t)=\frac{\exp[-D_h(t)/2]}{\sum_{s\in\mathcal S}\exp[-D_s(t)/2]}.')
    p.eq(r'M_g(t)=\sum_{h\in\mathcal S}\omega_h(t)m_{hg}(C^a(t)).')
    p.p(r'''Equations (14) and (15) form the source-reference predictor. The outer evaluation leaves out each complete heat. Within its other nine heats, three-fold grouped validation selects the bandwidth and whether to use optical weights. It minimizes the mean of the two gas macro-RMSE ratios, normalized by the inner five-input tree errors [10]. Source smoothing, model fitting and option selection exclude the outer heat. Equal loss favors the first declared option. Target gas never determines reference weights. Historical source records may contain their complete trajectories.

    The matched process mixture averages an equal-heat oxygen-only tree and a process-only reference. The optical half mixture averages the five-input tree and its selected reference. Both use fixed half weights. This tests the optical increment within a matched structure; a pure equal-heat oxygen tree separately checks whether fusion itself helps. Complete support has 13,589 receiving targets. A 5/6-input tree selector is an additional comparator.''')

    p.h('5.3 Complete-support errors and short-window volumes',2)
    p.p(r'''RMSE and R2 are computed within each test heat and averaged equally across ten heats. Whole-window volume error compares trapezoidal integrals of predictions and raw receiver observations on the native time grid. Both unexplained tails remain in primary training and scoring.''')
    p.eq(r'E_{V,hg}=\frac{|\int\hat g_{hg}(t)dt-\int g_{hg}(t)dt|}{\int g_{hg}(t)dt}.')
    p.eq(r'R_g=\frac{1}{K}\sum_{h=1}^{K}\sqrt{\frac{1}{n_h^{\mathrm{test}}}\sum_{i=1}^{n_h^{\mathrm{test}}}(\hat g_{hgi}-g_{hgi})^2}.')
    p.eq(r'e_{hg,w}(v)=\int_{v-w}^{v}[\hat g_{hg}(r)-g_{hg}(r)]\,dr,\quad R_{g,w}=\frac{1}{K}\sum_{h=1}^{K}\sqrt{\frac{1}{m_h}\sum_{v\in V_{h,w}}e_{hg,w}(v)^2}.')
    p.p(r'In Equations (17) and (18), $K=10$, $n_h^{\mathrm{test}}$ is the scored frame count and $V_{h,w}$ contains native window endpoints with a complete preceding $w$ seconds; $m_h$ counts those endpoints. Integrals use the native-grid trapezoidal rule. $R_g$ has units m3/s and $R_{g,w}$ has units m3. The complete-support counts differ from the cropped forecast experiment. Overlapping windows are not independent replicates.')
    V=pd.read_csv(HERE/'results/macro_metrics.csv')
    P=pd.read_csv(HERE/'results/per_heat_metrics.csv')
    W=pd.read_csv(HERE/'results/window_macro.csv')
    def vrow(protocol,model,gas):
        return V[(V.protocol==protocol)&(V.model==model)&(V.gas==gas)].iloc[0]
    rows=[]
    for model,label in [('oxygen','Equal-row oxygen tree'),('contrasts6','Spectral contrasts (6)'),('fusion95','Wide fusion (95)'),('selected_fusion','5/6-input tree selector')]:
        a=rowof('primary',model=model,gas='CO2');b=rowof('primary',model=model,gas='CO')
        rows.append([label,num(a['rmse']),num(b['rmse']),num(a['volume_error']*100,2),num(b['volume_error']*100,2)])
    M=pd.read_csv(REPLAY/'macro_metrics.csv')
    eq=M.query('H==0 and start==0 and model=="oxygen_tree"').set_index('gas')
    rows.append(['Equal-heat oxygen tree',num(eq.loc['CO2','rmse']),num(eq.loc['CO','rmse']),num(eq.loc['CO2','volume_error']*100,2),num(eq.loc['CO','volume_error']*100,2)])
    for model,label in [('process','Matched process mixture'),('fusion','Optical half mixture')]:
        a=vrow('full',model,'CO2');b=vrow('full',model,'CO')
        rows.append([label,num(a.rmse),num(b.rmse),num(a.volume_error*100,2),num(b.volume_error*100,2)])
    p.table('Complete H=0 outer evaluation. RMSE is in m3/s; heat-level volume errors are averaged as percentages. The first four controls use equal-row fitting; the final three use equal-heat fitting.', ['Model','CO2 RMSE','CO RMSE','CO2 volume %','CO volume %'],rows,[5.1,2.3,2.3,2.5,2.4])
    p.p(r'''Equation (16) measures whole-heat volume error; Equations (17) and (18) define the macro and window scores. Table 6 compares complete-support models. The optical half mixture yields CO2/CO macro RMSE 2.004/5.777 m3/s and macro R2 0.8544/0.8984. Matched process gives 2.195/6.053; pure equal-heat oxygen gives 2.182/6.009. Thus process fusion itself does not improve its tree. Optical fusion improves pointwise error in nine of ten heats for CO2 and seven for CO versus matched process. Volume error changes from 7.861%/9.060% to 6.265%/9.097%, retaining the CO disadvantage. Table 11 separates the fitted branches.

    For w=30 s in Equation (18), each heat is weighted equally. Optical, matched-process and 5/6-selector errors are 55.19/161.35, 62.05/172.76 and 58.06/171.73 m3 for CO2/CO. Optical fusion improves this measure in ten/eight heats; overlapping windows remain dependent. Figure 12 shows paired differences. Tables 12 and 13 retain full-support results alongside scoring-only tail omission and descriptive progress strata; neither changes training or mixture weights.''')
    figure(p,'result_q3_lowdim_comparison','Heat-wise optical-fusion minus matched-process RMSE. (a,b) Pointwise; (c,d) 30 s volume. Negative values favor optical fusion. Open diamonds identify A5; black diamonds are equal-heat means. All ten held heats and identical target support are retained. These reused-heat comparisons are developmental. Whole-heat CO volume error remains 9.097% versus 9.060% for matched process.')
    rows=[]
    for heat in [d['heat'] for d in N['data']]:
        a=P[(P.protocol=='full')&(P.model=='fusion')&(P.heat==heat)&(P.gas=='CO2')].iloc[0]
        b=P[(P.protocol=='full')&(P.model=='fusion')&(P.heat==heat)&(P.gas=='CO')].iloc[0]
        rows.append([heat,num(a.rmse),num(b.rmse),num(a.r2),num(b.r2),num(a.volume_error*100,1)+' / '+num(b.volume_error*100,1)])
    p.p(r'''Table 7 lists every held-heat optical-mixture result. Figure 13 shows A1 and high-flow A5, each excluded from fitting and reference selection. A5 lacks a comparable high-flow source heat when held out, and its two pointwise errors are slightly higher than the process controls. The spectral-contrast control has macro R2 0.5326/0.6002 and remains weaker than oxygen progress under this feature budget.''')
    p.table('Optical half mixture on all ten held heats. RMSE is in m3/s. Volume columns list CO2 / CO absolute relative error percentages.', ['Held heat','CO2 RMSE','CO RMSE','CO2 R2','CO R2','Volume %'],rows,[3.0,2.2,2.2,2.1,2.1,3.0])
    figure(p,'result_q3_oof_examples',"Outer predictions and signed 30 s volume errors for A1 and A5. Gray: observed; blue: optical fusion; dashed orange: matched process. Residual strips integrate prediction minus observation over [v−30,v] and start at 30 s, plotted at the window end. Dotted vertical lines mark A5's retained 376.0 s boundary. Target gas is used only for scoring.")

    p.h('5.4 Forecast lead and native-grid group transfer',2)
    p.p(r'''Elapsed-time controls assess shared progress. On complete H=0 support, equal-row time-only and oxygen-plus-time trees give CO2/CO RMSE 3.116/8.157 and 2.314/6.566 m3/s, versus 2.243/6.152 for equal-row oxygen. These comparisons do not isolate a causal oxygen effect.

    Figure 14 refits the two half-mixture architectures at H=0,10,...,60 s on the same 12,389 receiver targets v≥60 s. Each uses features at v−H with history initialized at the original first frame; all fitting and reference selection use source heats only. This cropped H=0 refit differs from complete support: optical RMSE is 2.059/6.006 m3/s, rising to 2.567/7.575 at H=60. Optical CO2 error is below matched process at all seven leads, but CO is worse at 60 s (7.575 versus 7.470). These predictive leads do not calibrate physical transport. The complete H=0 progress strata in Figure 14c,d show where the optical increment changes sign: both gases are worse below 500 and above 2500 m3. These strata use all 13,589 frames; the lead panels use 12,389 shared receiver targets.''')
    figure(p,'process_q3_horizons','Optical benefit depends on forecast lead and oxygen progress. (a,b) Seven structure-matched forecast refits, scored on the same 12,389 receiver targets v≥60 s; histories start at the first frame and each lead repeats source-only fitting/selection. CO is worse at H=60 s. (c,d) Optical-minus-process RMSE in four descriptive oxygen-counter strata on the separate complete H=0 support (13,589 frames). Positive values favor process. All panels average heat-level metrics equally; neither the strata nor connecting segments identify physical stages or transport lag.')
    p.p(r'''Group transfer trains on all 6B heats and tests 6C, then reverses the groups. Fitting/evaluation use receiver times at least 60 s; option selection uses source labels only. Table 8 shows optical fusion has higher CO2 error than matched process in both directions. CO worsens from 6B to 6C but improves in reverse. Native grids and heat prefixes define these groups; their hardware cause is unverified.''')
    rows=[]
    for domain,label in [('6B>6C','6B to 6C'),('6C>6B','6C to 6B')]:
        for model,label_model in [('process','Matched process mixture'),('fusion','Optical half mixture')]:
            a=vrow(domain,model,'CO2');b=vrow(domain,model,'CO')
            rows.append([label,label_model,num(a.rmse),num(b.rmse)])
    p.table('Whole-group transfer on common v≥60 s support. RMSE is in m3/s. Target-group labels enter final scoring only.', ['Source to target','Model','CO2 RMSE','CO RMSE'],rows,[3.6,5.2,2.9,2.9])

    p.h('5.5 Historical model fusion and new-heat inference',2)
    p.p(r'''For the 95-input control, averaging nine 150-round single-heat models gives CO2/CO RMSE 4.408/9.493 m3/s, versus 2.439/6.886 for pooled fitting. Appendix A reports the reduced-budget and equal-heat controls. The optical half mixture instead combines two complementary predictors with a fixed weight:''')
    p.eq(r'\hat g_g(t)=\frac{1}{2}\max(0,F_g(x_5(t)))+\frac{1}{2} M_g(t).')
    p.p(r'''Equation (19) fixes the mixture weights. Final fitting uses all ten source heats. Grouped internal selection chooses 40 m3 reference smoothing and optical weights. Both gas trees use equal-heat training. A new target supplies only its current and preceding spectra and oxygen counter. Historical reference gas curves are fixed after training. Prefix checks at lengths 1, 5, 21 and 101 match the corresponding full-record outputs exactly in all ten heats.

    When oxygen is unavailable, a spectrum-only entry computes six contrasts and calls its two fitted regressors. Across 13,589 frames its outputs match the spectral branch exactly and prefix checks pass; these verify implementation, while Table 6 gives held-heat spectral accuracy. All-data fitting adds no independent test observation. All ten heats have been reused during development, and whole-group transfer exposes deployment limits.''')

    p.h('6 Discussion and Conclusions')
    p.p(r'''Q1 combines coherence-aware screening with a node-preserving continuous surface. Same-grid ridge reduces 25-channel gap error from 0.0763 to 0.0423; temporal gaps remain harder. The boundary veto retains seven originals and leaves 46 repairs (Table 10).

    Q2 enforces oxygen flow–volume consistency and integrates nonnegative gas curves over the recorded receiver windows. Removing the only high-flow heat reverses the onset-model ranking. Reported crossing times and later predictive alignment therefore require their measured flow support and do not identify a unique transport mechanism.

    Optical history adds predictive information within the matched architecture: the fixed half mixture gives CO2/CO macro RMSE 2.004/5.777 m3/s. Pointwise and 30 s volume errors improve over matched process, but whole-heat CO volume, high-progress strata and group-transfer comparisons retain adverse results. The ten reused heats support a developmental comparison. Additional high-flow heats, calibrated spectra and independent source/receiver timing are needed to test transfer and transport interpretation.''')

    p.h('References')
    refs=json.loads((HERE/'sources/accepted_references.json').read_text(encoding='utf8'))
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt
    for ref in refs:
        p.p(f"[{ref['id']}] {ref['text']}")
        para=p.doc.paragraphs[-1];para.alignment=WD_ALIGN_PARAGRAPH.LEFT
        para.paragraph_format.space_after=Pt(4);para.paragraph_format.keep_together=True
        for run in para.runs:run.font.size=Pt(10)

    p.h('Appendix A Additional Heat Reconstructions and Totals',page=True)
    p.p(r'''The receiver observation windows and curve definitions are identical to Section 4. Figure 15, Figure 16, Figure 17, Figure 18, Figure 19, Figure 20, Figure 21 and Figure 22 give the remaining eight heat displays. Together with Figure 7 and Figure 8 they provide all ten sets of six signals. Table 9 lists the corresponding terminal integrals. The totals integrate the fitted nonnegative gas curves on the recorded receiving window and include the retained tails.''')
    rows=[]
    for r in N['totals']:
        rows.append([r['heat'],num(r['C_m3'],1),num(r['G_co2_m3'],1),num(r['G_co_m3'],1),num(r['CO_share_of_two_gases']*100,2)])
    p.table('End-of-window reconstructed oxygen and gas volumes. Gas units follow the problem statement; no independent material-balance validation is claimed.', ['Heat','Oxygen (m3)','CO2 (m3)','CO (m3)','CO fraction %'],rows,[3.0,2.8,3.0,3.0,2.8])
    flags=pd.read_csv(HERE/'results/q1_resolved_seven.csv')
    p.p(r'''The Q1 stress variants are complete rules. M0 uses raw intensity, a nine-frame temporal window and MAD floor 1; capped values participate in its robust statistics but remain protected against replacement. M1 uses log(1+I), frame-gain removal, nine-frame temporal screening, floor 0.005 and exclusion of capped values from robust statistics. M2 and M3 retain these log/gain conventions and add a seven-channel wavelength criterion, with temporal widths five and 31. All four share the at-least-25% broad-frame protection and same-sign neighboring-channel safeguard. Their comparison does not isolate one transformation.

    Narrow-channel interior perturbations use recorded reference intensities 100–16,000; boundary references satisfy 100<I<15,000. The paired boundary test uses 320 unique positions, each under three multipliers, for 960 node interventions in 60 damaged windows. These are repeated interventions on recorded references, not 960 independent heats or independent natural faults. Table 10 lists the seven vetoed proposals; the other 46 adopted repairs are counted in Table 1.''')
    p.p(r'Table 10 records the seven vetoed temporal replacements. Each adopted value is the supplied original record. For a contiguous candidate run, the bridge joins its nearest retained channels. The ridge diagnostic uses six context entries at offsets 1, 2 and 4 channels from the two run edges; the outermost entry is clipped at an axis boundary. Its log-residual model is trained on the other same-grid heats with equal aggregate heat weights, a scale floor of 10⁻⁸ and penalty 0.01. Both context estimates are at least as close to the record as to its proposed replacement in absolute log-intensity distance. The action is fixed by this processing rule without asserting a noiseless natural intensity.')
    p.table('Closed boundary decisions. Adopted values retain the original record; rejected values are the temporal replacement proposals. Intensities use the supplied numerical scale.', ['Heat','Time (s)','Wavelength (nm)','Adopted record','Rejected repair'],
        [[r.heat,f'{r.time_s:.1f}',f'{r.wavelength_nm:.3f}',f'{r.original:.1f}',f'{r.proposed:.1f}'] for r in flags.itertuples()], [3.2,2.2,3.4,2.8,3.0])
    for r in N['data']:
        if r['attachment'] in [3,5]:continue
        figure(p,'result_q2_six_'+r['heat'],f"Six continuous signals for A{r['attachment']} ({r['heat']}). The raw/fitted distinction, receiver timeline, nonnegative flow and integral definitions are the same as Figure 7. The complete recorded window is retained.")

    p.h('A.1 Fitted branches and scoring sensitivity',2)
    p.p(r'''Table 11 scores the branches actually used in each outer fold, including its source-selected historical reference. These are complete H=0 fits on 13,589 frames. The optical mixture improves pointwise RMSE over either optical component, while the process mixture is slightly worse than its pure tree. The optical mixture does not minimize every whole-heat volume metric. Within each reported outer fold, the components and half weights are fixed before scoring. Reuse of these heats during development still limits external validity.''')
    WM=pd.read_csv(REPLAY/'window_macro.csv')
    component_names=[('oxygen_tree','Equal-heat oxygen tree'),('process_reference','Selected process reference'),
        ('process_mix','Matched process mixture'),('five_tree','Five-input optical tree'),
        ('optical_reference','Selected optical reference'),('optical_mix','Optical half mixture')]
    def component(model,gas):
        return M.query('H==0 and start==0 and model==@model and gas==@gas').iloc[0]
    def window30(model,gas):
        return WM.query('H==0 and start==0 and window_s==30 and model==@model and gas==@gas').volume_rmse_m3.item()
    rows=[]
    for model,label in component_names:
        a=component(model,'CO2');b=component(model,'CO')
        rows.append([label,num(a.rmse),num(b.rmse),num(100*a.volume_error,2)+' / '+num(100*b.volume_error,2),
            num(window30(model,'CO2'),2)+' / '+num(window30(model,'CO'),2)])
    p.table('As-used complete-support branches. Point RMSE is in m3/s. The final columns give CO2 / CO mean absolute relative whole-heat volume error (%) and 30 s volume RMSE (m3).',
        ['Branch or mixture','CO2 RMSE','CO RMSE','Volume %','30 s volume'],rows,[5.0,2.0,2.0,2.8,2.8])
    p.p(r'''For the 95-input expert control, nine 17-round single-heat models yield CO2/CO RMSE 4.690/12.305 m3/s; equal-heat pooled 150-round fitting yields 2.402/6.824. Together with the equal-row pooled and full-budget expert results in Section 5.5, these comparisons favor pooling within this control rather than simple expert averaging.

    Table 12 changes scoring support only: A5 times at or after 376.0 s and A7 times at or after 717.5 s are omitted, removing 23 and 120 frames. Training, source selection and every stored prediction stay fixed. The 13,589-frame result remains primary. This calculation describes tail sensitivity without diagnosing either tail as faulty. The CO whole-heat-volume disadvantage remains under both scoring supports.''')
    SM=pd.read_csv(DIAG/'scoring_macro.csv')
    rows=[]
    for scope,label,frames in [('complete','Full window',13589),('tails_omitted_scoring_only','Tails omitted in scoring',13446)]:
        for model,model_label in [('process_mix','Matched process'),('optical_mix','Optical mixture')]:
            z=SM[(SM.support==scope)&(SM.model==model)].set_index('gas')
            rows.append([label,model_label,str(frames),num(z.loc['CO2','rmse'])+' / '+num(z.loc['CO','rmse']),
                num(100*z.loc['CO2','volume_error'],2)+' / '+num(100*z.loc['CO','volume_error'],2),
                num(z.loc['CO2','window30_rmse_m3'],2)+' / '+num(z.loc['CO','window30_rmse_m3'],2)])
    p.table('Frozen-prediction scoring sensitivity. Each paired cell is CO2 / CO. RMSE: m3/s; whole-heat volume: %; 30 s volume RMSE: m3. All scores average heat-level metrics equally.',
        ['Scoring support','Model','Frames','Point RMSE','Volume %','30 s volume'],rows,[3.1,2.7,1.5,2.4,2.3,2.6])
    p.p(r'''Table 13 partitions the available raw oxygen counter into descriptive strata; the cutpoints are not inferred physical stages or endpoints. Optical fusion is worse in the lowest and highest strata for both gases. For CO at C≥2500 m3, it improves only three of ten heats on full support and four after tail omission. No progress-dependent weighting or fallback is fitted from these outer-test differences.''')
    ST=pd.read_csv(DIAG/'strata_macro.csv')
    rows=[]
    for scope,band,label in [('complete','C<500','C<500'),('complete','500<=C<1500','500≤C<1500'),
        ('complete','1500<=C<2500','1500≤C<2500'),('complete','C>=2500','C≥2500'),
        ('tails_omitted_scoring_only','C>=2500','C≥2500; tails omitted')]:
        z=ST[(ST.support==scope)&(ST.stratum==band)].set_index(['model','gas'])
        rows.append([label,int(z.loc[('process_mix','CO2'),'frames']),
            num(z.loc[('process_mix','CO2'),'rmse'])+' / '+num(z.loc[('optical_mix','CO2'),'rmse']),
            num(z.loc[('process_mix','CO'),'rmse'])+' / '+num(z.loc[('optical_mix','CO'),'rmse'])])
    p.table('Progress-stratum macro RMSE (m3/s). Each error cell is matched process / optical mixture; every stratum includes all ten heats. C is in m3. Tail omission changes only the highest-stratum count.',
        ['Oxygen stratum','Frames','CO2: process / optical','CO: process / optical'],rows,[5.0,1.8,3.9,3.9])

    p.h('A.2 Delivered oxygen settings and onset baselines',2)
    O=pd.read_csv(DIAG/'oxygen_settings.csv')
    p.p(r'''Table 14 gives the selected coefficient-difference oxygen parameterization applied to the current ten records. The residual column measures cumulative-counter fit, not hidden-gap error, true instantaneous-flow error or physical peak-flow accuracy.''')
    p.table('Delivered oxygen reconstruction settings and cumulative-counter fit RMSE.',
        ['Heat','Knot spacing (s)','Penalty','Counter fit RMSE (m3)'],
        [[r.heat,f'{r.spacing_s:g}',f'{r.penalty:g}',num(r.cumulative_fit_rmse_m3)] for r in O.itertuples()], [3.4,3.4,3.0,4.8])
    ON=pd.read_csv(DIAG/'onset_macro.csv');rows=[]
    for threshold in [.5,1.,2.,3.,5.]:
        for scope,label in [('all10','All ten'),('ordinary9','A5 removed; refit')]:
            z=ON[(ON.threshold==threshold)&(ON.support==scope)].set_index('model')
            rows.append([f'{threshold:g}',label,num(z.loc['inverse_flow','absolute_error']),
                num(z.loc['mean_constant','absolute_error']),num(z.loc['median_constant','absolute_error'])])
    p.p(r'''Table 15 retains both constant comparators: the source-heat mean and the MAE-relevant source-heat median. Every prediction uses only source event labels; the held heat supplies its first-10-second oxygen slope. Removing A5 excludes it from both fitting and evaluation and repeats the nine-heat procedure. Threshold changes define different receiver events, not repeated estimates of a unique physical transport lag.''')
    p.table('Held-heat first-crossing MAE (s) under five CO2 thresholds (m3/s). Mean and median constants are fitted separately within each training set.',
        ['Threshold','Heat support','Inverse flow','Mean constant','Median constant'],rows,[2.0,4.2,2.8,2.8,2.8])

    p.h('Appendix B Software and Complete Computational Source',page=True)
    p.h('B.1 Software and execution',2)
    versions={n:importlib.metadata.version(n) for n in ['numpy','scipy','pandas','scikit-learn','joblib','pywin32']}
    p.p(r'The numerical calculations use Python '+sys.version.split()[0]+', '+', '.join(n+' '+v for n,v in versions.items())+'. MATLAB R2026b draws and exports all scientific figures. Microsoft Excel 16.0 reads the binary workbooks, and Microsoft Word 16.0 exports the editable manuscript to PDF. No code below requires modifying the original workbooks.')
    p.p(r'''Complete scientific source and configuration files follow with project-relative names. Python computes numerical results; MATLAB draws saved CSV/MAT inputs. Current ten-heat routines use competition/data/derived/B_2026_updated_20261126/index.json. plot_iteration.m draws saved CSV data or re-exports recorded MATLAB figures without refitting the numerical models. The historical oxygen selection routine retains its original configuration; oxygen_replay.py applies its selected settings to current records. Its all entry creates a new output directory, whereas its smoke entry is not the complete reconstruction.

    Entry safety differs across programs. fusion_v2.py writes fixed files in its own results directory; q1_boundary_resolution.py writes fixed repaired MAT/results files. Default prepare_paper_data.py and prepare_figures_v3.py rewrite fixed figure inputs; prepare_figures_v3.py --check is read-only. audit_inputs.py reads workbooks without editing them but rewrites derived NPZ/index files. These fixed writers require an isolated project copy preserving their project-relative data, selected-parameter files, local helpers and result dependencies; changing the shell working directory alone does not relocate paths based on __file__. reproduce_integration.py accepts a new --name for its guarded integration entries. No universal --output option is implied.

    For the lead/component study, run .venv/Scripts/python.exe -B -u competition/paper/full10_final_draft_20261129/src/replay_leads_v4.py --mode full --output competition/paper/full10_final_draft_20261129/runs/NEW_RUN from the project root. The named output directory must not exist. This entry imports numerical functions without calling the inherited fixed writer and requires the recorded feature cache, updated input index and frozen reference implementation. It saves precise frame predictions, source choices and scores. prepare_diagnostics_v4.py --replay PATH --output NEW_DIRECTORY computes scoring-only tail/stratum and event tables, refusing an existing output directory. plot_horizons_v4.m consumes its horizon_metrics.csv in MATLAB. plot_final_figures.m re-exports saved MATLAB figures with the final unit labels and layout while preserving plotted numerical arrays. Other figure inputs/layouts follow prepare_figures_v3.py and plot_figures_v3.m with their original dependencies.

    audit_reconstruction_final.py reproduces the ten-heat spectral repairs, oxygen curves and gas integrals in a new output directory. replay_validation_final.py reruns the spectral-block and counter-gap experiments through the retained numerical functions without invoking their fixed-path writers. audit_raw_workbooks_final.py compares raw workbook cells with the derived arrays through a read-only Excel instance. refine_raw_legend_final.m places the two optical-context legends below their axes without changing their plotted arrays. These checks reproduce existing evidence and do not add independent test heats.

    The input-update listing uses project-relative captured-workbook/output bindings; its numerical parsing matches all seven current Attachment-1 arrays. Workbooks are not repeated as source code. Authentic executable paths/comments, complete local helpers and configurations are preserved. Q1 applies q1_boundary_resolution.py after screening. The code listings specify the actual computation; no routine requires editing original workbooks.''')
    p.h('B.2 Complete source listings',2)
    manifest=json.loads((HERE/'evidence/scientific_source_closure.json').read_text(encoding='utf8'))
    for i,e in enumerate(manifest['entries'],1):
        p.source(f"B.2.{i} {e['source']}",(HERE/e['public']).read_text(encoding='utf-8-sig'))
    assert p.eqn==len(p.math_bank),'Numbered equation bank not fully consumed'
    path=p.save(name)
    print(json.dumps(dict(path=str(path),numbered_equations=p.eqn,figures=len(p.figs),tables=len(p.tables),source_files=len(manifest['entries'])),ensure_ascii=False))

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--name',default='Bapmcm26308942.docx');args=a.parse_args();build(args.name)
