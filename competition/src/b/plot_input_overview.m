function plot_input_overview()
% Raw-data inspection only. No fitted model or inferred physical time delay.
projectRoot = fileparts(fileparts(fileparts(fileparts(mfilename('fullpath')))));
cd(projectRoot);
addpath(fullfile(projectRoot,'utils'));
D = readtable('competition/data/derived/B_2026/signals_overview.csv','TextType','string');
heats = unique(D.heat,'stable');
fig = figure('Visible','off','Color','white');
apply_publication_style(fig,"en","report");
fig.Units='centimeters'; fig.Position(3:4)=[18 14];
set(fig,'DefaultAxesFontSize',8.5,'DefaultAxesLabelFontSizeMultiplier',1,'DefaultAxesTitleFontSizeMultiplier',1);
layout=tiledlayout(fig,2,2,'TileSpacing','compact','Padding','compact');
ax=gobjects(4,1);
for panel=1:4
    ax(panel)=nexttile(layout,panel); hold(ax(panel),'on'); box(ax(panel),'off');
end
colB=[0 0.447 0.698]; colC=[0.55 0.55 0.55]; colFast=[0.835 0.369 0]; colBlind=[0 0.62 0.45];
allOther=[]; fast=[];
for n=1:numel(heats)
    sub=D(D.heat==heats(n),:);
    c=colC; ls='-'; lw=0.65;
    if startsWith(heats(n),'6B'), c=colB; end
    if heats(n)=="6C02057", c=colFast; lw=1.4; ls='--'; end
    if heats(n)=="6B03205", c=colBlind; lw=1.1; ls=':'; end
    plot(ax(1),sub.time_s,sub.oxygen_m3,'Color',c,'LineStyle',ls,'LineWidth',lw);
    increments=diff(sub.oxygen_m3);
    if heats(n)=="6C02057", fast=[fast;increments]; else, allOther=[allOther;increments]; end %#ok<AGROW>
    if heats(n)~="6B03205"
        plot(ax(3),sub.time_s,sub.co2_m3_s,'Color',c,'LineStyle',ls,'LineWidth',lw);
        plot(ax(4),sub.time_s,sub.co_m3_s,'Color',c,'LineStyle',ls,'LineWidth',lw);
    end
end
stairs(ax(2),sort(allOther),(1:numel(allOther))/numel(allOther),'Color',colC,'LineWidth',1.1);
stairs(ax(2),sort(fast),(1:numel(fast))/numel(fast),'Color',colFast,'LineStyle','--','LineWidth',1.3);
title(ax(1),'(a) Oxygen volume'); ylabel(ax(1),'Recorded volume (m^3)'); xlabel(ax(1),'Elapsed time (s)');
title(ax(2),'(b) Oxygen steps'); ylabel(ax(2),'Empirical cumulative fraction'); xlabel(ax(2),'Increment per recorded interval (m^3)');
legend(ax(2),{'Other heats (pooled)','6C02057'},'Location','southeast','FontSize',8,'Box','off');
title(ax(3),'(c) CO_2 flow'); ylabel(ax(3),'Volume flow (m^3/s)'); xlabel(ax(3),'Elapsed time (s)');
title(ax(4),'(d) CO flow'); ylabel(ax(4),'Volume flow (m^3/s)'); xlabel(ax(4),'Elapsed time (s)');
for p=[1 3 4], xlim(ax(p),[0 800]); end
ylim(ax(1),[0 3800]); ylim(ax(2),[0 1.02]); xlim(ax(2),[-0.5 max([allOther;fast])*1.03]);
ylim(ax(3),[0 27]); ylim(ax(4),[0 68]);
stub=gobjects(4,1);
stub(1)=plot(ax(1),nan,nan,'Color',colB,'LineWidth',1);
stub(2)=plot(ax(1),nan,nan,'Color',colC,'LineWidth',1);
stub(3)=plot(ax(1),nan,nan,'Color',colFast,'LineStyle','--','LineWidth',1.4);
stub(4)=plot(ax(1),nan,nan,'Color',colBlind,'LineStyle',':','LineWidth',1.1);
lg=legend(ax(1),stub,{'6B labeled heats','6C other labeled heats','6C02057','6B03205: prediction only'},'NumColumns',2,'FontSize',8,'Box','off');
lg.Layout.Tile='south';
stem="competition/figures/b_preparation/B_EDA001_input_overview";
if ~isfolder(fileparts(stem)),mkdir(fileparts(stem));end
outputs=export_publication_figure(fig,stem,300,true,true);
% Export at fixed physical dimensions: helper's default tight crop is not used
% as evidence that final dimensions equal the nominal figure dimensions.
exportgraphics(fig,stem+".png",'Resolution',300,'Units','centimeters','Width',18,'Height',14,'Padding','figure');
exportgraphics(fig,stem+".svg",'ContentType','vector','Units','centimeters','Width',18,'Height',14,'Padding','figure');
exportgraphics(fig,stem+".pdf",'ContentType','vector','Units','centimeters','Width',18,'Height',14,'Padding','figure');
savefig(fig,stem+".fig");
rgb=double(imread(stem+".png"))/255;
gray=0.2126*rgb(:,:,1)+0.7152*rgb(:,:,2)+0.0722*rgb(:,:,3);
imwrite(gray,outputs.grayscale);
metadata=struct('matlab_version',version,'source_csv','competition/data/derived/B_2026/signals_overview.csv',...
    'width_mm',180,'height_mm',140,'font','Arial','min_font_pt',8,'figure_kind','exploratory raw data',...
    'heats',numel(heats),'blind_heat','6B03205','gas_curves',9);
fid=fopen(stem+".metadata.json",'w','n','UTF-8');fprintf(fid,'%s',jsonencode(metadata,'PrettyPrint',true));fclose(fid);
close(fig);
disp('B_EDA001 exported from raw recorded data.');
end
