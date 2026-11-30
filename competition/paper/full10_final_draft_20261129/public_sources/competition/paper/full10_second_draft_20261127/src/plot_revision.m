function plot_revision(root)
% All five revised scientific figures are drawn and exported in MATLAB.
here=fullfile(root,'competition','paper','full10_second_draft_20261127');
dst=fullfile(root,'competition','figures','full10_second_paper_20261127');
if ~isfolder(dst),mkdir(dst);end
addpath(fullfile(root,'utils'));
c=[0 .447 .698;.835 .369 0;0 .62 .45;.55 .3 .65];
gases=["CO2","CO"];

% Each diagram branch states the actual information and model dependencies.
[f,L]=canvas(146,100,1,1);delete(L);
node(f,[.12 .86 .76 .11],{'Ten labeled heats','Native spectra, oxygen counter and receiver gas'},[.95 .95 .95]);
x=[.025 .355 .685];w=.29;
labels={{'Q1: Spectral reconstruction','Gain / coherence screening','Bilinear surface + gap ridge'},...
 {'Q2: Process signals','Nonnegative flow and integral','Receiver crossing / alignment'},...
 {'Q3: Causal soft sensing','Current oxygen + optical history','Pooled tree + reference curve'}};
outputs={{'Boundary and gap validation','Recorded cap flags','Ten native-grid surfaces'},...
 {'Six curves for every heat','Flow-regime sensitivity','Receiver-window integrals'},...
 {'Whole-heat / domain tests','Matched oxygen baseline','Point and 30 s volume errors'}};
for j=1:3
 arrow(f,[.5 x(j)+w/2],[.86 .79]);node(f,[x(j) .61 w .18],labels{j},.91+.09*c(j,:));
 arrow(f,[x(j)+w/2 x(j)+w/2],[.61 .54]);node(f,[x(j) .36 w .18],outputs{j},[1 1 1]);
 arrow(f,[x(j)+w/2 .5],[.36 .27]);
end
node(f,[.12 .13 .76 .14],{'Historical source gas may be used for fitting','Target inference uses only its observed prefix','Ten reused heats; extrapolation and measurement limits retained'},[.95 .95 .95]);
finish(f,dst,'flow_overall_model',146,100);

% Q1 panels have distinct evidence roles: temporal difficulty, band-gap gain,
% padding sensitivity, and concentration of natural interventions at boundaries.
A=readtable(fullfile(root,'competition','research','b_deep5h_20261126','results','lowrank_blocks_v1','by_heat.csv'),'TextType','string');
B=readtable(fullfile(here,'figure_inputs','q1_ridge_by_heat.csv'),'TextType','string');
[f,L]=canvas(146,112,2,2);methods=["linear","PCHIP","SVD_nested_linear"];names={'Linear','PCHIP','Selected SVD'};
ax=nexttile(L);hold(ax,'on'); hh=gobjects(1,3);
for k=1:3
 y=zeros(1,3);sz=[1 3 11];
 for j=1:3, take=A.axis=="time" & A.size==sz(j) & A.method==methods(k) & A.scoring=="all";y(j)=mean(A.relative_l2(take));end
 hh(k)=plot(ax,1:3,y,'-o','Color',c(k,:),'LineWidth',1.05,'MarkerSize',4);
end
xticks(ax,1:3);xticklabels(ax,{'1','3','11'});xlabel(ax,'Missing frames');ylabel(ax,'Relative L2');title(ax,'(a) Time gaps');ylim(ax,[0 inf]);legend(ax,hh,names,'Location','southeast','Box','off','FontSize',6.7);
ax=nexttile(L);hold(ax,'on');
for k=1:4
 y=zeros(1,3);sz=[3 9 25];
 for j=1:3
  if k<4,take=A.axis=="wavelength" & A.size==sz(j) & A.method==methods(k) & A.scoring=="all";y(j)=mean(A.relative_l2(take));
  else,take=B.width==sz(j) & B.method=="ridge";y(j)=mean(B.loss(take));end
 end
 plot(ax,1:3,y,'-o','Color',c(k,:),'LineWidth',1.05,'MarkerSize',4);
end
xticks(ax,1:3);xticklabels(ax,{'3','9','25'});xlabel(ax,'Missing channels');ylabel(ax,'Relative L2');title(ax,'(b) Band gaps');ylim(ax,[0 inf]);legend(ax,[names {'Neighbor ridge'}],'Location','southeast','Box','off','FontSize',6.4);
ax=nexttile(L);Q=readtable(fullfile(here,'figure_inputs','q1_boundary.csv'),'TextType','string');
bar(ax,1:3,100*Q.recall,.6,'FaceColor',c(1,:));xticks(ax,1:3);xticklabels(ax,{'Repeated','Reflected','Shortened'});ylabel(ax,'Recall (%)');ylim(ax,[0 100]);title(ax,'(c) Edge recall');xlabel(ax,'Time-window boundary rule');
ax=nexttile(L);bar(ax,1:2,[47 6],.55,'FaceColor',c(3,:));xticks(ax,1:2);xticklabels(ax,{'Boundary','Interior'});ylim(ax,[0 53]);ylabel(ax,'Repaired nodes');title(ax,'(d) Repair counts');xlabel(ax,'First / last 15 frames vs interior');
finish(f,dst,'result_q1_lowrank_blocks',146,112);

% Onset evidence and the retrained regime-removal control share one figure.
E=readtable(fullfile(here,'figure_inputs','onset_events.csv'),'TextType','string');E=E(E.origin_s==10 & E.threshold_m3_s==1,:);
M=readtable(fullfile(here,'figure_inputs','onset_sensitivity.csv'),'TextType','string');
[f,L]=canvas(146,77,1,2);ax=nexttile(L);hold(ax,'on');
q=linspace(1.99,7.2,300);plot(ax,q,110.869./q,'--','Color',c(1,:),'LineWidth',1.1);
ordinary=E.heat~="6C02057";scatter(ax,E.early_q_m3_s(ordinary),E.onset_s(ordinary),25,c(1,:),'filled');scatter(ax,E.early_q_m3_s(~ordinary),E.onset_s(~ordinary),35,c(2,:),'d','filled');
xlabel(ax,'First-10-s oxygen rate (m3/s)');ylabel(ax,'First receiver crossing (s)');title(ax,'(a) CO2 = 1 m3/s');ylim(ax,[0 60]);xlim(ax,[1.8 7.5]);legend(ax,{'All-ten descriptive fit','Nine ordinary heats','Only high-flow heat'},'Location','northeast','Box','off','FontSize',6.4);
ax=nexttile(L);z=zeros(2,2);domains=["all","ordinary"];mm=["inv_ls","mean_time"];
for i=1:2,for j=1:2,z(i,j)=M.error(M.domain==domains(i)&M.method==mm(j));end,end
b=bar(ax,z);b(1).FaceColor=c(1,:);b(2).FaceColor=c(2,:);xticks(ax,1:2);xticklabels(ax,{'Ten heats','A5 removed'});ylabel(ax,'Held-heat MAE (s)');title(ax,'(b) Retrained MAE');ylim(ax,[0 8]);legend(ax,{'Inverse flow','Constant time'},'Location','northeast','Box','off','FontSize',7);
finish(f,dst,'result_q2_onset',146,77);

P=readtable(fullfile(here,'results','macro_metrics.csv'),'TextType','string');W=readtable(fullfile(here,'results','window_macro.csv'),'TextType','string');
[f,L]=canvas(146,78,1,2);models=["v1_selected","process","fusion"];
for panel=1:2
 ax=nexttile(L);z=zeros(3,2);
 for k=1:3,for j=1:2
  if panel==1,z(k,j)=P.rmse(P.protocol=="full"&P.model==models(k)&P.gas==gases(j))/P.rmse(P.protocol=="full"&P.model=="process"&P.gas==gases(j));
  else,z(k,j)=W.volume_rmse_m3(W.protocol=="full"&W.model==models(k)&W.gas==gases(j)&W.window_s==30)/W.volume_rmse_m3(W.protocol=="full"&W.model=="process"&W.gas==gases(j)&W.window_s==30);end
 end,end
 b=bar(ax,z);b(1).FaceColor=c(1,:);b(2).FaceColor=c(2,:);hold(ax,'on');yline(ax,1,':','Color',[.4 .4 .4]);ylim(ax,[0 1.2]);xticks(ax,1:3);xticklabels(ax,{'Original','Process','Revised'});ylabel(ax,'Error / matched process error');if panel==2,lg=legend(ax,b,{'CO2','CO'},'Orientation','horizontal','Box','off','FontSize',7);lg.Layout.Tile='south';end
 if panel==1,title(ax,'(a) Pointwise RMSE');else,title(ax,'(b) 30 s volumes');end
end
finish(f,dst,'result_q3_lowdim_comparison',146,78);

O=readtable(fullfile(here,'results','predictions.csv'),'TextType','string');O=O(O.protocol=="full",:);hs=["6B03205","6C02057"];
[f,L]=canvas(146,100,2,2);
for i=1:2,for j=1:2
 ax=nexttile(L);hold(ax,'on');a=sortrows(O(O.heat==hs(i)&O.gas==gases(j)&O.model=="fusion",:),'time_s');b=sortrows(O(O.heat==hs(i)&O.gas==gases(j)&O.model=="process",:),'time_s');assert(isequal(a.time_s,b.time_s));
 h(1)=plot(ax,a.time_s,a.truth,':','Color',[.45 .45 .45],'LineWidth',1.1);h(2)=plot(ax,a.time_s,a.prediction,'Color',c(1,:),'LineWidth',1.);h(3)=plot(ax,b.time_s,b.prediction,'--','Color',c(2,:),'LineWidth',.9);
 xlabel(ax,'Receiver time (s)');ylabel(ax,gases(j)+' (m3/s)');title(ax,hs(i)+' / '+gases(j));xlim(ax,[0 max(a.time_s)]);ylim(ax,[0 inf]);
end,end
lg=legend(ax,h,{'Observed','Revised fusion','Matched process'},'Orientation','horizontal','Box','off','FontSize',7);lg.Layout.Tile='south';
finish(f,dst,'result_q3_oof_examples',146,100);
disp('Exported five revised MATLAB figures.');
end

function [f,L]=canvas(width,height,nr,nc)
f=figure('Visible','off','Color','white');apply_publication_style(f,"en","report");f.Units='centimeters';f.Position(3:4)=[width height]/10;
set(f,'DefaultAxesFontName','Arial','DefaultTextFontName','Arial','DefaultAxesFontSize',7.5,'DefaultTextFontSize',7.5,'DefaultAxesLabelFontSizeMultiplier',1,'DefaultAxesTitleFontSizeMultiplier',1.05,'DefaultAxesBox','off','DefaultTextInterpreter','none','DefaultAxesTickLabelInterpreter','none','DefaultLegendInterpreter','none');
L=tiledlayout(f,nr,nc,'TileSpacing','compact','Padding','compact');
end
function node(f,pos,label,color)
annotation(f,'rectangle',pos,'FaceColor',color,'Color',[.35 .35 .35],'LineWidth',.8);
annotation(f,'textbox',pos,'String',label,'HorizontalAlignment','center','VerticalAlignment','middle','FontName','Arial','FontSize',7.1,'Interpreter','none','EdgeColor','none','Margin',1,'FitBoxToText','off');
end
function arrow(f,x,y)
annotation(f,'arrow',x,y,'Color',[.4 .4 .4],'LineWidth',.8);
end
function finish(f,dst,id,width,height)
stem=fullfile(dst,id);out=export_publication_figure(f,stem,300,true,true);
exportgraphics(f,string(stem)+".png",'Resolution',300,'Units','centimeters','Width',width/10,'Height',height/10,'Padding','figure');
exportgraphics(f,string(stem)+".svg",'ContentType','vector','Units','centimeters','Width',width/10,'Height',height/10,'Padding','figure');
exportgraphics(f,string(stem)+".pdf",'ContentType','vector','Units','centimeters','Width',width/10,'Height',height/10,'Padding','figure');
savefig(f,string(stem)+".fig");rgb=double(imread(string(stem)+".png"))/255;imwrite(.2126*rgb(:,:,1)+.7152*rgb(:,:,2)+.0722*rgb(:,:,3),out.grayscale);close(f);
end
