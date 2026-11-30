function run_ode_event_checks(outputFile)
% Known synthetic trajectory and event checks. No plots or contest data.
if isfile(outputFile)
    error('Output exists');
end
names={'coarse','coarse_tight_tolerance','coarse_dense_output','step_limited'};
steps=[3,3,3,.1];
rtol=[1e-6,1e-12,1e-12,1e-12];
atol=[1e-9,1e-14,1e-14,1e-14];
rows=cell(1,4);
expected=(.5:.5:3)';
for k=1:4
    options=odeset('InitialStep',steps(k),'MaxStep',steps(k),'RelTol',rtol(k), ...
        'AbsTol',atol(k),'Refine',1,'Events',@phaseEvent);
    span=[.1,3.1];
    if k==3
        span=linspace(.1,3.1,1001);
    end
    [t,y,te,ye,ie]=ode45(@unitSpeed,span,.1,options); %#ok<ASGLU>
    assert(all(isfinite(y)) && max(abs(y-t))<1e-10);
    rows{k}=struct('case_name',names{k},'first_step_s',steps(k),'max_step_s',steps(k), ...
        'requested_tspan_points',numel(span),'returned_points',numel(t), ...
        'rtol',rtol(k),'atol_m',atol(k),'max_trajectory_error_m',max(abs(y-t)), ...
        'event_times_s',te','event_count',numel(te));
    if k==4
        assert(numel(te)==numel(expected) && max(abs(te-expected))<1e-8);
    end
end
record=struct('not_competition_evidence',true,'status','completed', ...
    'matlab_version',version,'cases',{rows},'expected_event_times_s',expected', ...
    'note','Returned normally is not a guarantee of complete events; dense output is not a step bound.');
fid=fopen(outputFile,'w','n','UTF-8');assert(fid>=0);
closer=onCleanup(@()fclose(fid));
fprintf(fid,'%s\n',jsonencode(record,PrettyPrint=true));
fprintf('MATLAB event checks completed\n');
end

function dy=unitSpeed(t,y) %#ok<INUSD>
dy=ones(size(y));
end

function [value,isterminal,direction]=phaseEvent(t,y) %#ok<INUSD>
value=sin(2*pi*y(1));
isterminal=0;
direction=0;
end
