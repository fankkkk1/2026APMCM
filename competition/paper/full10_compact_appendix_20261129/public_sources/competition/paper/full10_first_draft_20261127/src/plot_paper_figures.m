function plot_paper_figures(root,here,mode)
% Every new scientific figure is drawn and exported natively by MATLAB.
if nargin<3,mode="full";end
addpath(fullfile(root,'utils'));
dst=fullfile(root,'competition','figures','full10_paper_20261127');
if mode=="flow"
 overall(dst,[0 .447 .698;.835 .369 0;0 .62 .45]);return;
end
if mode=="onset"
 src=fullfile(here,'figure_inputs');onset_figure(src,dst,[0 .447 .698;.835 .369 0;0 .62 .45]);return;
end
if mode=="oof"
 src=fullfile(here,'figure_inputs');oof_figure(src,dst,[0 .447 .698;.835 .369 0;0 .62 .45]);return;
end
if mode=="minimal"
 src=fullfile(here,'figure_inputs_minimal');dst=fullfile(dst,'_minimal');
 if ~isfolder(dst),mkdir(dst);end
 S=load(fullfile(src,'surfaces.mat'));[f,L]=canvas(146,90,1,1);ax=nexttile(L);
 surface_panel(ax,S,1,'(a) Heat '+string(S.heat1));finish(f,dst,'result_q1_minimal_surface',146,90);return;
end
src=fullfile(here,'figure_inputs');if ~isfolder(dst),mkdir(dst);end
c=[0 .447 .698;.835 .369 0;0 .62 .45;.67 .34 .63];
S=load(fullfile(src,'surfaces.mat'));
for group=1:2
 [f,L]=canvas(146,157,3,2);
 for j=1:5
  k=(group-1)*5+j;ax=nexttile(L);surface_panel(ax,S,k,sprintf('(%c) A%d: %s','a'+j-1,k,string(S.(sprintf('heat%d',k)))));
 end
 ax=nexttile(L);axis(ax,'off');text(ax,.02,.9,{'Native coordinate surface','Displayed as log10(I + 1)','Magenta: capped positions','Full cap frames retained','Na/K windows retained','No peak-height extrapolation'},...
  'FontSize',7.5,'VerticalAlignment','top');
 colormap(f,parula(128));finish(f,dst,sprintf('result_q1_surfaces_%d',group),146,157);
end

D=readtable(fullfile(src,'continuous_signals.csv'),'TextType','string');
R=readtable(fullfile(src,'raw_process.csv'),'TextType','string');heats=unique(D.heat,'stable');
for k=1:numel(heats)
 z=sortrows(D(D.heat==heats(k),:),'time_s');raw=sortrows(R(R.heat==heats(k),:),'time_s');
 assert(isequal(z.time_s,raw.time_s));[f,L]=canvas(146,103,3,2);
 yy={z.q_m3_s,z.C_m3,z.co2_fit,z.co_fit,z.G_co2_m3,z.G_co_m3};
 obs={[],raw.C_raw_m3,z.co2_raw,z.co_raw,[],[]};
 labels={'q (m3/s)','C (m3)','gCO2 (m3/s)','gCO (m3/s)','GCO2 (m3)','GCO (m3)'};
 names={'(a) Oxygen flow','(b) Oxygen volume','(c) CO2 flow','(d) CO flow','(e) CO2 volume','(f) CO volume'};
 for j=1:6
  ax=nexttile(L);hold(ax,'on');
  if ~isempty(obs{j}),plot(ax,z.time_s,obs{j},'-','Color',[.75 .75 .75],'LineWidth',.65);end
  plot(ax,z.time_s,yy{j},'-','Color',c(1+mod(j-1,2),:),'LineWidth',1.05);
  xlabel(ax,'Receiver time (s)');ylabel(ax,labels{j});title(ax,names{j});xlim(ax,[0 max(z.time_s)]);
  ylim(ax,[0 max(yy{j})*1.08+.01]);
  keep=ismember(lower(string(z.quality_keep)),["true","1"]);
  if any(~keep),xline(ax,min(z.time_s(~keep)),'--','Color',c(3,:),'LineWidth',.8);end
 end
 title(L,'Heat '+heats(k)+': full receiver window','FontSize',8.5,'FontWeight','normal');
 finish(f,dst,'result_q2_six_'+heats(k),146,103);
end

[f,L]=canvas(146,103,2,2);fields={'co2_fit','co_fit','G_co2_m3','G_co_m3'};
labels={'CO2 flow (m3/s)','CO flow (m3/s)','CO2 volume (m3)','CO volume (m3)'};hh=gobjects(1,2);
for j=1:4
 ax=nexttile(L);hold(ax,'on');
 for k=1:numel(heats)
  z=D(D.heat==heats(k),:);
  if heats(k)=="6C02057",color=c(2,:);lw=1.3;else,color=[.65 .65 .65];lw=.65;end
  h=plot(ax,z.C_m3,z.(fields{j}),'-','Color',color,'LineWidth',lw);
  if heats(k)=="6C02057",hh(2)=h;elseif k==1,hh(1)=h;end
 end
 xlabel(ax,'Fitted cumulative oxygen (m3)');ylabel(ax,labels{j});title(ax,sprintf('(%c)','a'+j-1));
 xlim(ax,[0 3700]);ylim(ax,[0 inf]);
end
lg=legend(ax,hh,{'Other nine heats','High-flow heat A5'},'Orientation','horizontal','Box','off','FontSize',7.5);lg.Layout.Tile='south';
finish(f,dst,'result_q2_progress_relations',146,103);

onset_figure(src,dst,c);

M=readtable(fullfile(src,'prediction_macro.csv'),'TextType','string');M=M(M.protocol=="full_H0"&M.evaluation=="full",:);
H=readtable(fullfile(src,'prediction_per_heat.csv'),'TextType','string');H=H(H.protocol=="full_H0"&H.evaluation=="full",:);
[f,L]=canvas(146,110,1,2);ax=nexttile(L);hold(ax,'on');names=["oxygen","contrasts6","fusion95","C_brightness5","fusion_brightness6","selected_fusion"];
gases=["CO2","CO"];hh=gobjects(1,2);
for j=1:2
 base=M.rmse(M.model=="oxygen"&M.gas==gases(j));v=zeros(6,1);
 for k=1:6,v(k)=M.rmse(M.model==names(k)&M.gas==gases(j))/base;end
 marks={'o','s'};hh(j)=scatter(ax,v,(1:6)+(j-1.5)*.17,23,c(j,:),marks{j},'filled');
end
xline(ax,1,':','Color',[.5 .5 .5],'HandleVisibility','off');set(ax,'YDir','reverse');yticks(ax,1:6);
yticklabels(ax,{'Oxygen only','Spectral contrast6','Fusion95','Fixed fusion5','Fixed fusion6','Source-selected5/6'});ylim(ax,[.5 6.5]);xlim(ax,[.8 2.0]);
xlabel(ax,'Macro RMSE / oxygen-only RMSE');title(ax,'(a) Input budgets');
ax=nexttile(L);hold(ax,'on');
for j=1:2
 a=sortrows(H(H.model=="oxygen"&H.gas==gases(j),:),'heat');b=sortrows(H(H.model=="selected_fusion"&H.gas==gases(j),:),'heat');
 assert(isequal(a.heat,b.heat));marks={'o','s'};hh(j)=scatter(ax,b.rmse./a.rmse,(1:10)+(j-1.5)*.17,23,c(j,:),marks{j},'filled');
end
xline(ax,1,':','Color',[.5 .5 .5],'HandleVisibility','off');set(ax,'YDir','reverse');yticks(ax,1:10);yticklabels(ax,string(1:10));ylim(ax,[.5 10.5]);
xlabel(ax,'Selected fusion / oxygen-only RMSE');ylabel(ax,'Held attachment');title(ax,'(b) Held-heat ratios');
lg=legend(ax,hh,{'CO2','CO'},'Orientation','horizontal','Box','off','FontSize',8);lg.Layout.Tile='south';
finish(f,dst,'result_q3_lowdim_comparison',146,110);

oof_figure(src,dst,c);

V=readtable(fullfile(src,'horizon_metrics.csv'),'TextType','string');V=V(V.evaluation=="full",:);
[f,L]=canvas(146,77,1,2);names=["oxygen","contrasts6","fusion_brightness6"];
styles={'-o','--s',':d'};h=gobjects(1,3);
for j=1:2
 ax=nexttile(L);hold(ax,'on');
 for k=1:3
  val=zeros(1,3);protocols=["common_H0","common_H20","common_H60"];
  for z=1:3
   take=V.protocol==protocols(z)&V.model==names(k)&V.gas==gases(j);assert(sum(take)==1);val(z)=V.rmse(take);
  end
  h(k)=plot(ax,[0 20 60],val,styles{k},'Color',c(k,:),'LineWidth',1.05,'MarkerSize',4);
 end
 xlabel(ax,'Forecast lead H (s)');ylabel(ax,'Macro RMSE (m3/s)');title(ax,gases(j));xticks(ax,[0 20 60]);ylim(ax,[0 inf]);
end
lg=legend(ax,h,{'Oxygen','Spectral contrast6','Fixed fusion6'},'Orientation','horizontal','Box','off','FontSize',7.5);lg.Layout.Tile='south';
finish(f,dst,'process_q3_horizons',146,77);
overall(dst,c);
disp('Current ten-heat paper figures exported.');
end

function oof_figure(src,dst,c)
gases=["CO2","CO"];
O=readtable(fullfile(src,'prediction_curves.csv'),'TextType','string');O=O(O.protocol=="full_H0",:);
[f,L]=canvas(146,100,2,2);hs=["6B03205","6C02057"];h=gobjects(1,3);
for row=1:2
 for j=1:2
  ax=nexttile(L);hold(ax,'on');a=sortrows(O(O.heat==hs(row)&O.gas==gases(j)&O.model=="selected_fusion",:),'target_time_s');
  b=sortrows(O(O.heat==hs(row)&O.gas==gases(j)&O.model=="oxygen",:),'target_time_s');assert(isequal(a.target_time_s,b.target_time_s));
  h(1)=plot(ax,a.target_time_s,a.truth,':','Color',[.45 .45 .45],'LineWidth',1.25);
  h(2)=plot(ax,a.target_time_s,a.prediction,'-','Color',c(1,:),'LineWidth',1);
  h(3)=plot(ax,b.target_time_s,b.prediction,'--','Color',c(2,:),'LineWidth',.9);
  xlabel(ax,'Receiver time (s)');ylabel(ax,gases(j)+' (m3/s)');title(ax,hs(row)+' / '+gases(j));xlim(ax,[0 max(a.target_time_s)]);ylim(ax,[0 inf]);
 end
end
lg=legend(ax,h,{'Recorded','Selected fusion','Oxygen baseline'},'Orientation','horizontal','Box','off','FontSize',7.5);lg.Layout.Tile='south';
finish(f,dst,'result_q3_oof_examples',146,100);
end

function onset_figure(src,dst,c)
E=readtable(fullfile(src,'onset_events.csv'),'TextType','string');E=E(E.origin_s==10&E.threshold_m3_s==1,:);
P=readtable(fullfile(src,'onset_predictions.csv'),'TextType','string');P=P(P.origin_s==10&P.threshold_m3_s==1,:);
assert(height(E)==10);[f,L]=canvas(146,86,1,2);ax=nexttile(L);hold(ax,'on');
q=linspace(min(E.early_q_m3_s),max(E.early_q_m3_s),150);plot(ax,q,110.86898797861518./q,'-','Color',c(1,:),'LineWidth',1.2);
scatter(ax,E.early_q_m3_s,E.onset_s,23,c(2,:),'s','filled');
xlabel(ax,'Flow estimated from first 10 s (m3/s)');ylabel(ax,'CO2 threshold-onset time (s)');title(ax,'(a) Onset scale');
legend(ax,{'All-ten fit','Recorded onset'},'Box','off','FontSize',7,'Location','northeast');ylim(ax,[0 65]);
ax=nexttile(L);hold(ax,'on');models=["constant","progress"];marks={'o','s'};h=gobjects(1,2);
for j=1:2
 z=sortrows(P(P.model==models(j),:),'heat');assert(height(z)==10);
 h(j)=scatter(ax,z.error_s,(1:10)+(j-1.5)*.17,19,c(j,:),marks{j},'filled');
end
xline(ax,0,':','Color',[.5 .5 .5],'HandleVisibility','off');set(ax,'YDir','reverse');yticks(ax,1:10);yticklabels(ax,string(1:10));ylim(ax,[.5 10.5]);
xlabel(ax,'Leave-one-heat-out onset error (s)');ylabel(ax,'Held attachment');title(ax,'(b) Held-heat error');
lg=legend(ax,h,{'Constant time','Inverse early flow'},'Box','off','FontSize',7);lg.Location='northeast';
finish(f,dst,'result_q2_onset',146,86);
end

function surface_panel(ax,S,k,label)
t=S.(sprintf('t%d',k));w=S.(sprintf('w%d',k));z=S.(sprintf('z%d',k));
surf(ax,w,t,z,'EdgeColor','none');view(ax,[-37 33]);hold(ax,'on');
ct=S.(sprintf('cap_t%d',k));cw=S.(sprintf('cap_w%d',k));
if ~isempty(ct),scatter3(ax,cw,ct,repmat(log10(65536)+.035,size(ct)),2.5,[.7 0 .5],'filled');end
title(ax,label,'FontWeight','normal');xlabel(ax,'Wavelength (nm)');ylabel(ax,'Time (s)');zlabel(ax,'log10(I + 1)');
xlim(ax,[min(w) max(w)]);ylim(ax,[min(t) max(t)]);zlim(ax,[0 5]);clim(ax,[0 5]);xticks(ax,[400 700 1000]);yticks(ax,[0 300 600]);zticks(ax,[0 2 4]);
end

function overall(dst,c)
[f,~]=canvas(146,110,1,1);delete(findall(f,'Type','tiledlayout'));
node(f,[.15 .86 .70 .10],{'Ten labeled heats','Native spectra, oxygen counter and receiver gas'},[.95 .95 .95]);
x=[.025 .355 .685];w=.29;y=[.63 .39 .15];h=.155;
labels={{'Q1: Offline spectra','Gain / coherence protection','Native-grid bilinear surface'},...
 {'Q2: Continuous signals','Nonnegative q and integral C','Gas curves / progress clocks'},...
 {'Q3: Causal gas prediction','Raw prefix + current oxygen','Source-selected 5/6 HGB'}};
outputs={{'Matched injections / gaps','Capped-node lower bounds','Ten spectral surfaces'},...
 {'Six curves per heat','Event and clock diagnostics','Receiver-window volumes'},...
 {'Whole-heat / domain tests','Pure spectra / oxygen controls','New-heat soft sensor'}};
for j=1:3
 arrow(f,[.5 x(j)+w/2],[.86 y(1)+h]);node(f,[x(j) y(1) w h],labels{j},.91+.09*c(j,:));
 arrow(f,[x(j)+w/2 x(j)+w/2],[y(1) y(2)+h]);node(f,[x(j) y(2) w h],outputs{j},[1 1 1]);
 arrow(f,[x(j)+w/2 .5],[y(2) y(3)+.11]);
end
node(f,[.15 y(3) .70 .11],{'Defined information budgets; nonnegative outputs','Equal-heat validation and explicit measurement limits'},[.95 .95 .95]);
finish(f,dst,'flow_overall_model',146,110);
end

function node(f,pos,label,color)
annotation(f,'rectangle',pos,'FaceColor',color,'Color',[.35 .35 .35],'LineWidth',.8);
annotation(f,'textbox',pos,'String',label,'HorizontalAlignment','center','VerticalAlignment','middle',...
 'FontName','Arial','FontSize',7.5,'Interpreter','none','EdgeColor','none','Margin',1,'FitBoxToText','off');
end
function arrow(f,x,y),annotation(f,'arrow',x,y,'Color',[.4 .4 .4],'LineWidth',.8);end

function [f,L]=canvas(width,height,nr,nc)
f=figure('Visible','off','Color','white');apply_publication_style(f,"en","report");f.Units='centimeters';f.Position(3:4)=[width height]/10;
set(f,'DefaultAxesFontName','Arial','DefaultTextFontName','Arial','DefaultAxesFontSize',7.5,'DefaultTextFontSize',7.5,...
 'DefaultAxesLabelFontSizeMultiplier',1,'DefaultAxesTitleFontSizeMultiplier',1.05,'DefaultAxesBox','off',...
 'DefaultTextInterpreter','none','DefaultAxesTickLabelInterpreter','none','DefaultLegendInterpreter','none');
L=tiledlayout(f,nr,nc,'TileSpacing','compact','Padding','compact');
end

function finish(f,dst,id,width,height)
stem=fullfile(dst,id);out=export_publication_figure(f,stem,300,true,true);
exportgraphics(f,string(stem)+".png",'Resolution',300,'Units','centimeters','Width',width/10,'Height',height/10,'Padding','figure');
exportgraphics(f,string(stem)+".svg",'ContentType','vector','Units','centimeters','Width',width/10,'Height',height/10,'Padding','figure');
exportgraphics(f,string(stem)+".pdf",'ContentType','vector','Units','centimeters','Width',width/10,'Height',height/10,'Padding','figure');
savefig(f,string(stem)+".fig");rgb=double(imread(string(stem)+".png"))/255;
imwrite(.2126*rgb(:,:,1)+.7152*rgb(:,:,2)+.0722*rgb(:,:,3),out.grayscale);close(f);
end
