function verify_role_matlab
% Synthetic environment fixture only; all drawing and export run in MATLAB.
root = fileparts(fileparts(mfilename('fullpath')));
addpath(fullfile(root, 'utils'));
folder = fullfile(root, 'setup_validation', 'artifacts', 'roles');
if ~isfolder(folder)
    mkdir(folder);
end
rng(2026, 'twister');
matrix = [3 1; 1 2];
rhs = [9; 8];
solution = matrix \ rhs;
residual = norm(matrix * solution - rhs);
assert(residual < 1e-12);
inputTable = readtable(fullfile(folder, 'python_to_matlab.csv'));
assert(height(inputTable) == 101);
assert(max(abs(inputTable.y - inputTable.x.^2)) < 1e-12);
writetable(table(inputTable.x, inputTable.x.^2, 'VariableNames', {'x', 'y'}), ...
    fullfile(folder, 'matlab_to_python.csv'));
fig = figure('Visible', 'off');
cleanupFigure = onCleanup(@() close(fig));
style = apply_publication_style(fig, "zh", "report");
ax = axes(fig, 'Position', [0.14 0.18 0.80 0.73]);
plot(ax, inputTable.x, inputTable.y, 'LineWidth', 1.2);
xlabel(ax, '合成输入 x');
ylabel(ax, '响应 y');
title(ax, 'MATLAB 出图验证');
box(ax, 'off');
outputs = export_publication_figure(fig, string(fullfile(folder, 'matlab_plot')), 300);
exportgraphics(fig, fullfile(folder, 'matlab_plot.pdf'), 'ContentType', 'vector');
savefig(fig, fullfile(folder, 'matlab_plot.fig'));
products = ver;
names = string({products.Name});
optional = ["Optimization Toolbox", "Statistics and Machine Learning Toolbox", ...
    "Symbolic Math Toolbox", "Global Optimization Toolbox", "Econometrics Toolbox", ...
    "Deep Learning Toolbox", "Image Processing Toolbox", "Parallel Computing Toolbox"];
report = struct('status', 'PASS', 'scope', 'Synthetic environment verification only', ...
    'version', version, 'products', names, 'optional_not_installed', optional(~ismember(optional,names)), ...
    'linear_solve', solution', 'linear_residual', residual, ...
    'data_roundtrip', true, 'figure_engine', 'MATLAB', 'font', style.font, 'outputs', outputs);
fid = fopen(fullfile(folder, 'matlab_role_check.json'), 'w', 'n', 'UTF-8');
assert(fid ~= -1);
cleanupFile = onCleanup(@() fclose(fid));
fprintf(fid, '%s', jsonencode(report, 'PrettyPrint', true));
disp(jsonencode(report, 'PrettyPrint', true));
end
