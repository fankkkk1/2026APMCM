function verify_supplemental_matlab_skills
% Synthetic smoke checks for the newly installed MATLAB skill workflows.
% No competition data or figures are produced by these checks.
projectRoot = fileparts(fileparts(mfilename('fullpath')));
outputDir = fullfile(projectRoot, 'setup_validation', 'artifacts', 'skill_supplements');
if ~isfolder(outputDir)
    mkdir(outputDir);
end
skillsRoot = fullfile(getenv('USERPROFILE'), '.codex', 'skills');
docScripts = fullfile(skillsRoot, 'matlab-read-documentation', 'scripts');
originalPath = path;
restorePath = onCleanup(@() path(originalPath));
addpath(docScripts);

report = struct('timestamp', char(datetime('now', 'TimeZone', 'Asia/Shanghai', ...
    'Format', 'yyyy-MM-dd''T''HH:mm:ssXXX')), 'matlab_version', version, ...
    'execution_backend', 'Existing MATLAB -batch; no MCP server installed');
names = {'optimization_problem_based', 'symbolic_to_numeric', ...
    'documentation_local_catalog', 'documentation_live_index'};
tests = repmat(struct('name', '', 'passed', false, 'details', struct, ...
    'error_identifier', '', 'error_message', ''), 1, numel(names));

for k = 1:numel(names)
    tests(k).name = names{k};
    try
        switch k
            case 1
                decision = optimvar('decision', 2, 'LowerBound', 0);
                problem = optimproblem('ObjectiveSense', 'minimize');
                problem.Objective = -decision(1) - 2 * decision(2);
                problem.Constraints.capacity = sum(decision) <= 4;
                opts = optimoptions('linprog', 'Display', 'none');
                [solution, objective, exitflag] = solve(problem, 'Options', opts);
                assert(exitflag > 0 && abs(objective + 8) < 1e-8 && ...
                    norm(solution.decision - [0; 4], Inf) < 1e-8);
                tests(k).details = struct('solution', solution.decision, ...
                    'objective', objective, 'exitflag', double(exitflag));
            case 2
                symbolicX = sym('x', 'real');
                derivative = diff(symbolicX^3 + 2 * symbolicX, symbolicX);
                numericFunction = matlabFunction(derivative, 'Vars', symbolicX);
                result = numericFunction(2);
                assert(result == 14);
                tests(k).details = struct('derivative', char(derivative), ...
                    'numeric_value_at_2', result);
            case 3
                catalog = get_local_function_list('optim', 'linear');
                assert(istable(catalog) && height(catalog) > 0);
                tests(k).details = struct('matched_functions', height(catalog), ...
                    'helper_path', which('get_local_function_list'));
            case 4
                [indexText, links, baseUrl] = fetch_product_index('optim');
                assert(~isempty(indexText) && ~isempty(links));
                assert(contains(string(baseUrl), ['R' version('-release')]));
                tests(k).details = struct('base_url', char(baseUrl), ...
                    'link_count', size(links, 1), ...
                    'helper_path', which('fetch_product_index'));
        end
        tests(k).passed = true;
    catch exception
        tests(k).error_identifier = exception.identifier;
        tests(k).error_message = exception.message;
    end
    fprintf('%s: %s\n', names{k}, string(tests(k).passed));
end

report.tests = tests;
report.all_passed = all([tests.passed]);
outputFile = fullfile(outputDir, 'matlab_skill_check.json');
fid = fopen(outputFile, 'w', 'n', 'UTF-8');
assert(fid ~= -1);
closeFile = onCleanup(@() fclose(fid));
fprintf(fid, '%s\n', jsonencode(report, 'PrettyPrint', true));
clear closeFile;
disp(jsonencode(report));
assert(report.all_passed, 'SkillVerification:MatlabCheckFailed', ...
    'See matlab_skill_check.json for the failed smoke check.');
end
