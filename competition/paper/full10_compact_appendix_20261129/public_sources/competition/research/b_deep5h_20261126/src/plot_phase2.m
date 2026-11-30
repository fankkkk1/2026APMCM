function plot_phase2(root,stage,mode)
% Native MATLAB exports from fixed, explicitly saved research tables.
if nargin<3,mode="controls";end
addpath(fullfile(root,'utils'));
src=fullfile(stage,'figure_inputs');dst=fullfile(stage,'figures');
c=[0 .447 .698;.835 .369 0;0 .62 .45;.67 .34 .63];
if mode=="clock",clock_figure(src,dst,c);return;end
if mode=="flow",overall_flow(dst,c);return;end

G=readtable(fullfile(src,'phase2_gain.csv'),'TextType','string','VariableNamingRule','preserve');
methods=["M0_raw_T9","M1_gain_T9","M2_gain_T5_W7","M3_gain_T31_W7"];
cases=["L1_M0p25","L1_M1p5","L1_M4p0","L5_M0p25","L5_M1p5","L5_M4p0"];
[f,L]=canvas(100,1,2);
for panel=1:2
 ax=nexttile(L);values=zeros(4,6);
 for i=1:4
  for j=1:6
   z=G(G.method==methods(i)&G.('case')==cases(j),:);assert(height(z)==10);
   if panel==1,values(i,j)=mean(z.repair_recall);else,values(i,j)=mean(z.recovery_rmse_ratio);end
  end
 end
 imagesc(ax,values);colormap(ax,parula(256));clim(ax,[0 1.05]);set(ax,'TickLength',[0 0]);
 xticks(ax,1:6);xticklabels(ax,{'1/.25','1/1.5','1/4','5/.25','5/1.5','5/4'});xtickangle(ax,35);
 yticks(ax,1:4);yticklabels(ax,{'Raw T9','Gain T9','Gain T5/W7','Gain T31/W7'});
 xlabel(ax,'Burst length (frames) / multiplier');
 if panel==1,title(ax,'(a) Repair recall');else,title(ax,'(b) RMSE ratio');end
 for i=1:4
  for j=1:6
   color=[0 0 0];if values(i,j)<.38,color=[1 1 1];end
   text(ax,j,i,sprintf('%.2f',values(i,j)),'HorizontalAlignment','center','Color',color,'FontSize',8);
  end
 end
 cb=colorbar(ax);cb.FontSize=8;
end
finish(f,dst,'process_q1_gain_stress',100);

D=readtable(fullfile(src,'phase2_lowrank.csv'),'TextType','string');D=D(D.scoring=="all",:);
[f,L]=canvas(135,2,2);h=gobjects(1,3);names=["linear","PCHIP","SVD_nested_linear"];
for metric=1:2
 for dim=1:2
  ax=nexttile(L);hold(ax,'on');
  if dim==1,axisname="time";sizes=[1 3 11];xlab='Missing frames';else,axisname="wavelength";sizes=[3 9 25];xlab='Missing channels';end
  maxima=0;
  for m=1:3
   for k=1:3
    z=D(D.axis==axisname&D.size==sizes(k)&D.method==names(m),:);assert(height(z)==10);
    if metric==1,v=z.relative_l2;else,v=z.rmse;end
    pos=k+(m-2)*.18;maxima=max(maxima,max(v));
    scatter(ax,pos+linspace(-.025,.025,10),v,7,c(m,:),'MarkerEdgeAlpha',.27,'HandleVisibility','off');
    marks={'d','s','^'};h(m)=plot(ax,pos,mean(v),marks{m},'Color',c(m,:),'MarkerFaceColor',c(m,:),'MarkerSize',5); %#ok<AGROW>
   end
  end
  xticks(ax,1:3);xticklabels(ax,string(sizes));xlim(ax,[.5 3.5]);ylim(ax,[0 maxima*1.1]);xlabel(ax,xlab);
  letters=['a','b';'c','d'];title(ax,"("+letters(metric,dim)+") "+axisname+" gaps");
  if metric==1,ylabel(ax,'Relative L2 error');else,ylabel(ax,'Recorded-intensity RMSE');end
 end
end
lg=legend(ax,h,{'Linear','PCHIP','Nested SVD + linear'},'Box','off','FontSize',8,'Orientation','horizontal');lg.Layout.Tile='south';
finish(f,dst,'result_q1_lowrank_blocks',135);

Q=readtable(fullfile(src,'phase2_curvature.csv'),'TextType','string');
[f,L]=canvas(100,1,2);h=gobjects(1,4);heats=["6C02057","6C02058"];styles={'-','--',':','-.'};spacings=[2.5 5 10 20];
for j=1:2
 ax=nexttile(L);hold(ax,'on');
 for k=1:4
  z=sortrows(Q(Q.heat==heats(j)&Q.spacing_s==spacings(k),:),'eta');assert(height(z)==6);
  h(k)=semilogx(ax,z.eta,z.q_max,styles{k},'Color',c(k,:),'LineWidth',1.25); %#ok<AGROW>
 end
 set(ax,'XScale','log');xlim(ax,[1e-7 1e-2]);xticks(ax,[1e-7 1e-5 1e-3]);ylim(ax,[0 28]);
 xlabel(ax,'Dimensionless curvature penalty eta');ylabel(ax,'Peak on 0.5 s grid (m3/s)');title(ax,"Heat "+heats(j));
end
lg=legend(ax,h,{'2.5 s knots','5 s knots','10 s knots','20 s knots'},'Box','off','FontSize',8,'NumColumns',2);lg.Layout.Tile='south';
finish(f,dst,'result_q2_curvature_limits',100);

R=readtable(fullfile(src,'phase2_representations.csv'),'TextType','string');R=R(R.horizon_s==0&R.evaluation=="full",:);
[f,L]=canvas(110,1,2);h=gobjects(1,2);gases=["CO2","CO"];
for panel=1:2
 ax=nexttile(L);hold(ax,'on');
 if panel==1
  models=["base93","quad93","edge93","uv93","contrast6","optical"];
  labels={'Base 93','Integral bins','Moved bins','UV subtraction','Contrast 6','Nested optical'};
 else
  models=["base95","quad95","edge95","uv95","C_brightness5","fusion"];
  labels={'Base 95','Integral bins','Moved bins','UV subtraction','Oxygen + brightness','Nested fusion'};
 end
 maximum=1;
 for j=1:2
  values=zeros(1,6);
  if panel==1,base=R.rmse(R.model=="base93"&R.kind=="fixed"&R.gas==gases(j));
  else,base=R.rmse(R.model=="oxygen"&R.kind=="fixed"&R.gas==gases(j));end
  for k=1:6
   kind="fixed";if k==6,kind="nested";end
   values(k)=R.rmse(R.model==models(k)&R.kind==kind&R.gas==gases(j))/base;
  end
  maximum=max(maximum,max(values));marks={'o','s'};
  h(j)=scatter(ax,values,(1:6)+(j-1.5)*.18,25,c(j,:),marks{j},'filled'); %#ok<AGROW>
 end
 xline(ax,1,'--','Color',[.5 .5 .5],'HandleVisibility','off');yticks(ax,1:6);yticklabels(ax,labels);ylim(ax,[.5 6.5]);set(ax,'YDir','reverse');
 xlim(ax,[.9 maximum+.06]);
 if panel==1,xlabel(ax,{'RMSE / base optical RMSE','Same gas and receiver targets'});title(ax,'(a) Optical controls');
 else,xlabel(ax,{'RMSE / oxygen-only RMSE','Same gas and receiver targets'});title(ax,'(b) Fusion controls');end
end
lg=legend(ax,h,{'CO2','CO'},'Box','off','FontSize',8,'Orientation','horizontal');lg.Layout.Tile='south';
finish(f,dst,'process_q3_representation_controls',110);

J=readtable(fullfile(src,'phase2_jitter.csv'),'TextType','string');J=J(J.evaluation=="full",:);
[f,L]=canvas(90,1,2);h=gobjects(1,4);models=["base93","edge93","contrast6","C_contrast7"];
for j=1:2
 ax=nexttile(L);hold(ax,'on');
 for k=1:4
  z=sortrows(J(J.gas==gases(j)&J.model==models(k),:),'delta_nm');assert(height(z)==5);
  h(k)=plot(ax,z.delta_nm,z.rmse./z.rmse_nominal,styles{k},'Color',c(k,:),'LineWidth',1.15); %#ok<AGROW>
 end
 yline(ax,1,':','Color',[.5 .5 .5],'HandleVisibility','off');xticks(ax,[-1 -.5 0 .5 1]);
 xlabel(ax,'Held-heat wavelength-axis shift (nm)');ylabel(ax,'RMSE / corresponding nominal RMSE');title(ax,gases(j));
end
lg=legend(ax,h,{'Base 93','Moved bins 93','Contrast 6','Oxygen + contrast'},'Box','off','FontSize',8,'NumColumns',2);lg.Layout.Tile='south';
finish(f,dst,'result_q3_axis_jitter',90);

overall_flow(dst,c);
disp('Second-batch control figures exported in MATLAB.');
end

function clock_figure(src,dst,c)
P=readtable(fullfile(src,'phase2_clock_profiles.csv'),'TextType','string');
C=readtable(fullfile(src,'phase2_clock_choices.csv'),'TextType','string');
D=readtable(fullfile(src,'phase2_clock_paired.csv'),'TextType','string');D=D(D.evaluation=="full",:);
[f,L]=canvas(155,2,2);ax=nexttile(L);tau=[0 10 20 30];k=[0 50 100 150 250 400];values=zeros(4,6);
for i=1:4
 for j=1:6,z=P(P.tau0_s==tau(i)&P.k_m3==k(j),:);assert(height(z)==10);values(i,j)=mean(z.relative_excess_loss);end
end
imagesc(ax,100*values);colormap(ax,parula(256));
xticks(ax,1:6);xticklabels(ax,string(k));yticks(ax,1:4);yticklabels(ax,string(tau));
xlabel(ax,'Candidate k (m3)');ylabel(ax,'Candidate tau0 (s)');title(ax,'(a) Excess loss (%)');cb=colorbar(ax);cb.FontSize=8;
ax=nexttile(L);C=sortrows(C,'heat');bar(ax,1:height(C),C.near_optimal_count,'FaceColor',c(1,:),'EdgeColor','none');
ylim(ax,[0 24]);xticks(ax,1:10);xticklabels(ax,string(1:10));xlabel(ax,'Held attachment');ylabel(ax,'Candidates within 5% of minimum');title(ax,'(b) Near-optima');
ax=nexttile(L,[1 2]);hold(ax,'on');gases=["CO2","CO"];heats=sort(unique(D.heat));
for j=1:2
 z=sortrows(D(D.gas==gases(j),:),'heat');assert(isequal(z.heat,heats));marks={'o','s'};
 h(j)=scatter(ax,z.delta_rmse,(1:10)+(j-1.5)*.16,23,c(j,:),marks{j},'filled'); %#ok<AGROW>
end
xline(ax,0,'--','Color',[.5 .5 .5],'HandleVisibility','off');yticks(ax,1:10);yticklabels(ax,string(1:10));
ylim(ax,[.5 10.5]);set(ax,'YDir','reverse');ylabel(ax,'Held attachment');
xlabel(ax,{'Aligned-clock RMSE minus zero-clock RMSE (m3/s)','Negative is better; same 686-dimensional source state'});title(ax,'(c) Paired errors');
lg=legend(ax,h,{'CO2','CO'},'Box','off','FontSize',8,'Orientation','horizontal');lg.Layout.Tile='south';
finish(f,dst,'result_q2_clock_profiles',155);
end

function overall_flow(dst,c)
[f,~]=canvas(130,1,1);delete(findall(f,'Type','tiledlayout'));
% A method diagram has annotation objects rather than unused numerical axes.
drawnode(f,[.15 .89 .7 .075],sprintf('Ten heats: raw spectra,\noxygen counter and gas readings'),[.95 .95 .95],.15);
x=[.025 .355 .685];width=.29;y=[.70 .52 .34 .16];height=.105;
labels={sprintf('Q1: Recorded spectrum'),sprintf('Q2: Signals and alignment'),sprintf('Q3: Causal soft sensing');
 sprintf('Gain / local repair\nSVD and interpolation'),sprintf('Nonnegative flow\nIntegrated counter fitting'),sprintf('Raw prefix features\nCurrent / past oxygen');
 sprintf('Matched injections and gaps\nSaturation lower bound'),sprintf('Tail / smoothing sensitivity\nSource-clock profiles'),sprintf('Whole-heat / domain tests\nNested fusion controls');
 sprintf('Repair / gap-scale evidence'),sprintf('Continuous signals\nApparent-delay limits'),sprintf('Predictive errors\nSpectral-increment evidence')};
for j=1:3
 flowarrow(f,[.5 x(j)+width/2],[.89 y(1)+height]);
 for i=1:4
  fill=[1 1 1];if i==1,fill=.9+.1*c(j,:);end
  drawnode(f,[x(j) y(i) width height],labels{i,j},fill,0);
  if i<4,flowarrow(f,[x(j)+width/2 x(j)+width/2],[y(i) y(i+1)+height]);end
 end
 flowarrow(f,[x(j)+width/2 .5],[y(4) .04+.065]);
end
drawnode(f,[.15 .04 .7 .065],'Audited evidence and revision recommendations',[.95 .95 .95],.15);
finish(f,dst,'flow_overall_model',130);
end

function flowarrow(f,x,y)
annotation(f,'arrow',.03+.94*x,.03+.94*y,'Color',[.4 .4 .4],'LineWidth',.8);
end

function drawnode(f,pos,label,fill,curvature)
pos=[.03+.94*pos(1:2),.94*pos(3:4)];kind='rectangle';if curvature>0,kind='ellipse';end
annotation(f,kind,pos,'FaceColor',fill,'Color',[.4 .4 .4],'LineWidth',.8);
annotation(f,'textbox',pos,'String',label,'HorizontalAlignment','center','VerticalAlignment','middle',...
 'FontName','Arial','FontSize',8,'Interpreter','none','EdgeColor','none','Margin',1,'FitBoxToText','off');
end

function [f,L]=canvas(height,nr,nc)
f=figure('Visible','off','Color','white');apply_publication_style(f,"en","report");
f.Units='centimeters';f.Position(3:4)=[16 height/10];
set(f,'DefaultAxesFontName','Arial','DefaultTextFontName','Arial','DefaultAxesFontSize',8,'DefaultTextFontSize',8,...
 'DefaultTextInterpreter','none','DefaultAxesTickLabelInterpreter','none','DefaultLegendInterpreter','none',...
 'DefaultAxesBox','off','DefaultAxesLabelFontSizeMultiplier',1,'DefaultAxesTitleFontSizeMultiplier',1.05);
L=tiledlayout(f,nr,nc,'TileSpacing','compact','Padding','compact');
end

function finish(f,dst,id,height)
stem=fullfile(dst,id);out=export_publication_figure(f,stem,300,true,true);
exportgraphics(f,string(stem)+".png",'Resolution',300,'Units','centimeters','Width',16,'Height',height/10,'Padding','figure');
exportgraphics(f,string(stem)+".svg",'ContentType','vector','Units','centimeters','Width',16,'Height',height/10,'Padding','figure');
exportgraphics(f,string(stem)+".pdf",'ContentType','vector','Units','centimeters','Width',16,'Height',height/10,'Padding','figure');savefig(f,string(stem)+".fig");
rgb=double(imread(string(stem)+".png"))/255;imwrite(.2126*rgb(:,:,1)+.7152*rgb(:,:,2)+.0722*rgb(:,:,3),out.grayscale);close(f);
end
