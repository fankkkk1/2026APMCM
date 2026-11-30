"""Apply evidence-reviewed, numerically equivalent final wording and notation."""
from pathlib import Path
import difflib
import json

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]
BASE=ROOT/'competition/paper/full10_sixth_draft_20261128'

def main():
    path=HERE/'src/paper_content.py';original=(BASE/'src/paper_content.py').read_text(encoding='utf8')
    s=original.replace('Build the sixth English draft','Build the final English draft')
    s=s.replace('full10_sixth_paper_20261128','full10_final_paper_20261129')
    s=s.replace("REPLAY=ROOT/'competition/paper/full10_fourth_draft_20261128/runs/full_01'", "REPLAY=HERE/'runs/full_replay_final'")
    edits=[
        ('Figures 4 and 5 display all ten surfaces on their own wavelength grids. Intensity is shown as log10(I+1) to expose the time evolution across its large dynamic range. The surface labels use log10(1+J/I*) with the same I*=1 convention as Equation (1). The full repaired matrices define the model. Surface display sampling keeps every fifth frame and eighth channel, together with endpoints, all capped frames, repair rows and columns, and the complete Na/K feature windows. Magenta markers identify capped observations. Their plotted level is a marker convention, not an inferred peak height.',
         'Figures 4 and 5 show all ten native-grid surfaces as $\\log_{10}(1+J/I_*)$, using the same intensity reference as Equation (1). The full repaired matrices define the model. Display sampling keeps every fifth frame and eighth channel, all endpoints and capped frames, repaired rows and columns, and complete Na/K windows. Magenta markers locate capped records at a fixed display level; their latent peak heights remain unknown.'),
        ('Q1\'s broadband coherence motivates brightness histories, while Q2 motivates oxygen progress and cautions against treating an apparent lag as calibrated transport. Neither establishes an optimal prediction lead. Online features are recomputed from raw prefixes without centered Q1 repair or offline Q2 derivatives. Within 350–1006 nm, 41 adjacent 16 nm bins collect native-channel mean intensities. Each uses a trailing five-frame median, padding initially with the first known frame. The mean bin intensity is divided by I*, floored at one and logged to form dimensionless brightness ℓ, an empirical feature rather than an absolute temperature.',
         'Q1\'s continuous reconstruction preserves broadband coherent changes and motivates brightness histories; Q2 supplies oxygen progress and tests predictive time alignment. The alignment comparison in Section 4.5 is retained even though oxygen alone performs better on that support. Online features are computed from raw prefixes, because centered Q1 repair and Q2 spline derivatives require future observations. Within 350–1006 nm, each of 41 adjacent 16 nm bins first averages its native-channel intensities. A trailing five-frame median is applied separately to each bin, initially padding with the first known frame. The 41 filtered bin values are then averaged equally. Dividing this arithmetic mean by $I_*$, flooring it at one and taking its natural logarithm gives dimensionless brightness $\\ell$; it is an empirical feature rather than an absolute temperature.'),
        ('Brightness histories use exponential moving averages with time constants 4, 20 and 60 s and a fall relative to the previously attained running peak:',
         'At sampling interval $\\Delta t=0.5\\,\\mathrm{s}$, brightness histories use exponential moving averages with time constants $T$ of 4, 20 and 60 s, and a fall from the running peak:'),
        (r'\alpha_T=1-e^{-0.5/T}',r'\alpha_T=1-e^{-\Delta t/T}'),
        (r'x_5=[C/1000,x_b],\qquad x_6=[x_b,C/1000,q_{10}/10].',
         r'x_5=[C/(1000\,\mathrm{m}^3),x_b],\qquad x_6=[x_b,C/(1000\,\mathrm{m}^3),q_{10}/(10\,\mathrm{m}^3/\mathrm{s})].'),
        ('The oxygen-only control uses C/1000.',
         'The oxygen-only control uses the same dimensionless counter scaling.'),
        (r'$N/(|\mathcal S|n_h)$',r'$N/(|\mathcal S|n_h^{\mathrm{train}})$'),
        (r'$n_h$ counts that heat\'s training rows',r'$n_h^{\mathrm{train}}$ counts that heat\'s training rows'),
        (r'\frac{1}{n_h}\sum_{i=1}^{n_h}',r'\frac{1}{n_h^{\mathrm{test}}}\sum_{i=1}^{n_h^{\mathrm{test}}}'),
        ('$n_h$ is the scored frame count',r'$n_h^{\mathrm{test}}$ is the scored frame count'),
        ('spectra and oxygen with source-fitted tree/reference predictors. Target gas enters scoring only; offline repairs and derivatives are not online inputs.',
         'spectra and oxygen with source-fitted tree/reference predictors. Target gas enters scoring only; centered offline repairs and spline derivatives are excluded from online inputs.'),
        ('The gas records retain the problem\'s stated volumetric-flow unit, m3/s; oxygen volume is in m3. Their absolute scale has not been reconciled by an independent carbon–oxygen balance. Consequently, reported gas totals are receiving-window integrals under the stated unit convention. They are not presented as a verified mass balance or silently reinterpreted as concentrations.',
         'Although the source labels call the gas variables concentrations, the problem explicitly defines them as instantaneous volume flows in m3/s; oxygen volume is in m3. We follow that definition. Reported gas totals are integrals over the receiving window, and their absolute scale has not been independently reconciled by a carbon–oxygen balance.'),
    ]
    # Handle the training-count prose using a plain substring to preserve its apostrophe.
    edits=[e for e in edits if 'counts that heat' not in e[0]]
    edits.append(("$n_h$ counts that heat's training rows", "$n_h^{\\mathrm{train}}$ counts that heat's training rows"))
    log=[]
    for old,new in edits:
        if old not in s:raise ValueError('Expected source passage not found: '+old[:100])
        s=s.replace(old,new);log.append(dict(before=old,after=new,classification='Equivalent notation or evidence-grounded clarification; no changed fit.'))
    # Keep the dimensional sampling convention in the principal symbol table.
    s=s.replace("(r'H,R_g','Forecast lead and heat-macro RMSE','s; m3/s')", "(r'H,\\Delta t,R_g','Forecast lead, sample interval and heat-macro RMSE','s; s (0.5); m3/s')")
    # Bind the actual new safe replay and plotting entry in the scientific appendix.
    s=s.replace('competition/paper/full10_fourth_draft_20261128/src/replay_leads_v4.py --mode full --output competition/paper/full10_fourth_draft_20261128/runs/NEW_RUN',
        'competition/paper/full10_final_draft_20261129/src/replay_leads_v4.py --mode full --output competition/paper/full10_final_draft_20261129/runs/NEW_RUN')
    s=s.replace('plot_horizons_v4.m consumes its horizon_metrics.csv in MATLAB.',
        'plot_horizons_v4.m consumes its horizon_metrics.csv in MATLAB. plot_final_figures.m re-exports saved MATLAB figures with the final unit labels and layout while preserving plotted numerical arrays.')
    path.write_text(s,encoding='utf8')
    (HERE/'evidence/final_text_changes.json').write_text(json.dumps(log,indent=2,ensure_ascii=False),encoding='utf8')
    diff=''.join(difflib.unified_diff(original.splitlines(True),s.splitlines(True),fromfile='sixth/paper_content.py',tofile='final/paper_content.py'))
    (HERE/'evidence/final_text.diff').write_text(diff,encoding='utf8')
    print('Applied',len(log),'reviewed wording/notation revisions')

if __name__=='__main__':main()
