function plot_cluster_coverage(inputCsv, outputDir)
% L001: synthetic learning figure, not competition evidence. MATLAB only.
arguments
    inputCsv (1,:) char
    outputDir (1,:) char
end
stem=fullfile(outputDir,'L001_cluster_coverage');
extensions={'.svg','.png','.pdf','.fig'};
for k=1:numel(extensions)
    if isfile([stem,extensions{k}])
        error('Refusing to overwrite a prior figure iteration');
    end
end
T=readtable(inputCsv,'TextType','string');
assert(height(T)==36);
assert(all(T.repetitions==2000));
assert(all(T.mc_low<=T.coverage & T.coverage<=T.mc_high));
assert(all(T.mc_low>=0 & T.mc_high<=1));
methods=["iid_row_percentile","cluster_percentile","group_mean_t","known_variance_normal"];
labels=["IID rows: percentile","Clusters: percentile","Group-mean t","Known-variance normal"];
rhoValues=[0,0.5,0.9];
colors=[0.8353,0.3686,0;0,0.4471,0.6980;0,0.6196,0.4510;0.15,0.15,0.15];
markers={'o','s','^','d'};
lineStyles={'-','--','-.',':'};
addpath('utils');
fig=figure('Visible','off','Color','white');
cleaner=onCleanup(@()close(fig));
style=apply_publication_style(fig,"en","report");
fig.Units='centimeters';
fig.Position(3:4)=[18,8.8];
fig.UserData=struct('learning_only',true,'input_csv',inputCsv,'nominal_coverage',0.95);
layout=tiledlayout(fig,1,3,'Padding','compact','TileSpacing','compact');
axesList=gobjects(1,3);
legendHandles=gobjects(1,4);
plotted=[];
for panel=1:3
    ax=nexttile(layout,panel);
    axesList(panel)=ax;
    hold(ax,'on');
    for m=1:4
        select=abs(T.rho-rhoValues(panel))<1e-12 & T.method==methods(m);
        data=sortrows(T(select,:),"groups");
        assert(height(data)==3 && isequal(data.groups,[10;30;100]));
        h=errorbar(ax,data.groups,data.coverage,data.coverage-data.mc_low, ...
            data.mc_high-data.coverage,'Color',colors(m,:), ...
            'Marker',markers{m},'LineStyle',lineStyles{m}, ...
            'LineWidth',1.0,'MarkerSize',4.8,'CapSize',3, ...
            'MarkerFaceColor','white');
        if panel==1
            legendHandles(m)=h;
        end
        plotted=[plotted;[data.groups,data.rho,repmat(m,3,1),data.coverage,data.mc_low,data.mc_high]]; %#ok<AGROW>
    end
    yline(ax,.95,'--','Color',[.55,.55,.55],'LineWidth',.7,'HandleVisibility','off');
    set(ax,'XScale','log','XLim',[8,125],'XTick',[10,30,100], ...
        'XMinorTick','off','YLim',[0,1],'YTick',0:.2:1, ...
        'FontName',style.font,'FontSize',9,'Box','off', ...
        'LineWidth',.7,'YGrid','on','XGrid','off','GridColor',[.8,.8,.8], ...
        'GridAlpha',.3);
    title(ax,sprintf('(%c) \\rho = %g',char('a'+panel-1),rhoValues(panel)), ...
        'FontSize',10,'FontWeight','normal','Interpreter','tex');
    if panel==1
        ylabel(ax,'Empirical coverage (fraction)','FontSize',9);
    else
        ax.YTickLabel=[];
    end
end
xlabel(layout,'Independent groups G (log scale; tested values)','FontName',style.font,'FontSize',9);
title(layout,'Synthetic normal random-intercept study: 20 rows per group', ...
    'FontName',style.font,'FontSize',10,'FontWeight','normal');
leg=legend(axesList(1),legendHandles,labels,'NumColumns',2,'FontSize',8.5,'Box','off');
leg.Layout.Tile='south';
drawnow;
issues=audit_publication_figure(fig);
assert(isempty(issues),'Precheck failed: %s',join(issues,'; '));
% Scope exact export geometry to this figure; leave the shared helper unchanged.
% These name/value options were checked in the installed R2026b help.
geometry={'Units','centimeters','Width',18,'Height',8.8, ...
    'Padding','figure','PreserveAspectRatio','on'};
exportgraphics(fig,[stem,'.svg'],'ContentType','vector',geometry{:});
exportgraphics(fig,[stem,'.png'],'Resolution',300,geometry{:});
exportgraphics(fig,[stem,'.pdf'],'ContentType','vector',geometry{:});
exportgraphics(fig,fullfile(outputDir,'L001_final_size_96dpi.png'),'Resolution',96,geometry{:});
qaDir=fullfile(outputDir,'_qa');
if ~isfolder(qaDir)
    mkdir(qaDir);
end
rgb=imread([stem,'.png']);
gray=.2126*double(rgb(:,:,1))+.7152*double(rgb(:,:,2))+.0722*double(rgb(:,:,3));
grayPath=fullfile(qaDir,'L001_cluster_coverage_grayscale.png');
imwrite(uint8(round(gray)),grayPath);
outputs=struct('svg',[stem,'.svg'],'png',[stem,'.png'],'grayscale',grayPath);
savefig(fig,[stem,'.fig']);
positions=zeros(3,4);
for k=1:3
    axesList(k).Units='normalized';
    positions(k,:)=axesList(k).Position;
end
record=struct('learning_only',true,'status','exported_not_yet_visually_accepted', ...
    'matlab_version',version,'release',version('-release'),'font',style.font, ...
    'figure_size_cm',fig.Position(3:4),'minimum_intended_font_pt',8.5, ...
    'input_rows',height(T),'plotted_rows',plotted,'axes_positions_normalized',positions, ...
    'automated_precheck_issues',{cellstr(issues)},'exports',outputs, ...
    'note','Intervals are Wilson Monte Carlo intervals for coverage; connecting segments only guide the eye.');
fid=fopen(fullfile(outputDir,'plot_run.json'),'w','n','UTF-8');
assert(fid>=0);
closeFile=onCleanup(@()fclose(fid));
fprintf(fid,'%s\n',jsonencode(record,PrettyPrint=true));
fprintf('L001 exported; visual acceptance remains pending\n');
end
