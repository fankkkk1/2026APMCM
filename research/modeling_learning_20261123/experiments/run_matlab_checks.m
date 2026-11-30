function run_matlab_checks(inputFile, outputFile)
%RUN_MATLAB_CHECKS Synthetic numerical checks; no competition data or figures.
arguments
    inputFile (1,1) string
    outputFile (1,1) string
end
assert(~isfile(outputFile), 'Evidence output already exists; choose a new path.');
timer = tic;
record = struct;
record.record_type = 'synthetic_learning_checks';
record.not_competition_evidence = true;
record.matlab_version = version;
record.run_at_utc = char(datetime('now', 'TimeZone', 'UTC', ...
    'Format', "yyyy-MM-dd'T'HH:mm:ssXXX"));

% Named columns and explicit sample/population conventions.
input = readtable(inputFile, 'VariableNamingRule', 'preserve');
assert(isequal(string(input.Properties.VariableNames), ["time_s", "response_m"]));
assert(isequal(size(input), [4, 2]));
assert(all(isfinite(input.time_s)) && all(isfinite(input.response_m)));
assert(isequal(input.time_s, (0:3)'));
response = input.response_m;
record.cross_language = struct('columns', {input.Properties.VariableNames}, ...
    'shape', size(input), 'mean', mean(response), ...
    'population_std', std(response, 1), 'sample_std', std(response, 0));
assert(abs(record.cross_language.mean - 2.5) < 1e-12);
assert(abs(record.cross_language.population_std - sqrt(5/4)) < 1e-12);
assert(abs(record.cross_language.sample_std - sqrt(5/3)) < 1e-12);

% Verify option objects in the installed release before setting properties.
lpOptions = optimoptions('linprog');
lpOptions.Display = 'off';
integerOptions = optimoptions('intlinprog');
integerOptions.Display = 'off';
nonlinearOptions = optimoptions('fmincon');
nonlinearOptions.Display = 'off';
nonlinearOptions.Algorithm = 'sqp';

f = [-1; -1];
A = [2, 2];
b = 3;
[lpX, lpValue, lpFlag, lpOutput] = linprog(f, A, b, [], [], [0;0], [2;2], lpOptions);
[intX, intValue, intFlag, intOutput] = intlinprog(f, [1,2], A, b, [], [], ...
    [0;0], [2;2], integerOptions);
assert(lpFlag > 0 && intFlag > 0);
assert(~isempty(lpX) && all(isfinite(lpX)) && isfinite(lpValue));
assert(~isempty(intX) && all(isfinite(intX)) && isfinite(intValue));
lpRounded = round(lpX);
integerViolation = max([0; A*intX - b; -intX; intX - 2]);
assert(abs(lpValue + 1.5) < 1e-8);
assert(abs(intValue + 1) < 1e-8 && integerViolation <= 1e-8);
assert(max(abs(intX - round(intX))) <= 1e-8);
record.linear_integer = struct('relaxed_solution', lpX, 'relaxed_objective', lpValue, ...
    'rounded_solution', lpRounded, 'rounded_violation', max(0, A*lpRounded-b), ...
    'integer_solution', intX, 'integer_objective', intValue, ...
    'max_constraint_violation', integerViolation, 'lp_exitflag', lpFlag, ...
    'integer_exitflag', intFlag, 'lp_message', lpOutput.message, ...
    'integer_message', intOutput.message);
if isfield(intOutput, 'relativegap')
    record.linear_integer.relative_gap = intOutput.relativegap;
end

% Strictly convex quadratic objective with linear constraints; known solution.
objective = @(x) (x(1)-1).^2 + (x(2)-2).^2;
[x, value, flag, output] = fmincon(objective, [0;0], [1,1], 2, [], [], ...
    [0;0], [], [], nonlinearOptions);
assert(flag > 0 && ~isempty(x) && all(isfinite(x)) && isfinite(value));
violation = max([0; sum(x)-2; -x]);
assert(violation < 1e-6);
assert(norm(x-[0.5;1.5], Inf) < 1e-5 && abs(value-0.5) < 1e-6);
record.convex_nlp = struct('solution', x, 'objective', value, 'exitflag', flag, ...
    'max_constraint_violation', violation, 'known_analytic_solution', [0.5;1.5], ...
    'first_order_optimality', output.firstorderopt);

% Evaluate a known analytic trajectory on exactly the same output grid.
grid = linspace(0,5,101)';
truth = exp(-2*grid);
[~, loose] = ode45(@(~,y) -2*y, grid, 1, odeset('RelTol',1e-3,'AbsTol',1e-6));
[~, tight] = ode45(@(~,y) -2*y, grid, 1, odeset('RelTol',1e-9,'AbsTol',1e-12));
looseError = max(abs(loose-truth));
tightError = max(abs(tight-truth));
assert(tightError < looseError && tightError < 1e-8);
record.ode_accuracy = struct('loose_max_absolute_error', looseError, ...
    'tight_max_absolute_error', tightError, 'analytic_model', 'dy/dt=-2y; y(0)=1');

% Reproducibility within MATLAB is distinct from cross-language stream identity.
prior = rng;
restore = onCleanup(@() rng(prior)); %#ok<NASGU>
rng(20261123, 'twister');
first = rand(1, 8);
rng(20261123, 'twister');
second = rand(1, 8);
assert(isequal(first, second));
record.randomness = struct('seed', 20261123, 'generator', 'twister', ...
    'repeatable_in_this_environment', true, ...
    'cross_language_stream_identity_claimed', false);
record.elapsed_seconds = toc(timer);
record.status = 'PASS';

[folder,~,~] = fileparts(outputFile);
if strlength(folder) > 0 && ~isfolder(folder)
    mkdir(folder);
end
fid = fopen(outputFile, 'w', 'n', 'UTF-8');
assert(fid >= 0, 'Cannot open output evidence file.');
closeOutput = onCleanup(@() fclose(fid)); %#ok<NASGU>
fprintf(fid, '%s\n', jsonencode(record, 'PrettyPrint', true));
disp(jsonencode(record));
end
