function audit_refinement_figures()
% Read saved native MATLAB figures and replay their plotted series against CSV.
root=fileparts(fileparts(fileparts(fileparts(mfilename('fullpath')))));cd(root);
in='competition/results/b_refinement_20261126';out='competition/figures/b_refinement_20261126';
series=0;points=0;maxError=0;
D=readtable(fullfile(in,'Q1_blocks.csv'),'TextType','string');
f=openfig(fullfile(out,'B_REF_Q1.fig'),'invisible');axesList=findall(f,'Type','axes');
names=["linear","PCHIP","log_rank8"];symbols={'o','s','^'};offsets=[-.12 0 .12];
for a=reshape(axesList,1,[])
    if contains(string(a.Title.String),'Time'),direction="time";else,direction="wavelength";end
    for j=1:3
        line=findall(a,'Type','line','Marker',symbols{j});assert(numel(line)==1);
        rows=sortrows(D(D.axis==direction&D.method==names(j),:),'attachment');
        assert(strcmp(line.LineStyle,'none'));
        assert(numel(line.YData)==height(rows));
        maxError=max([maxError,max(abs(line.XData(:)-rows.attachment-offsets(j))),max(abs(line.YData(:)-rows.relative_l2))]);
        series=series+1;points=points+height(rows);
    end
end
close(f);
D=readtable(fullfile(in,'Q2_onset.csv'),'TextType','string');S=readtable(fullfile(in,'Q2_local_sensitivity.csv'),'TextType','string');
f=openfig(fullfile(out,'B_REF_Q2.fig'),'invisible');axesList=findall(f,'Type','axes');
names=["constant","progress","offset_progress"];
for a=reshape(axesList,1,[])
    if contains(string(a.XLabel.String),'threshold')
        for j=1:3
            line=findall(a,'Type','line','Marker',symbols{j});assert(numel(line)==1);
            rows=sortrows(D(D.model==names(j),:),'threshold_m3_s');
            maxError=max([maxError,max(abs(line.XData(:)-rows.threshold_m3_s)),max(abs(line.YData(:)-rows.mae_s))]);
            series=series+1;points=points+height(rows);
        end
    else
        gases=["CO2","CO"];marks={'o','^'};
        for j=1:2
            dots=findall(a,'Type','scatter','Marker',marks{j});assert(numel(dots)==1);
            rows=S(S.gas==gases(j),:);
            maxError=max([maxError,max(abs(dots.XData(:)-rows.linear_trend_tau_s)),max(abs(dots.YData(:)-rows.quadratic_trend_tau_s))]);
            series=series+1;points=points+height(rows);
        end
    end
end
close(f);
D=readtable(fullfile(in,'Q3_horizons.csv'),'TextType','string');
f=openfig(fullfile(out,'B_REF_Q3.fig'),'invisible');axesList=findall(f,'Type','axes');
names=["optical","process","fusion","training_mean"];symbols={'o','s','^','d'};
for a=reshape(axesList,1,[])
    if contains(string(a.Title.String),'CO_2'),gas="CO2";else,gas="CO";end
    for j=1:4
        line=findall(a,'Type','line','Marker',symbols{j});assert(numel(line)==1);
        rows=sortrows(D(D.budget==names(j)&D.gas==gas,:),'horizon_s');
        maxError=max([maxError,max(abs(line.XData(:)-rows.horizon_s)),max(abs(line.YData(:)-rows.rmse))]);
        series=series+1;points=points+height(rows);
    end
end
close(f);assert(series==19&&points==141&&maxError<1e-12);
record=struct('status','PASS','native_figures',3,'series_checked',series,'points_checked',points,...
    'maximum_absolute_data_difference',maxError,'matlab_version',version,...
    'scope','Native FIG data replay; scientific interpretation and final-size visual review are separate');
fid=fopen('competition/logs/repro/b_refinement_20261126_1011/native_figure_audit.json','w','n','UTF-8');
fprintf(fid,'%s',jsonencode(record,'PrettyPrint',true));fclose(fid);disp(record);
end
