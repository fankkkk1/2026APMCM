function plot_phase1(root,stage)
% Actual MATLAB drawing/export for the first research batch.
addpath(fullfile(root,'utils'));
source=fullfile(stage,'figure_inputs');dest=fullfile(stage,'figures');
if ~isfolder(dest),mkdir(dest);end
c=[0 .447 .698;.835 .369 0;0 .62 .45;.5 .5 .5];
d=load(fullfile(source,'phase1_raw_spectra.mat'));

[f,L]=canvas(90,1,2);
ax=nexttile(L);semilogy(ax,d.flare_w,d.flare_reference,'--','Color',c(4,:),'LineWidth',1);hold(ax,'on');
semilogy(ax,d.flare_w,d.flare_event,'Color',c(1,:),'LineWidth',1);
xlabel(ax,'Wavelength (nm)');ylabel(ax,'Recorded intensity');title(ax,'(a) Coherent event');xlim(ax,[min(d.flare_w) max(d.flare_w)]);
legend(ax,{'Local time median','Selected observation'},'Box','off','FontSize',8,'Location','southeast');
ax=nexttile(L);plot(ax,d.flare_relative_t,d.flare_uv,'--','Color',c(2,:),'LineWidth',1);hold(ax,'on');
plot(ax,d.flare_relative_t,d.flare_nir,'Color',c(1,:),'LineWidth',1);xline(ax,0,':','HandleVisibility','off');
xlabel(ax,'Time from selected event (s)');ylabel(ax,'Band intensity / window median');title(ax,'(b) Band context');
legend(ax,{'350-400 nm','850-1000 nm'},'Box','off','FontSize',8,'Location','southwest');
finish(f,dest,'raw_q1_coherent_change',90);

[f,L]=canvas(90,1,2);
for j=1:2
 ax=nexttile(L);hold(ax,'on');
 if j==1,w=d.na_w;b=d.na_B;cc=d.na_C;lims=[580 602];old=590;new=598;label='(a) Na region';
 else,w=d.k_w;b=d.k_B;cc=d.k_C;lims=[760 778];old=766;new=774;label='(b) K region';end
 hb=plot(ax,w,b,'Color',c(1,:),'LineWidth',1.2);hc=plot(ax,w,cc,'--','Color',c(2,:),'LineWidth',1.2);
 ho=xline(ax,old,'--','Color',[.35 .35 .35],'LineWidth',1);hn=xline(ax,new,':','Color',[.35 .35 .35],'LineWidth',1);
 xlim(ax,lims);ylim(ax,[.65 1.05]);xlabel(ax,'Nominal wavelength (nm)');ylabel(ax,'Normalized median profile');title(ax,label);
end
lg=legend(ax,[hb hc ho hn],{'6B grid / prefix','6C grid / prefix','Original boundary','Moved boundary'},'Orientation','horizontal','NumColumns',2,'Box','off','FontSize',8);lg.Layout.Tile='south';
finish(f,dest,'raw_q3_band_boundaries',90);

E=readtable(fullfile(source,'gap_errors.csv'),'TextType','string');E=E(E.scoring=="all",:);
[f,L]=canvas(95,1,2);
for j=1:2
 ax=nexttile(L);hold(ax,'on');if j==1,axisname="time";sizes=[1 3 11];xlab='Missing frames';ttl='(a) Time gaps';else,axisname="wavelength";sizes=[3 9 25];xlab='Missing channels';ttl='(b) Wavelength gaps';end
 for m=1:2
  methods=["linear","PCHIP"];method=methods(m);
  for k=1:3
   z=E(E.axis==axisname&E.size==sizes(k)&E.method==method,:);v=z.relative_l2;
   pos=k+(m-1.5)*.18;
   scatter(ax,pos+linspace(-.035,.035,numel(v)),v,9,c(m,:),'MarkerEdgeAlpha',.35,'HandleVisibility','off');
   markers={'d','s'};hh(m)=plot(ax,pos,mean(v),markers{m},'Color',c(m,:),'MarkerFaceColor',c(m,:),'MarkerSize',5); %#ok<AGROW>
  end
 end
 xticks(ax,1:3);xticklabels(ax,string(sizes));xlim(ax,[.5 3.5]);ylim(ax,[0 max(E.relative_l2(E.axis==axisname))*1.12]);
 xlabel(ax,xlab);ylabel(ax,'Relative L2 error');title(ax,ttl);
end
lg=legend(ax,hh,{'Linear','PCHIP'},'Orientation','horizontal','Box','off','FontSize',8);lg.Layout.Tile='south';finish(f,dest,'result_q1_gap_scale',95);

T=readtable(fullfile(source,'tail_windows.csv'),'TextType','string');
[f,L]=canvas(145,3,2);heats=["6C02057","6C02059"];cuts=[376 717.5];
for row=1:3
 for j=1:2
  ax=nexttile(L);z=T(T.heat==heats(j),:);tt=z.time_s-cuts(j);hold(ax,'on');
  if row==1
   plot(ax,tt,z.co2_m3_s,'Color',c(1,:),'LineWidth',1);plot(ax,tt,z.co_m3_s,'--','Color',c(2,:),'LineWidth',1);
   ylabel(ax,'Gas reading (m3/s)');title(ax,"Heat "+heats(j));
   if j==1,legend(ax,{'CO2','CO'},'Box','off','FontSize',8,'Location','southwest');end
  elseif row==2
   stem(ax,tt,z.counter_increment_m3,'Color',c(3,:),'Marker','none','LineWidth',.8);ylabel(ax,'Counter increment (m3)');
  else
   before=tt>=-10&tt<0;plot(ax,tt,z.brightness/median(z.brightness(before)),'Color',c(1,:),'LineWidth',.9);
   yline(ax,1,':','Color',c(4,:),'HandleVisibility','off');ylabel(ax,'Brightness / pre-event median');xlabel(ax,'Time from transition (s)');
  end
  xline(ax,0,'--','Color',c(4,:),'HandleVisibility','off');xlim(ax,[-20 20]);
 end
end
finish(f,dest,'raw_q2_tail_events',145);

Q=readtable(fullfile(source,'oxygen_parameter_curves.csv'),'TextType','string');Q=Q(Q.variant=="raw",:);
F=readtable(fullfile(source,'frozen_continuous_signals.csv'),'TextType','string');
[f,L]=canvas(90,1,2);
for j=1:2
 ax=nexttile(L);hold(ax,'on');heats=["6C02057","6C02058"];z=Q(Q.heat==heats(j),:);
 [tt,~,g]=unique(z.time_s);lo=accumarray(g,z.q_fit,[],@min);hi=accumarray(g,z.q_fit,[],@max);
 hp=fill(ax,[tt;flipud(tt)],[lo;flipud(hi)],c(1,:),'FaceAlpha',.16,'EdgeColor','none');
 ref=F(F.heat==heats(j),:);hl=plot(ax,ref.time_s,ref.q_m3_s,'Color',c(1,:),'LineWidth',1.1);
 xlabel(ax,'Time (s)');ylabel(ax,'Estimated oxygen flow (m3/s)');title(ax,"Heat "+heats(j));ylim(ax,[0 28]);
end
lg=legend(ax,[hp hl],{'Nine-setting parameter envelope','Frozen reference'},'Orientation','horizontal','Box','off','FontSize',8);lg.Layout.Tile='south';
finish(f,dest,'process_q2_regularization',90);

R=readtable(fullfile(source,'residual_pairwise.csv'),'TextType','string');
[f,L]=canvas(110,1,2);
for j=1:2
 ax=nexttile(L);gas=["CO2","CO"];z=sortrows(R(R.gas==gas(j),:),'heat');
 scatter(ax,z.delta_rmse,1:height(z),22,c(j,:),'filled');hold(ax,'on');xline(ax,0,'--','Color',c(4,:));
 yticks(ax,1:height(z));yticklabels(ax,z.heat);ylim(ax,[.5 height(z)+.5]);set(ax,'YDir','reverse');
 xlabel(ax,{'Change in heat RMSE (m3/s)','Negative is better'});title(ax,gas(j));
end
finish(f,dest,'process_q3_residual_change',110);

A=readtable(fullfile(source,'ablation_macro.csv'),'TextType','string');A=A(A.protocol=="full_H0"&A.evaluation=="full",:);
names=["oxygen","process2","contrasts6","brightness4","shape82","optical93","fusion95","fusion_brightness6"];
labels=["Oxygen","Oxygen + flow","Contrast (6)","Brightness (4)","Shape (82)","Optical (93)","Fusion (95)","Brightness + process"];
[f,L]=canvas(105,1,1);ax=nexttile(L);hold(ax,'on');gas=["CO2","CO"];
for j=1:2
 values=zeros(size(names));base=A.rmse(A.model=="oxygen"&A.gas==gas(j));
 for k=1:numel(names),values(k)=A.rmse(A.model==names(k)&A.gas==gas(j))/base;end
 markers={'o','s'};hh(j)=scatter(ax,values,(1:numel(names))+(j-1.5)*.18,26,c(j,:),markers{j},'filled'); %#ok<AGROW>
end
xline(ax,1,'--','Color',c(4,:),'HandleVisibility','off');yticks(ax,1:numel(names));yticklabels(ax,labels);set(ax,'YDir','reverse');
ylim(ax,[.5 numel(names)+.5]);xlim(ax,[.8 2.7]);xlabel(ax,'RMSE / oxygen-only RMSE');
legend(ax,hh,{'CO2','CO'},'Location','southoutside','Orientation','horizontal','Box','off','FontSize',8);
finish(f,dest,'result_q3_information_blocks',105);

D=readtable(fullfile(source,'domain_macro.csv'),'TextType','string');D=D(D.horizon_s==0&D.evaluation=="full",:);
[f,L]=canvas(80,1,2);domain=["6B_to_6C","6C_to_6B"];gas=["CO2","CO"];
for j=1:2
 ax=nexttile(L);hold(ax,'on');
 for m=1:2
  names=["optical93","fusion95"];values=zeros(1,2);
  for k=1:2
   base=D.rmse(D.protocol==domain(k)&D.model=="oxygen"&D.gas==gas(j));
   values(k)=D.rmse(D.protocol==domain(k)&D.model==names(m)&D.gas==gas(j))/base;
  end
  markers={'o','s'};hh(m)=scatter(ax,values,(1:2)+(m-1.5)*.16,30,c(m,:),markers{m},'filled'); %#ok<AGROW>
 end
 xline(ax,1,'--','Color',c(4,:),'HandleVisibility','off');yticks(ax,1:2);yticklabels(ax,{'6B to 6C','6C to 6B'});ylim(ax,[.5 2.5]);set(ax,'YDir','reverse');
 xlim(ax,[.8 4.5]);xlabel(ax,'RMSE / domain oxygen baseline');title(ax,gas(j));
end
lg=legend(ax,hh,{'Optical (93)','Fusion (95)'},'Orientation','horizontal','Box','off','FontSize',8);lg.Layout.Tile='south';
finish(f,dest,'result_q3_cross_domain',80);
disp('First-batch MATLAB figures exported.');
end

function [f,L]=canvas(height,nr,nc)
f=figure('Visible','off','Color','white');apply_publication_style(f,"en","report");
f.Units='centimeters';f.Position(3:4)=[16 height/10];
set(f,'DefaultAxesFontName','Arial','DefaultTextFontName','Arial','DefaultAxesFontSize',8,'DefaultTextFontSize',8,...
 'DefaultTextInterpreter','none','DefaultAxesTickLabelInterpreter','none','DefaultLegendInterpreter','none',...
 'DefaultAxesBox','off','DefaultAxesLabelFontSizeMultiplier',1,'DefaultAxesTitleFontSizeMultiplier',1.05);
L=tiledlayout(f,nr,nc,'TileSpacing','compact','Padding','compact');
end

function finish(f,dest,id,height)
stem=fullfile(dest,id);out=export_publication_figure(f,stem,300,true,true);
exportgraphics(f,string(stem)+".png",'Resolution',300,'Units','centimeters','Width',16,'Height',height/10,'Padding','figure');
exportgraphics(f,string(stem)+".svg",'ContentType','vector','Units','centimeters','Width',16,'Height',height/10,'Padding','figure');
exportgraphics(f,string(stem)+".pdf",'ContentType','vector','Units','centimeters','Width',16,'Height',height/10,'Padding','figure');savefig(f,string(stem)+".fig");
rgb=double(imread(string(stem)+".png"))/255;imwrite(.2126*rgb(:,:,1)+.7152*rgb(:,:,2)+.0722*rgb(:,:,3),out.grayscale);
close(f);
end
