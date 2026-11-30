# Supporting material for Bapmcm26308942

Companion to the complete English paper Bapmcm26308942.pdf. The paper is supplied
separately, including its software/source appendix. This archive contains the
74 scientific source/configuration files listed in Appendix B (9,400 lines),
the 22 final MATLAB figures as PNG/PDF/native FIG, fitted model parameters,
computed result tables, and derived curves/predictions. SOURCE_INDEX.json binds
the exact source bytes to the paper. MANIFEST.sha256.json binds all package files.

## Directory layout

Original project-relative paths are retained. Folder names containing earlier
draft dates identify the actual computational source locations cited by the
final paper; no earlier manuscript is included. Final results and parameter
tables are under competition/paper/full10_final_draft_20261129/. The additional
tables under competition/support_results/ omit complete raw observation columns;
PACKAGE_CONTENTS.json records their source hashes and the exact column removal.
The native MATLAB FIG files contain the saved plotted objects/data for the final
figures. SVG duplicates and unrelated candidate figures are not included.

## Inputs and prerequisites

Original contest attachments are deliberately excluded, as are raw numerical
copies and feature/intermediate caches. The supplied index.json contains only
input locations/hashes. Full numerical reruns require the user's original ten
attachments, including the replacement Attachment 1 with gas measurements, and
the original preprocessing steps. competition/src/b/audit_inputs.py reads the
ten original XLSB files; competition/src/b/full_data_update.py parses the
replacement first heat. The latter writes its captured parsing output under
full10_first_draft_20261127/input_replay/derived. Restore the corresponding
heat_6B03205.npz at the updated index location before loading all ten heats.
The other nine inputs use the B_2026 paths in the supplied updated index.
Each restored input must satisfy the recorded index hash; do not bypass checks.

The excluded Q3 feature cache is constructed by cache_data() in
competition/research/b_deep5h_20261126/src/common.py, after the indexed heat
inputs are restored and its results directory exists. The final replay entry
additionally checks the frozen feature-cache and implementation hashes. Restore
these prerequisites before invoking replay_leads_v4.py; this archive does not
claim to run a complete data-dependent study without the original inputs.
Historical plot/validation entries may require earlier fitted intermediates
listed in their code. The supplied final FIG files can be opened/re-exported
directly in MATLAB without rebuilding those historical intermediates.

Use an isolated extracted project copy for numerical execution. Several original
entry points write fixed project-relative outputs; changing the shell directory
does not relocate paths based on __file__. Do not run them against reviewed or
original workbooks. A new --output is supported only where explicitly declared.
The small public competition/config.json is a root marker; private submission
configuration and identity information are not part of the archive.

## Recorded software

Python 3.12.16; numpy 2.5.5; scipy 1.18.1; pandas 2.3.3; scikit-learn 1.9.1;
joblib 1.6.0; pywin32 312; MATLAB R2026b; Microsoft Excel/Word 16.0.
requirements-modeling.in and requirements-modeling.lock.txt document the recorded
environment. No environment, installer or software binary is supplied.
Python computes numerical results; all scientific figure drawing/export uses
MATLAB. The final fitted model uses all ten developmental heats and is not an
additional independent validation result.
