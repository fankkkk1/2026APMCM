function plot_first_paper()
% All paper figure drawing and export occur in MATLAB R2026b.
root=fileparts(fileparts(fileparts(fileparts(mfilename('fullpath')))));
cd(root);addpath('utils');
dest='competition/figures/first_draft_20261126';if ~isfolder(dest),mkdir(dest);end
data='competition/paper/first_draft_20261126/figure_inputs';
R='competition/logs/repro/b_refinement_20261126_1011';
col=[0 .447 .698;.835 .369 0;0 .62 .45;.8 .47 .65;.9 .62 0;.35 .7 .9;.25 .25 .25;.55 .35 .1;.4 .4 .7];

% The directed branches distinguish offline reconstruction from online inputs.
[f,~]=canvas(160,92,0,0);ax=f;
box(ax,[.03 .76 .25 .17],{'Ten heats','Native spectra + oxygen','Nine gas labels; one blind'},col(1,:));
box(ax,[.37 .76 .25 .17],{'Quality and units audit','Censoring; coherent changes','Full / masked scenarios'},col(1,:));
box(ax,[.03 .40 .25 .22],{'Q1: offline spectra','Local coherence flags','Bilinear surface; no extrapolation','Block tests; cap sensitivity'},col(3,:));
box(ax,[.37 .40 .25 .22],{'Q2: receiver-time curves','Nonnegative q and integrated C','Gas smoothing + integration','Onset proxy; delay diagnostics'},col(3,:));
box(ax,[.71 .40 .26 .22],{'Q3: causal soft sensor','Raw-spectrum histories only','Optical / oxygen / fusion','PLS + shallow boosting'},col(3,:));
box(ax,[.37 .04 .60 .20],{'Validation and outputs','Leave one whole heat out; common receiver targets','Compare errors and window volumes; disclose non-identifiability','Ten spectral surfaces; six curves; blind predictions'},col(2,:));
arr(f,[.28 .37],[.845 .845]);arr(f,[.495 .155],[.76 .62]);arr(f,[.495 .495],[.76 .62]);arr(f,[.62 .84],[.80 .62]);
arr(f,[.155 .42],[.40 .24]);arr(f,[.495 .495],[.40 .24]);arr(f,[.84 .84],[.40 .24]);
finish(f,dest,'flow_overall_model',160,92);

S=load(fullfile(data,'surfaces.mat'));
for group=1:2
 [f,L]=canvas(160,150,3,2);
 for j=1:5
   a=(group-1)*5+j;ax=nexttile(L);t=S.(sprintf('t%d',a));w=S.(sprintf('w%d',a));z=S.(sprintf('z%d',a));
   surf(ax,w,t,z,'EdgeColor','none');view(ax,[-35 35]);hold(ax,'on');
   ct=S.(sprintf('cap_t%d',a));cw=S.(sprintf('cap_w%d',a));
   if ~isempty(ct),scatter3(ax,cw,ct,repmat(log10(65536)+.04,size(ct)),3,[.7 0 .5],'filled');end
   title(ax,sprintf('(%c) A%d: %s','a'+j-1,a,string(S.(sprintf('heat%d',a)))));
   xlabel(ax,'Wavelength (nm)');ylabel(ax,'Time (s)');zlabel(ax,'log_{10}(I+1)');
   xlim(ax,[min(w) max(w)]);ylim(ax,[min(t) max(t)]);zlim(ax,[0 5]);clim(ax,[0 5]);
   xticks(ax,[400 700 1000]);yticks(ax,[0 300 600]);zticks(ax,[0 2 4]);
 end
 ax=nexttile(L);axis(ax,'off');text(ax,.02,.75,{'Native wavelength grids','Conservative local repairs','No peak-height extrapolation','Magenta: possible capped nodes','Display mesh: every 5th frame,','every 8th channel; endpoints kept'},'FontSize',8,'VerticalAlignment','top');
 colormap(f,parula(128));finish(f,dest,sprintf('Q1_surfaces_%d',group),160,150);
end

D=readtable(fullfile(R,'gas_offline_v1','offline_signals.csv'),'TextType','string');
heats=unique(D.heat,'stable');
for k=1:numel(heats)
 s=D(D.heat==heats(k),:);[f,L]=canvas(160,125,3,2);
 yy={s.q_m3_s,s.C_m3,s.co2_fit,s.co_fit,s.G_co2_m3,s.G_co_m3};
 yraw={[],[],s.co2_raw,s.co_raw,[],[]};
 labels={'q (m^3/s)','C (m^3)','g_{CO_2} (m^3/s)','g_{CO} (m^3/s)','G_{CO_2} (m^3)','G_{CO} (m^3)'};
 titles={'(a) Oxygen flow','(b) Oxygen volume','(c) CO_2 flow','(d) CO flow','(e) CO_2 volume','(f) CO volume'};
 for j=1:6
   ax=nexttile(L);hold(ax,'on');
   if ~isempty(yraw{j}),plot(ax,s.time_s,yraw{j},'-','Color',[.75 .75 .75],'LineWidth',.7);end
   plot(ax,s.time_s,yy{j},'-','Color',col(1+(mod(j-1,2)),:),'LineWidth',1.0);
   title(ax,titles{j});xlabel(ax,'Receiver time (s)');ylabel(ax,labels{j});xlim(ax,[0 max(s.time_s)]);ylim(ax,[0 max(yy{j})*1.08+.01]);
   bad=~ismember(lower(string(s.quality_keep)),["true","1"]);
   if any(bad)
     cut=min(s.time_s(bad));
     xline(ax,cut,'--','Color',col(3,:),'LineWidth',.8);
   end
 end
 title(L,sprintf('Heat %s: full observation window',heats(k)),'FontSize',9,'FontWeight','normal');
 finish(f,dest,['Q2_six_' char(heats(k))],160,125);
end

[f,L]=canvas(160,126,2,2);fields={'co2_fit','co_fit','G_co2_m3','G_co_m3'};
ylab={'CO_2 flow (m^3/s)','CO flow (m^3/s)','CO_2 window volume (m^3)','CO window volume (m^3)'};
for j=1:4
 ax=nexttile(L);hold(ax,'on');
 for k=1:numel(heats)
  s=D(D.heat==heats(k),:);if heats(k)=="6C02057",c=col(2,:);lw=1.3;else,c=[.55 .55 .55];lw=.7;end
  handle=plot(ax,s.C_m3,s.(fields{j}),'Color',c,'LineWidth',lw);
  if heats(k)=="6C02057",hh=handle;elseif k==1,hn=handle;end
 end
 titles={'(a) CO_2 flow','(b) CO flow','(c) CO_2 volume','(d) CO volume'};
 title(ax,titles{j});xlabel(ax,'Cumulative oxygen C (m^3)');ylabel(ax,ylab{j});
end
lg=legend(ax,[hn hh],{'Other eight heats','High-flow heat 6C02057'},'NumColumns',2,'FontSize',8,'Box','off');lg.Layout.Tile='south';
finish(f,dest,'Q2_progress_relations',160,126);

B=readtable('competition/results/b_refinement_20261126/blind_6B03205_all_candidates.csv','TextType','string');
ids=["optical93__full__rows","oxygen__full__rows","fusion93_process2__full__rows"];
[f,L]=canvas(160,125,3,2);labels={'Optical only','Oxygen only','Optical + oxygen'};
O=readtable('competition/logs/repro/b_preparation_20261126/oxygen_smoothing_cv_v1/selected_oxygen_signals.csv','TextType','string');O=O(O.heat=="6B03205",:);assert(height(O)==1479);
lineStyles={ '-','--',':' };gases={'co2_pred','co_pred','G_co2_m3','G_co_m3'};
gasTitles={'(c) CO_2 prediction','(d) CO prediction','(e) CO_2 volume','(f) CO volume'};
for j=1:2
 ax=nexttile(L);v={O.flow_m3_s,O.oxygen_fitted_m3};yl={'q (m^3/s)','C (m^3)'};ttl={'(a) Oxygen flow','(b) Oxygen volume'};
 plot(ax,O.time_s,v{j},'Color',col(1,:),'LineWidth',1);title(ax,ttl{j});xlabel(ax,'Time (s)');ylabel(ax,yl{j});xlim(ax,[0 739]);ylim(ax,[0 inf]);
end
for j=1:4
 ax=nexttile(L);hold(ax,'on');
 for k=1:3
   s=B(B.candidate_id==ids(k),:);assert(height(s)==1479);plot(ax,s.target_time_s,s.(gases{j}),'Color',col(k,:),'LineStyle',lineStyles{k},'LineWidth',1.1);
 end
 xlabel(ax,'Receiver time (s)');if j<=2,ylabel(ax,'Predicted flow (m^3/s)');else,ylabel(ax,'Predicted volume (m^3)');end
 xlim(ax,[0 739]);ylim(ax,[0 inf]);title(ax,gasTitles{j});
end
lg=legend(ax,labels,'Orientation','horizontal','Box','off','FontSize',8);lg.Layout.Tile='south';
finish(f,dest,'Q3_blind_predictions',160,125);
disp('Paper figures exported.');
end

function [f,L]=canvas(width,height,nr,nc)
f=figure('Visible','off','Color','white');apply_publication_style(f,"en","report");f.Units='centimeters';f.Position(3:4)=[width height]/10;
set(f,'DefaultAxesFontSize',8,'DefaultAxesLabelFontSizeMultiplier',1,'DefaultAxesTitleFontSizeMultiplier',1,...
 'DefaultAxesBox','off','DefaultAxesFontName','Arial','DefaultTextFontName','Arial');
if nr>0,L=tiledlayout(f,nr,nc,'TileSpacing','compact','Padding','compact');else,L=[];end
end
function box(ax,p,txt,c)
annotation(ax,'rectangle',p,'Color',c,'FaceColor',[.97 .98 .99],'LineWidth',1);
annotation(ax,'textbox',p,'String',txt,'EdgeColor','none','HorizontalAlignment','center','VerticalAlignment','middle','FontSize',8,'Interpreter','none','FitBoxToText','off','Margin',2);
end
function arr(f,x,y)
annotation(f,'arrow',x,y,'Color',[.35 .35 .35],'LineWidth',.8,'HeadLength',5,'HeadWidth',5);
end
function finish(f,dest,id,w,h)
stem=fullfile(dest,id);outputs=export_publication_figure(f,stem,300,true,true);
for fmt=["png","svg","pdf"]
 if fmt=="png",exportgraphics(f,string(stem)+".png",'Resolution',300,'Units','centimeters','Width',w/10,'Height',h/10,'Padding','figure');
 else,exportgraphics(f,string(stem)+"."+fmt,'ContentType','vector','Units','centimeters','Width',w/10,'Height',h/10,'Padding','figure');end
end
savefig(f,string(stem)+".fig");rgb=double(imread(string(stem)+".png"))/255;
imwrite(.2126*rgb(:,:,1)+.7152*rgb(:,:,2)+.0722*rgb(:,:,3),outputs.grayscale);
meta=struct('matlab_version',version,'width_mm',w,'height_mm',h,'minimum_font_size_pt',7,'drawing_backend','MATLAB');
fid=fopen(string(stem)+".metadata.json",'w','n','UTF-8');fprintf(fid,'%s',jsonencode(meta,'PrettyPrint',true));fclose(fid);close(f);
end
