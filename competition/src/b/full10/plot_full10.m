function plot_full10(phase)
% Current-ten-heat figures. All drawing/export is performed in MATLAB.
if nargin<1,phase="base";end
root=mfilename('fullpath');for n=1:5,root=fileparts(root);end
cd(root);addpath('utils');
data='competition/results/b_full10_20261126/figure_inputs';
dest='competition/figures/b_full10_20261126';R='competition/logs/repro/b_full10_20261126';
c=[0 .447 .698;.835 .369 0;0 .62 .45;.35 .35 .35;.6 .4 .7];
if phase=="base"
 S=load(fullfile(data,'spectral_examples.mat'));
 [f,L]=canvas(90,1,2);ax=nexttile(L);hold(ax,'on');
 semilogy(ax,S.wB,max(S.medianB,1),'Color',c(1,:),'LineWidth',1);semilogy(ax,S.wC,max(S.medianC,1),'--','Color',c(2,:),'LineWidth',1);
 title(ax,'(a) Native spectra');xlabel(ax,'Wavelength (nm)');ylabel(ax,'Median intensity');legend(ax,{'6B03205','6C02058'},'Box','off','FontSize',8);
 ax=nexttile(L);plot(ax,S.wC,100*S.cap_fraction_C,'Color',c(2,:),'LineWidth',1);title(ax,'(b) Recorded caps');xlabel(ax,'Wavelength (nm)');ylabel(ax,'Frames capped (%)');ylim(ax,[0 inf]);
 finish(f,dest,'raw_q1_native',90);

 D=readtable(fullfile(data,'heat_summary.csv'),'TextType','string');
 [f,L]=canvas(90,1,2);ax=nexttile(L);hold(ax,'on');plot(ax,S.repair_t,S.repair_raw,'-o','Color',c(1,:),'MarkerSize',3,'LineWidth',1);plot(ax,S.repair_t,S.repair_clean,'--s','Color',c(2,:),'MarkerSize',3,'LineWidth',1);
 title(ax,'(a) Local candidate');xlabel(ax,'Time (s)');ylabel(ax,'Recorded intensity');legend(ax,{'Raw','Rule-processed'},'Box','off','FontSize',8);
 ax=nexttile(L);plot(ax,D.attachment,100*D.fraction,'o','LineStyle','none','Color',c(1,:),'MarkerSize',4);xticks(ax,1:10);xlim(ax,[.5 10.5]);ylim(ax,[0 .15]);title(ax,'(b) Repair fractions');xlabel(ax,'Attachment');ylabel(ax,'Nodes repaired (%)');finish(f,dest,'process_q1_repair',90);

 D=readtable(fullfile(data,'q1_blocks.csv'),'TextType','string');[f,L]=canvas(90,1,2);names=["linear","PCHIP","log_rank8"];symbols={'o','s','^'};offset=[-.13 0 .13];axisNames=["time","wavelength"];tt={'(a) Time blocks','(b) Spectral blocks'};
 for j=1:2
  ax=nexttile(L);hold(ax,'on');for k=1:3,s=sortrows(D(D.axis==axisNames(j)&D.method==names(k),:),'attachment');plot(ax,s.attachment+offset(k),s.relative_l2,'LineStyle','none','Marker',symbols{k},'MarkerSize',3.5,'Color',c(k,:));end
  title(ax,tt{j});xlabel(ax,'Attachment');ylabel(ax,'Relative L2 error');xticks(ax,1:10);xlim(ax,[.6 10.4]);ylim(ax,[0 max(D.relative_l2(D.axis==axisNames(j)))*1.12]);
 end
 lg=legend(ax,{'Linear','PCHIP','Log-rank 8'},'Orientation','horizontal','Box','off','FontSize',8);lg.Layout.Tile='south';finish(f,dest,'result_q1_blocks',90);

 G=readtable(fullfile(R,'gas_offline_v1/offline_signals.csv'),'TextType','string');
 O=readtable(fullfile(R,'oxygen_replay_v1/selected_oxygen_signals.csv'),'TextType','string');
 s=G(G.heat=="6C02057" & G.time_s>=350,:);o=O(O.heat=="6C02057" & O.time_s>=350,:);
 [f,L]=canvas(90,1,2);ax=nexttile(L);plot(ax,o.time_s,o.oxygen_observed_m3,'-','Color',c(1,:),'LineWidth',1);xline(ax,376,'--','Color',c(3,:));title(ax,'(a) Raw oxygen');xlabel(ax,'Time (s)');ylabel(ax,'Cumulative oxygen (m^3)');
 ax=nexttile(L);hold(ax,'on');plot(ax,s.time_s,s.co2_raw,'-','Color',c(1,:),'LineWidth',1);plot(ax,s.time_s,s.co_raw,'--','Color',c(2,:),'LineWidth',1);xline(ax,376,'--','Color',c(3,:),'HandleVisibility','off');title(ax,'(b) Raw gas');xlabel(ax,'Time (s)');ylabel(ax,'Recorded gas (m^3/s)');legend(ax,{'CO_2','CO'},'Box','off','FontSize',8);finish(f,dest,'raw_q2_signals',90);

 D=readtable(fullfile(data,'q2_onset.csv'),'TextType','string');S=readtable(fullfile(data,'q2_local_delay.csv'),'TextType','string');[f,L]=canvas(100,1,2);ax=nexttile(L);hold(ax,'on');
 names=["constant","progress","offset_progress"];sty={'-o','--s',':^'};
 for k=1:3,s=sortrows(D(D.model==names(k),:),'threshold_m3_s');plot(ax,s.threshold_m3_s,s.mae_s,sty{k},'Color',c(k,:),'MarkerSize',4,'LineWidth',1.1);end
 title(ax,'(a) Onset timing');xlabel(ax,'CO_2 threshold (m^3/s)');ylabel(ax,'Ten-heat MAE (s)');ylim(ax,[0 10]);legend(ax,{'Constant','Progress / flow','Offset + progress'},'Box','off','FontSize',7.5,'Location','northwest');
 ax=nexttile(L);hold(ax,'on');plot(ax,[0 80],[0 80],'-','Color',[.7 .7 .7],'HandleVisibility','off');gg=["CO2","CO"];sy={'o','^'};
 for k=1:2,s=S(S.gas==gg(k),:);scatter(ax,s.linear_tau_s,s.quadratic_tau_s,25,c(k,:),sy{k},'LineWidth',1);end
 title(ax,'(b) Local lag fits');xlabel(ax,'Linear-trend lag (s)');ylabel(ax,'Quadratic-trend lag (s)');axis(ax,'square');xlim(ax,[-3 83]);ylim(ax,[-3 83]);legend(ax,{'CO_2','CO'},'Box','off','FontSize',8,'Location','southeast');finish(f,dest,'process_q2_delay',100);

 heats=unique(G.heat,'stable');fields={'co2_fit','co_fit','G_co2_m3','G_co_m3'};yl={'CO_2 flow (m^3/s)','CO flow (m^3/s)','CO_2 window volume (m^3)','CO window volume (m^3)'};ttl={'(a) CO_2 flow','(b) CO flow','(c) CO_2 volume','(d) CO volume'};
 [f,L]=canvas(126,2,2);
 for j=1:4
  ax=nexttile(L);hold(ax,'on');
  for k=1:numel(heats),s=G(G.heat==heats(k),:);if heats(k)=="6C02057",cc=c(2,:);lw=1.2;elseif heats(k)=="6B03205",cc=c(1,:);lw=1.2;else,cc=[.65 .65 .65];lw=.7;end
   h=plot(ax,s.C_m3,s.(fields{j}),'Color',cc,'LineWidth',lw);
   if heats(k)=="6C02057",hh=h;elseif heats(k)=="6B03205",hn=h;elseif k==2,hg=h;end
  end
  title(ax,ttl{j});xlabel(ax,'Cumulative oxygen C (m^3)');ylabel(ax,yl{j});
 end
 lg=legend(ax,[hn hh hg],{'New labels: 6B03205','High flow: 6C02057','Other eight heats'},'Orientation','horizontal','Box','off','FontSize',7.5);lg.Layout.Tile='south';finish(f,dest,'result_q2_relations',126);

 for k=1:numel(heats)
  s=G(G.heat==heats(k),:);[f,L]=canvas(125,3,2);v={s.q_m3_s,s.C_m3,s.co2_fit,s.co_fit,s.G_co2_m3,s.G_co_m3};raw={[],[],s.co2_raw,s.co_raw,[],[]};yl={'q (m^3/s)','C (m^3)','CO_2 (m^3/s)','CO (m^3/s)','G_{CO_2} (m^3)','G_{CO} (m^3)'};tt={'(a) Oxygen flow','(b) Oxygen volume','(c) CO_2 flow','(d) CO flow','(e) CO_2 volume','(f) CO volume'};
  for j=1:6
   ax=nexttile(L);hold(ax,'on');if ~isempty(raw{j}),plot(ax,s.time_s,raw{j},'-','Color',[.7 .7 .7],'LineWidth',.7);end
   plot(ax,s.time_s,v{j},'-','Color',c(1+mod(j-1,2),:),'LineWidth',1);title(ax,tt{j});xlabel(ax,'Receiver time (s)');ylabel(ax,yl{j});xlim(ax,[0 max(s.time_s)]);ylim(ax,[0 max(v{j})*1.08+.01]);
   bad=~ismember(lower(string(s.quality_keep)),["true","1"]);if any(bad),xline(ax,min(s.time_s(bad)),'--','Color',c(3,:));end
  end
  title(L,"Heat "+heats(k)+": full recorded window",'FontWeight','normal','FontSize',9);finish(f,dest,'result_q2_six_'+heats(k),125);
 end

 D=readtable(fullfile(data,'domains.csv'),'TextType','string');[f,L]=canvas(90,1,2);ax=nexttile(L);plot(ax,D.attachment,D.mean_q_m3_s,'o','LineStyle','none','Color',c(1,:),'MarkerSize',4);title(ax,'(a) Supply regimes');xlabel(ax,'Attachment');ylabel(ax,'Mean oxygen flow (m^3/s)');xticks(ax,1:10);xlim(ax,[.5 10.5]);ylim(ax,[0 max(D.mean_q_m3_s)*1.12]);
 ax=nexttile(L);plot(ax,D.attachment,D.mean_log_brightness,'s','LineStyle','none','Color',c(2,:),'MarkerSize',4);title(ax,'(b) Optical domain');xlabel(ax,'Attachment');ylabel(ax,'Mean log(1 + intensity)');xticks(ax,1:10);xlim(ax,[.5 10.5]);finish(f,dest,'raw_q3_domains',90);
else
 D=readtable(fullfile(data,'q3_combinations.csv'),'TextType','string');[f,L]=canvas(100,1,2);names=["pooled_rows150","pooled_heats150","experts_mean150","experts_mean17"];gases=["CO2","CO"];tt={'(a) CO_2 transfer','(b) CO transfer'};
 for j=1:2
  ax=nexttile(L);vals=zeros(1,4);for k=1:4,vals(k)=D.rmse(D.strategy==names(k)&D.gas==gases(j));end
  plot(ax,1:4,vals,'o','LineStyle','none','Color',c(j,:),'MarkerSize',5);title(ax,tt{j});ylabel(ax,'Macro RMSE (m^3/s)');xticks(ax,1:4);xticklabels(ax,{'Pool rows','Pool heats','9 x 150','9 x 17'});xtickangle(ax,20);xlim(ax,[.5 4.5]);ylim(ax,[0 max(vals)*1.2]);
 end
 finish(f,dest,'process_q3_combinations',100);
 D=readtable(fullfile(data,'q3_horizons.csv'),'TextType','string');[f,L]=canvas(100,1,2);names=["oxygen","optical","process","fusion","training_mean"];sty={'-o','--s',':^','-.d','--v'};colorOrder=[1 2 4 3 5];
 for j=1:2
  ax=nexttile(L);hold(ax,'on');for k=1:5,s=sortrows(D(D.budget==names(k)&D.gas==gases(j),:),'horizon_s');plot(ax,s.horizon_s,s.rmse,sty{k},'Color',c(colorOrder(k),:),'LineWidth',1.1,'MarkerSize',4);end
  title(ax,tt{j});xlabel(ax,'Forecast horizon H (s)');ylabel(ax,'Macro RMSE (m^3/s)');xticks(ax,[0 10 20 30 40 60]);xlim(ax,[-2 62]);ylim(ax,[0 max(D.rmse(D.gas==gases(j)))*1.12]);
 end
 lg=legend(ax,{'Oxygen only','Optical 54','Process 16','Fusion 70','Training mean'},'Orientation','horizontal','NumColumns',3,'Box','off','FontSize',8);lg.Layout.Tile='south';finish(f,dest,'result_q3_horizons',100);
 D=readtable(fullfile(data,'q3_primary_oof.csv'),'TextType','string');heats=unique(D.heat,'stable');names=["oxygen","optical","fusion"];fields={'co2_pred','co_pred'};truth={'co2_true','co_true'};
 for k=1:numel(heats)
  [f,L]=canvas(90,1,2);
  for j=1:2
   ax=nexttile(L);hold(ax,'on');s=D(D.heat==heats(k)&D.budget=="oxygen",:);plot(ax,s.target_time_s,s.(truth{j}),'-','Color',[.45 .45 .45],'LineWidth',.8);
   for n=1:3,s=D(D.heat==heats(k)&D.budget==names(n),:);plot(ax,s.target_time_s,s.(fields{j}),sty{n}(1:end-1),'Color',c(n,:),'LineWidth',1);end
   title(ax,tt{j});xlabel(ax,'Receiver time (s)');ylabel(ax,'Gas flow (m^3/s)');xlim(ax,[0 max(s.target_time_s)]);ylim(ax,[0 inf]);
  end
  lg=legend(ax,{'Observed','Oxygen only','Optical 54','Fusion 70'},'Orientation','horizontal','Box','off','FontSize',8);lg.Layout.Tile='south';title(L,"Held-out heat "+heats(k),'FontSize',9,'FontWeight','normal');finish(f,dest,'result_q3_oof_'+heats(k),90);
 end
 [f,~]=canvas(90,0,0);flowbox(f,[.03 .75 .26 .18],{'Ten labeled heats','Native spectra + oxygen','13,589 raw gas targets'},c(1,:));flowbox(f,[.37 .75 .26 .18],{'Quality and units','Keep coherent changes','Full / masked scenarios'},c(1,:));arrow(f,[.29 .37],[.84 .84]);
 flowbox(f,[.03 .39 .26 .22],{'Q1: offline spectra','Coherence + local repair','Bilinear surfaces','Matched block checks'},c(3,:));flowbox(f,[.37 .39 .26 .22],{'Q2: receiver curves','Nonnegative q; integrated C','Gas audit + integration','Onset / lag diagnostics'},c(3,:));flowbox(f,[.71 .39 .26 .22],{'Q3: causal prediction','Raw spectral prefixes','PLS / shallow boosting','Oxygen / optical / fusion'},c(3,:));
 arrow(f,[.50 .16],[.75 .61]);arrow(f,[.50 .50],[.75 .61]);arrow(f,[.63 .84],[.79 .61]);
 flowbox(f,[.22 .04 .75 .19],{'Whole-heat validation and outputs','Ten outer folds; training groups only select model settings','Common receiver targets; errors and window volumes','All-ten curves; OOF predictions; prelabel frozen check'},c(2,:));arrow(f,[.16 .29],[.39 .23]);arrow(f,[.50 .50],[.39 .23]);arrow(f,[.84 .84],[.39 .23]);finish(f,dest,'flow_overall_model',90);
 nodeSets={{'Native grid','Recorded caps'}, {'Coherence rule','Local repairs'}, {'Bilinear surface','No extrapolation'}, {'Hidden blocks','Error comparison'}, {'Ten 3D plots','Full audit'};...
 {'Counter + gas','Raw receiver time'}, {'Nonnegative q','Integrated C'}, {'Impulse audit','Positive gas fit'}, {'Onset + clock','Lag diagnostics'}, {'Gap validation','Six curves'};...
 {'Current + past','Raw inputs'}, {'Causal features','No Q1 smoothing'}, {'PLS / boosting','Training groups'}, {'Ten-fold LOHO','Pooled / experts'}, {'OOF + horizon','Volume errors'}};
 for q=1:3,[f,~]=canvas(55,0,0);for j=1:5,x=.02+(j-1)*.198;flowbox(f,[x .25 .17 .5],nodeSets{q,j},c(1+mod(q-1,3),:));if j<5,arrow(f,[x+.17 x+.198],[.5 .5]);end;end;finish(f,dest,"flow_q"+q+"_model",55);end
end
disp("Full10 figure phase completed: "+phase);
end

function [f,L]=canvas(height,nr,nc)
f=figure('Visible','off','Color','white');apply_publication_style(f,"en","report");f.Units='centimeters';f.Position(3:4)=[16 height/10];set(f,'DefaultAxesFontSize',8,'DefaultAxesLabelFontSizeMultiplier',1,'DefaultAxesTitleFontSizeMultiplier',1,'DefaultAxesFontName','Arial','DefaultTextFontName','Arial','DefaultAxesBox','off');if nr>0,L=tiledlayout(f,nr,nc,'TileSpacing','compact','Padding','compact');else,L=[];end
end
function flowbox(f,p,txt,c)
annotation(f,'rectangle',p,'Color',c,'FaceColor',[.97 .98 .99],'LineWidth',1);annotation(f,'textbox',p,'String',txt,'EdgeColor','none','HorizontalAlignment','center','VerticalAlignment','middle','FontName','Arial','FontSize',8,'Interpreter','none','FitBoxToText','off','Margin',2);
end
function arrow(f,x,y)
annotation(f,'arrow',x,y,'Color',[.35 .35 .35],'LineWidth',.8,'HeadLength',5,'HeadWidth',5);
end
function finish(f,dest,id,height)
stem=fullfile(dest,id);out=export_publication_figure(f,stem,300,true,true);exportgraphics(f,string(stem)+".png",'Resolution',300,'Units','centimeters','Width',16,'Height',height/10,'Padding','figure');exportgraphics(f,string(stem)+".svg",'ContentType','vector','Units','centimeters','Width',16,'Height',height/10,'Padding','figure');exportgraphics(f,string(stem)+".pdf",'ContentType','vector','Units','centimeters','Width',16,'Height',height/10,'Padding','figure');savefig(f,string(stem)+".fig");rgb=double(imread(string(stem)+".png"))/255;imwrite(.2126*rgb(:,:,1)+.7152*rgb(:,:,2)+.0722*rgb(:,:,3),out.grayscale);metadata=struct('matlab_version',version,'width_mm',160,'height_mm',height,'minimum_font_pt',7.5,'backend','MATLAB');fid=fopen(string(stem)+".metadata.json",'w','n','UTF-8');fprintf(fid,'%s',jsonencode(metadata,'PrettyPrint',true));fclose(fid);close(f);
end
