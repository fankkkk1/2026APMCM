function plot_q1_closed(root)
% All five revised scientific figures are drawn and exported in MATLAB.
here=fullfile(root,'competition','paper','full10_second_draft_20261127_q1_resolved');
dst=fullfile(root,'competition','figures','full10_second_paper_q1_closed_20261127');
if ~isfolder(dst),mkdir(dst);end
addpath(fullfile(root,'utils'));
c=[0 .447 .698;.835 .369 0;0 .62 .45;.55 .3 .65];
gases=["CO2","CO"];

% Each diagram branch states the actual information and model dependencies.
[f,L]=canvas(146,100,1,1);delete(L);
node(f,[.12 .86 .76 .11],{'Ten labeled heats','Native spectra, oxygen counter and receiver gas'},[.95 .95 .95]);
x=[.025 .355 .685];w=.29;
labels={{'Q1: Spectral reconstruction','Gain / coherence / veto','Bilinear surface + gap ridge'},...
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
ax=nexttile(L);Q=readtable(fullfile(here,'figure_inputs','q1_consensus_injection_macro.csv'),'TextType','string');
factors=[.5 1.5 2.5];methods=["proposal","context_veto"];z=zeros(3,2);
for i=1:3,for j=1:2,z(i,j)=100*Q.recall(abs(Q.factor-factors(i))<1e-12 & Q.method==methods(j));end,end
b=bar(ax,z);b(1).FaceColor=c(1,:);b(2).FaceColor=c(2,:);xticks(ax,1:3);xticklabels(ax,{'0.5x','1.5x','2.5x'});ylabel(ax,'Recall (%)');ylim(ax,[0 100]);title(ax,'(c) Boundary recall');xlabel(ax,'Injected multiplier');legend(ax,{'Proposal','With veto'},'Location','northwest','Box','off','FontSize',6.5);
ax=nexttile(L);Q=readtable(fullfile(here,'results','q1_resolution_by_heat.csv'));z=[sum(Q.boundary_proposed) sum(Q.proposed-Q.boundary_proposed);sum(Q.boundary_adopted) sum(Q.adopted-Q.boundary_adopted)];
b=bar(ax,z);b(1).FaceColor=c(3,:);b(2).FaceColor=c(4,:);xticks(ax,1:2);xticklabels(ax,{'Proposal','Final'});ylim(ax,[0 55]);ylabel(ax,'Repaired nodes');title(ax,'(d) Node counts');legend(ax,{'Boundary','Interior'},'Location','northeast','Box','off','FontSize',6.5);
finish(f,dst,'result_q1_lowrank_blocks',146,112);

S=load(fullfile(here,'figure_inputs','surfaces.mat'));
for group=1:2
 [f,L]=canvas(146,157,3,2);
 for j=1:5
  k=(group-1)*5+j;ax=nexttile(L);surface_panel(ax,S,k,sprintf('(%c) A%d: %s','a'+j-1,k,string(S.(sprintf('heat%d',k)))));
 end
 ax=nexttile(L);axis(ax,'off');text(ax,.02,.9,{'Native coordinate surface','Displayed as log10(I + 1)','46 accepted node repairs','7 boundary records retained','Magenta: capped positions','No peak-height extrapolation'},'FontSize',7.5,'VerticalAlignment','top');
 colormap(f,parula(128));finish(f,dst,sprintf('result_q1_surfaces_%d',group),146,157);
end
disp('Exported four Q1-resolution figures in MATLAB.');
end

function surface_panel(ax,S,k,label)
t=S.(sprintf('t%d',k));w=S.(sprintf('w%d',k));z=S.(sprintf('z%d',k));
surf(ax,w,t,z,'EdgeColor','none');view(ax,[-37 33]);hold(ax,'on');
ct=S.(sprintf('cap_t%d',k));cw=S.(sprintf('cap_w%d',k));
if ~isempty(ct),scatter3(ax,cw,ct,repmat(log10(65536)+.035,size(ct)),2.5,[.7 0 .5],'filled');end
title(ax,label,'FontWeight','normal');xlabel(ax,'Wavelength (nm)');ylabel(ax,'Time (s)');zlabel(ax,'log10(I + 1)');
xlim(ax,[min(w) max(w)]);ylim(ax,[min(t) max(t)]);zlim(ax,[0 5]);clim(ax,[0 5]);xticks(ax,[400 700 1000]);yticks(ax,[0 300 600]);zticks(ax,[0 2 4]);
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
