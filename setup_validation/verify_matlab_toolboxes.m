% Synthetic smoke tests for the four explicitly requested MATLAB toolboxes.
% These fixtures are environment checks, not competition modeling results.
projectRoot = fileparts(fileparts(mfilename('fullpath')));
outputDir = fullfile(projectRoot, 'setup_validation', 'artifacts', 'toolboxes');
if ~isfolder(outputDir)
    mkdir(outputDir);
end

report = struct;
report.timestamp = char(datetime('now', 'TimeZone', 'Asia/Shanghai', ...
    'Format', 'yyyy-MM-dd''T''HH:mm:ssXXX'));
report.version = version;
report.release = version('-release');
report.matlabroot = matlabroot;
report.products = ver;
names = {'Optimization Toolbox', ...
    'Statistics and Machine Learning Toolbox', ...
    'Global Optimization Toolbox', 'Symbolic Math Toolbox'};
features = {'Optimization_Toolbox', 'Statistics_Toolbox', ...
    'GADS_Toolbox', 'Symbolic_Toolbox'};
functions = {'linprog', 'fitlm', 'patternsearch', 'sym'};
tests = repmat(struct('product', '', 'feature', '', 'license_test', false, ...
    'function_path', '', 'passed', false, 'details', struct, ...
    'error_identifier', '', 'error_message', ''), 1, numel(names));

for k = 1:numel(names)
    tests(k).product = names{k};
    tests(k).feature = features{k};
    tests(k).license_test = logical(license('test', features{k}));
    tests(k).function_path = which(functions{k});
    try
        assert(any(strcmp({report.products.Name}, names{k})), ...
            'ToolboxVerification:ProductMissing', 'Product missing from ver.');
        assert(~isempty(tests(k).function_path), ...
            'ToolboxVerification:FunctionMissing', 'Toolbox function not found.');
        switch k
            case 1
                opts = optimoptions('linprog', 'Display', 'none');
                [solution, objective, exitflag] = linprog([-1; -2], ...
                    [1 1], 4, [], [], [0; 0], [], opts);
                assert(exitflag > 0 && abs(objective + 8) < 1e-8 && ...
                    norm(solution - [0; 4], Inf) < 1e-8, ...
                    'ToolboxVerification:IncorrectLP', 'LP solution mismatch.');
                tests(k).details = struct('solution', solution, ...
                    'objective', objective, 'exitflag', exitflag);
            case 2
                predictor = (-3:3)';
                response = 2 + 3 * predictor;
                fitted = fitlm(predictor, response);
                coefficients = fitted.Coefficients.Estimate;
                assert(norm(coefficients - [2; 3], Inf) < 1e-10, ...
                    'ToolboxVerification:IncorrectRegression', ...
                    'Regression coefficients mismatch.');
                tests(k).details = struct('coefficients', coefficients, ...
                    'rmse', fitted.RMSE);
            case 3
                opts = optimoptions('patternsearch', 'Display', 'off', ...
                    'UseParallel', false);
                [solution, objective, exitflag] = patternsearch( ...
                    @(x) sum(x.^2), [3 -4], [], [], [], [], ...
                    [-5 -5], [5 5], [], opts);
                assert(exitflag > 0 && objective < 1e-8, ...
                    'ToolboxVerification:IncorrectSearch', ...
                    'Pattern search did not reach the expected minimum.');
                tests(k).details = struct('solution', solution, ...
                    'objective', objective, 'exitflag', exitflag);
            case 4
                symbolicX = sym('x');
                derivative = diff(symbolicX^3, symbolicX);
                rootsFound = solve(symbolicX^2 == 2, symbolicX);
                assert(isAlways(derivative == 3 * symbolicX^2) && ...
                    numel(rootsFound) == 2 && ...
                    all(isAlways(rootsFound.^2 == 2)), ...
                    'ToolboxVerification:IncorrectSymbolic', ...
                    'Symbolic differentiation or equation solving mismatch.');
                tests(k).details = struct('derivative', char(derivative), ...
                    'roots', {cellstr(string(rootsFound))});
        end
        tests(k).passed = true;
    catch exception
        tests(k).error_identifier = exception.identifier;
        tests(k).error_message = exception.message;
    end
end

report.tests = tests;
report.all_passed = all([tests.passed]);
reportFile = fullfile(outputDir, 'matlab_toolbox_check.json');
fid = fopen(reportFile, 'w', 'n', 'UTF-8');
assert(fid ~= -1, 'ToolboxVerification:ReportWriteFailed', ...
    'Could not open verification report.');
cleanup = onCleanup(@() fclose(fid));
fprintf(fid, '%s\n', jsonencode(report, 'PrettyPrint', true));
clear cleanup;
disp(jsonencode(report));
assert(report.all_passed, 'ToolboxVerification:Failed', ...
    'One or more toolbox checks failed. See the JSON report.');
