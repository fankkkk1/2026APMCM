function plot_refinement_evidence()
% Fixed developmental evidence, all drawing/export performed by MATLAB.
root=fileparts(fileparts(fileparts(fileparts(mfilename('fullpath')))));
cd(root);addpath('utils');
input='competition/results/b_refinement_20261126';
target='competition/figures/b_refinement_20261126';
if ~isfolder(target),mkdir(target);end
cols=[0 0.447 0.698;0.835 0.369 0;0 0.62 0.45;0.25 0.25 0.25];
styles={'-o','--s',':^','--d'};

D=readtable(fullfile(input,'Q1_blocks.csv'),'TextType','string');
[f,L]=canvas(90);names=["linear","PCHIP","log_rank8"];
symbols={'o','s','^'};offsets=[-.12 0 .12];
axesNames=["time","wavelength"];labels={'(a) Time blocks','(b) Spectral blocks'};
for p=1:2
    ax=nexttile(L);hold(ax,'on');
    for j=1:3
        s=sortrows(D(D.axis==axesNames(p)&D.method==names(j),:),'attachment');
        plot(ax,s.attachment+offsets(j),s.relative_l2,'LineStyle','none','Marker',symbols{j},...
            'Color',cols(j,:),'LineWidth',1.05,'MarkerSize',3.6);
    end
    title(ax,labels{p});xlabel(ax,'Attachment');ylabel(ax,'Relative L2 error');
    xticks(ax,1:10);xlim(ax,[0.7 10.3]);ylim(ax,[0 max(D.relative_l2(D.axis==axesNames(p)))*1.12]);
end
lg=legend(ax,{'Linear','PCHIP','Log-rank8 (bounded)'},'Orientation','horizontal','Box','off','FontSize',8);
lg.Layout.Tile='south';finish(f,fullfile(target,'B_REF_Q1'),90);

D=readtable(fullfile(input,'Q2_onset.csv'),'TextType','string');
S=readtable(fullfile(input,'Q2_local_sensitivity.csv'),'TextType','string');
[f,L]=canvas(100);ax=nexttile(L);hold(ax,'on');
names=["constant","progress","offset_progress"];
for j=1:3
    s=sortrows(D(D.model==names(j),:),'threshold_m3_s');
    plot(ax,s.threshold_m3_s,s.mae_s,styles{j},'Color',cols(j,:),'LineWidth',1.1,'MarkerSize',4);
end
title(ax,'(a) Onset timing');xlabel(ax,'CO_2 threshold (m^3/s)');ylabel(ax,'Timing MAE (s)');
xlim(ax,[0 5.3]);ylim(ax,[0 10]);
legend(ax,{'Constant time','Progress / flow','Offset + progress / flow'},'Location','northwest','FontSize',8,'Box','off');
ax=nexttile(L);hold(ax,'on');plot(ax,[0 80],[0 80],'-','Color',[.75 .75 .75],'HandleVisibility','off');
symbols={'o','^'};gases=["CO2","CO"];
for j=1:2
    s=S(S.gas==gases(j),:);
    scatter(ax,s.linear_trend_tau_s,s.quadratic_trend_tau_s,28,cols(j,:),symbols{j},'LineWidth',1.1);
end
title(ax,'(b) Delay estimates');xlabel(ax,'Linear-trend delay (s)');ylabel(ax,'Quadratic-trend delay (s)');
xlim(ax,[-3 83]);ylim(ax,[-3 83]);xticks(ax,0:20:80);yticks(ax,0:20:80);axis(ax,'square');
legend(ax,{'CO_2','CO'},'Location','southeast','Box','off','FontSize',8);
finish(f,fullfile(target,'B_REF_Q2'),100);

D=readtable(fullfile(input,'Q3_horizons.csv'),'TextType','string');
[f,L]=canvas(100);names=["optical","process","fusion","training_mean"];
gases=["CO2","CO"];titles={'(a) CO_2 prediction','(b) CO prediction'};
for p=1:2
    ax=nexttile(L);hold(ax,'on');
    for j=1:4
        s=sortrows(D(D.budget==names(j)&D.gas==gases(p),:),'horizon_s');
        plot(ax,s.horizon_s,s.rmse,styles{j},'Color',cols(j,:),'LineWidth',1.15,'MarkerSize',4);
    end
    title(ax,titles{p});xlabel(ax,'Forecast horizon H (s)');ylabel(ax,'Macro RMSE (m^3/s)');
    xticks(ax,[0 10 20 30 40 60]);xlim(ax,[-2 62]);ylim(ax,[0 max(D.rmse(D.gas==gases(p)))*1.1]);
end
lg=legend(ax,{'Optical (54)','Process (16)','Optical + process','Training mean'},'Orientation','horizontal','NumColumns',2,'FontSize',8,'Box','off');
lg.Layout.Tile='south';finish(f,fullfile(target,'B_REF_Q3'),100);
disp('Three refinement evidence figures exported by MATLAB.');
end

function [f,L]=canvas(height)
f=figure('Visible','off','Color','white');apply_publication_style(f,"en","report");
f.Units='centimeters';f.Position(3:4)=[18 height/10];
set(f,'DefaultAxesFontSize',8.5,'DefaultAxesLabelFontSizeMultiplier',1,'DefaultAxesTitleFontSizeMultiplier',1,...
    'DefaultAxesBox','off','DefaultAxesFontName','Arial');
L=tiledlayout(f,1,2,'TileSpacing','compact','Padding','compact');
end

function finish(f,stem,height)
outputs=export_publication_figure(f,stem,300,true,true);
exportgraphics(f,string(stem)+".png",'Resolution',300,'Units','centimeters','Width',18,'Height',height/10,'Padding','figure');
exportgraphics(f,string(stem)+".svg",'ContentType','vector','Units','centimeters','Width',18,'Height',height/10,'Padding','figure');
exportgraphics(f,string(stem)+".pdf",'ContentType','vector','Units','centimeters','Width',18,'Height',height/10,'Padding','figure');
savefig(f,string(stem)+".fig");
rgb=double(imread(string(stem)+".png"))/255;
imwrite(.2126*rgb(:,:,1)+.7152*rgb(:,:,2)+.0722*rgb(:,:,3),outputs.grayscale);
metadata=struct('matlab_version',version,'width_mm',180,'height_mm',height,...
    'font','Arial','min_font_pt',8,'scope','Developmental evidence; not final paper embedding');
fid=fopen(string(stem)+".metadata.json",'w','n','UTF-8');fprintf(fid,'%s',jsonencode(metadata,'PrettyPrint',true));fclose(fid);
close(f);
end
