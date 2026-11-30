function plot_figures_v3(root, mode)
% Draw six approved figure groups from frozen data, with no model fitting.
% Comparison-only export: plot_figures_v3(root,"pilot").
if nargin<2,mode="full";end
here=fullfile(root,'competition','paper','full10_third_draft_20261128');
src=fullfile(here,'figure_inputs');dst=fullfile(root,'competition','figures','full10_third_paper_20261128');
addpath(fullfile(root,'utils'));
if mode=="pilot"
    dst=fullfile(dst,'_pilot');if ~isfolder(dst),mkdir(dst);end
    comparison(src,dst);fprintf('V3 pilot comparison exported in MATLAB.\n');return
end
if mode=="flow",overall(dst);return;end
if mode=="q1validation"
    q1_validation(root,here,src,dst);
    fprintf('V3: Q1 redundant line styles exported in MATLAB.\n');return
end
if mode=="details"
    q1_validation(root,here,src,dst);examples(src,dst);
    fprintf('V3: two local layout corrections exported in MATLAB.\n');return
end
overall(dst);optical(src,dst);surfaces(src,dst);q1_validation(root,here,src,dst);
onset(src,dst);clock(src,dst);comparison(src,dst);examples(src,dst);horizons(src,dst);
fprintf('V3: all ten affected logical figures exported in MATLAB.\n');
end

function overall(dst)
[f,L]=canvas(90,1,1);delete(L);
gray=[.28 .28 .28];blue=[0 .447 .698];
annotation(f,'textbox',[.025 .94 .03 .04],'String','a','FontName','Arial','FontWeight','bold','FontSize',9,'EdgeColor','none','Margin',0);
xx=[.05 .08 .18 .21 .21 .18 .08 .05 .05];yy=[.84 .68 .68 .84 .91 .94 .94 .91 .84];
for j=1:numel(xx)-1,annotation(f,'line',xx(j:j+1),yy(j:j+1),'Color',gray,'LineWidth',.8);end
annotation(f,'rectangle',[.09 .705 .08 .10],'FaceColor',[.68 .75 .80],'Color',[.68 .75 .80]);
arrow(f,[.13 .99],[.13 .79],'-',blue);
annotation(f,'textbox',[.025 .945 .085 .04],'String','C(t)','FontName','Arial','FontSize',8,'HorizontalAlignment','center','EdgeColor','none','Margin',0);
annotation(f,'textbox',[.045 .637 .17 .04],'String','Converter','FontName','Arial','FontSize',8,'HorizontalAlignment','center','EdgeColor','none','Margin',0);
px=[.20 .28 .60 .67];py=[.91 .96 .96 .875];
for j=1:3,annotation(f,'line',px(j:j+1),py(j:j+1),'Color',[.58 .58 .58],'LineWidth',2);end
arrow(f,[.40 .96],[.51 .96],'-',gray);
annotation(f,'textbox',[.27 .885 .35 .05],'String','Downstream response','FontName','Arial','FontSize',8,'HorizontalAlignment','center','EdgeColor','none','Margin',0);
arrow(f,[.21 .86],[.32 .79],'-',gray);
node(f,[.32 .705 .25 .14],{'USB4000','Mouth spectrum I(t, λ)'},[.97 .97 .97]);
arrow(f,[.66 .875],[.70 .875],'-',gray);
node(f,[.70 .785 .27 .14],{'Raman receiver','CO₂(v), CO(v)'},[.97 .97 .97]);
annotation(f,'textbox',[.685 .66 .29 .085],'String',{'Source gas: fitting','Target gas: scoring only'},'FontName','Arial','FontSize',7.9,'HorizontalAlignment','center','EdgeColor','none','Margin',0);
annotation(f,'line',[.025 .975],[.625 .625],'Color',[.8 .8 .8],'LineWidth',.6);
annotation(f,'textbox',[.025 .58 .03 .04],'String','b','FontName','Arial','FontWeight','bold','FontSize',9,'EdgeColor','none','Margin',0);
xs=[.025 .355 .685];wid=.29;
inputs={{'Q1: full-record spectra'},{'Q2: full C and receiver gas'},...
    {'Q3: target prefix I, C','Frozen source models'}};
models={{'Gain / coherence screen','Boundary consensus','Native-grid surface'},...
    {'Nonnegative q and integral','Nonnegative gas integrals','Receiver timing diagnostics'},...
    {'Five causal histories','0.5 pooled tree +','0.5 historical reference'}};
outputs={{'Ten surfaces','Matched gap validation'},{'Six curves per heat','Timing / regime tests'},...
    {'Current gas estimate','Whole-heat validation'}};
for j=1:3
    node(f,[xs(j) .49 wid .085],inputs{j},[.95 .96 .97]);
    arrow(f,[xs(j)+wid/2 .49],[xs(j)+wid/2 .43],'-',gray);
    node(f,[xs(j) .24 wid .19],models{j},[1 1 1]);
    arrow(f,[xs(j)+wid/2 .24],[xs(j)+wid/2 .18],'-',gray);
    node(f,[xs(j) .065 wid .115],outputs{j},[.95 .96 .97]);
end
finish(f,dst,'flow_overall_model',90);
end

function optical(src,dst)
d=load(fullfile(src,'v3_optical_overview.mat'));
[f,L]=canvas(86,2,2);
ax=nexttile(L,1,[1 2]);
surf(ax,d.display_time_s,d.display_wavelength_nm,d.display_log_intensity','EdgeColor','none','FaceColor','interp');
view(ax,2);colormap(ax,parula(128));clim(ax,d.log_limits);
xlim(ax,[min(d.native_time_s) max(d.native_time_s)]);ylim(ax,[min(d.native_wavelength_nm) max(d.native_wavelength_nm)]);
hold(ax,'on');xline(ax,d.flare_absolute_time_s,'--','Color',[.1 .1 .1],'LineWidth',.9);
xlabel(ax,'Time (s)');ylabel(ax,'Wavelength (nm)');title(ax,'a  A3 overview','FontWeight','normal');
cb=colorbar(ax);cb.Label.String='log_{10}(I + 1)';cb.FontSize=8;
ax=nexttile(L,3);hold(ax,'on');
h(1)=semilogy(ax,d.flare_w,d.flare_reference,'--','Color',[.55 .55 .55],'LineWidth',.9);
h(2)=semilogy(ax,d.flare_w,d.flare_event,'-','Color',[.1 .1 .1],'LineWidth',1.05);
set(ax,'YScale','log');xlim(ax,[min(d.flare_w) max(d.flare_w)]);
xlabel(ax,'Wavelength (nm)');ylabel(ax,'Recorded intensity');title(ax,'b  At 691 s','FontWeight','normal');
legend(ax,h,{'Local median','Selected record'},'Location','southeast','Box','off','FontSize',7.8);
ax=nexttile(L,4);hold(ax,'on');
h(1)=plot(ax,d.flare_relative_t,d.flare_uv,'--','Color',[.835 .369 0],'LineWidth',1.0);
h(2)=plot(ax,d.flare_relative_t,d.flare_nir,'-','Color',[0 .447 .698],'LineWidth',1.0);
xline(ax,0,':','Color',[.3 .3 .3],'HandleVisibility','off');xlim(ax,[-10 10]);
xlabel(ax,'Time from event (s)');ylabel(ax,'Band / window median');title(ax,'c  Band histories','FontWeight','normal');
legend(ax,h,{'350-400 nm','850-1000 nm'},'Location','southwest','Box','off','FontSize',7.8);
finish(f,dst,'raw_q1_coherent_change',86);
end

function surfaces(src,dst)
S=load(fullfile(src,'surfaces.mat'));
for group=1:2
    [f,L]=canvas(157,3,2);
    for j=1:5
        k=(group-1)*5+j;ax=nexttile(L);
        t=S.(sprintf('t%d',k));w=S.(sprintf('w%d',k));z=S.(sprintf('z%d',k));
        surf(ax,w,t,z,'EdgeColor','none');view(ax,[-37 33]);hold(ax,'on');
        ct=S.(sprintf('cap_t%d',k));cw=S.(sprintf('cap_w%d',k));
        if ~isempty(ct),scatter3(ax,cw,ct,repmat(log10(65536)+.035,size(ct)),2.5,[.7 0 .5],'filled');end
        title(ax,sprintf('%c  A%d: %s','a'+j-1,k,string(S.(sprintf('heat%d',k)))),'FontWeight','normal');
        xlabel(ax,'Wavelength (nm)');ylabel(ax,'Time (s)');zlabel(ax,'log_{10}(I + 1)');
        xlim(ax,[min(w) max(w)]);ylim(ax,[min(t) max(t)]);zlim(ax,[0 5]);clim(ax,[0 5]);
        xticks(ax,[400 700 1000]);yticks(ax,[0 300 600]);zticks(ax,[0 2 4]);
    end
    ax=nexttile(L);axis(ax,'off');clim(ax,[0 5]);
    text(ax,.03,.85,{'Shared log intensity scale','Magenta: recorded cap','No peak-height extrapolation'},...
        'FontSize',8.1,'VerticalAlignment','top','Units','normalized');
    cb=colorbar(ax,'southoutside');cb.Ticks=[0 1 2 3 4 5];cb.FontSize=8;
    cb.Label.String='log_{10}(I + 1)';colormap(f,parula(128));
    finish(f,dst,sprintf('result_q1_surfaces_%d',group),157);
end
end

function q1_validation(root,here,src,dst)
A=readtable(fullfile(root,'competition','research','b_deep5h_20261126','results','lowrank_blocks_v1','by_heat.csv'),'TextType','string');
B=readtable(fullfile(src,'q1_ridge_by_heat.csv'),'TextType','string');
Q=readtable(fullfile(src,'q1_consensus_injection_macro.csv'),'TextType','string');
C=readtable(fullfile(here,'results','q1_resolution_by_heat.csv'));
colors=palette();methods=["linear","PCHIP","SVD_nested_linear"];names={'Linear','PCHIP','Selected SVD'};
lineStyles={'-o','--s',':d','-.^'};
[f,L]=canvas(112,2,2);
for panel=1:2
    ax=nexttile(L);hold(ax,'on');
    if panel==1,sizes=[1 3 11];axisName="time";nmethods=3;else,sizes=[3 9 25];axisName="wavelength";nmethods=4;end
    hh=gobjects(1,nmethods);
    for m=1:nmethods
        yy=zeros(1,3);
        for j=1:3
            if m<=3
                take=A.axis==axisName & A.size==sizes(j) & A.method==methods(m) & A.scoring=="all";
                assert(sum(take)==10);yy(j)=mean(A.relative_l2(take));
            else
                take=B.width==sizes(j) & B.method=="ridge";assert(sum(take)==10);yy(j)=mean(B.loss(take));
            end
        end
        hh(m)=plot(ax,sizes,yy,lineStyles{m},'Color',colors(m,:),'LineWidth',1.05,'MarkerSize',3.5);
    end
    xticks(ax,sizes);ylabel(ax,'Relative L_2 error');ylim(ax,[0 inf]);
    if panel==1
        title(ax,'a  Whole-frame gaps','FontWeight','normal');xlabel(ax,'Missing frames');labels=names;
    else
        title(ax,'b  Spectral gaps','FontWeight','normal');xlabel(ax,'Missing channels');labels=[names {'Neighbor ridge'}];
    end
    legend(ax,hh,labels,'Location','southeast','Box','off','FontSize',7.6);
end
ax=nexttile(L);hold(ax,'on');factors=[.5 1.5 2.5];mm=["proposal","context_veto"];y=zeros(3,2);
for i=1:3,for j=1:2,y(i,j)=100*Q.recall(abs(Q.factor-factors(i))<1e-12 & Q.method==mm(j));end,end
h(1)=plot(ax,factors,y(:,1),'o','Color',colors(1,:),'MarkerFaceColor',colors(1,:),'MarkerSize',4.8,'LineStyle','none');
h(2)=plot(ax,factors,y(:,2),'o','Color',colors(2,:),'MarkerSize',7,'LineWidth',1.05,'LineStyle','none');
xticks(ax,factors);xticklabels(ax,{'0.5x','1.5x','2.5x'});ylim(ax,[0 100]);xlim(ax,[.2 2.8]);
xlabel(ax,'Injected multiplier');ylabel(ax,'Recall (%)');title(ax,'c  Boundary recall','FontWeight','normal');
legend(ax,h,{'Proposal','With veto'},'Location','northwest','Box','off','FontSize',7.8);
ax=nexttile(L);counts=[sum(C.boundary_proposed),sum(C.proposed-C.boundary_proposed);...
    sum(C.boundary_adopted),sum(C.adopted-C.boundary_adopted)];
b=bar(ax,counts,'stacked','BarWidth',.55);b(1).FaceColor=colors(3,:);b(2).FaceColor=colors(4,:);
xticks(ax,1:2);xticklabels(ax,{'Proposed','Adopted'});ylim(ax,[0 60]);ylabel(ax,'Nodes');
title(ax,'d  Repair counts','FontWeight','normal');
for j=1:2,text(ax,j,sum(counts(j,:))+2.5,string(sum(counts(j,:))),'HorizontalAlignment','center','FontSize',8);end
xlim(ax,[.45 3.05]);
text(ax,2.32,counts(2,1)/2,'Boundary','FontSize',7.8,'Color',[.15 .15 .15]);
text(ax,2.32,counts(2,1)+counts(2,2)/2,'Interior','FontSize',7.8,'Color',[.15 .15 .15]);
finish(f,dst,'result_q1_lowrank_blocks',112);
end

function onset(src,dst)
E=readtable(fullfile(src,'onset_events.csv'),'TextType','string');E=E(E.origin_s==10 & E.threshold_m3_s==1,:);
M=readtable(fullfile(src,'onset_sensitivity.csv'),'TextType','string');assert(height(E)==10);
high=E.heat=="6C02057";colors=palette();[f,L]=canvas(84,1,2);
ax=nexttile(L);hold(ax,'on');left=max(E.early_q_m3_s(~high));right=E.early_q_m3_s(high);
patch(ax,[left right right left],[0 0 62 62],[.94 .94 .94],'EdgeColor','none','HandleVisibility','off');
q=linspace(1.99,7.2,300);h(1)=plot(ax,q,110.869./q,'--','Color',colors(1,:),'LineWidth',1.0);
h(2)=scatter(ax,E.early_q_m3_s(~high),E.onset_s(~high),20,[.35 .35 .35],'filled');
h(3)=scatter(ax,E.early_q_m3_s(high),E.onset_s(high),37,[.1 .1 .1],'d','LineWidth',1.1);
text(ax,4.7,8,{'No observed heats','in this early-flow interval'},'HorizontalAlignment','center','FontSize',7.6,'Color',[.35 .35 .35]);
xlabel(ax,{'First-10-s oxygen rate','(m^3/s)'});ylabel(ax,'Receiver crossing time (s)');
title(ax,'a  Receiver onset','FontWeight','normal');xlim(ax,[1.8 7.5]);ylim(ax,[0 62]);
legend(ax,h,{'Descriptive 1/q fit','Other nine heats','A5: only high-flow heat'},'Location','northeast','Box','off','FontSize',7.5);
ax=nexttile(L);z=zeros(2,2);domains=["all","ordinary"];methods=["inv_ls","mean_time"];
for i=1:2,for j=1:2,z(i,j)=M.error(M.domain==domains(i)&M.method==methods(j));end,end
b=bar(ax,z);b(1).FaceColor=colors(1,:);b(2).FaceColor=colors(2,:);
xticks(ax,1:2);xticklabels(ax,{'All 10','A5 removed'});ylabel(ax,'Held-heat MAE (s)');ylim(ax,[0 8.5]);
title(ax,'b  Held-heat MAE','FontWeight','normal');
for j=1:2,text(ax,b(j).XEndPoints,b(j).YEndPoints+.15,compose('%.2f',b(j).YData),'HorizontalAlignment','center','FontSize',8);end
lg=legend(ax,b,{'Inverse flow','Constant time'},'Orientation','horizontal','Box','off','FontSize',8);lg.Layout.Tile='south';
finish(f,dst,'result_q2_onset',84);
end

function clock(src,dst)
P=readtable(fullfile(src,'clock_profiles.csv'),'TextType','string');C=readtable(fullfile(src,'clock_choices.csv'),'TextType','string');
D=readtable(fullfile(src,'clock_paired.csv'),'TextType','string');D=D(D.evaluation=="full",:);
tau=[0 10 20 30];k=[0 50 100 150 250 400];values=zeros(4,6);
for i=1:4,for j=1:6,z=P(P.tau0_s==tau(i)&P.k_m3==k(j),:);assert(height(z)==10);values(i,j)=mean(z.relative_excess_loss);end,end
[f,L]=canvas(112,2,2);ax=nexttile(L);[K,T]=meshgrid(k,tau);
scatter(ax,K(:),T(:),88,100*values(:),'s','filled');colormap(ax,parula(128));
clim(ax,[0 max(100*values,[],'all')]);
xlim(ax,[-25 425]);ylim(ax,[-3 33]);xticks(ax,k);yticks(ax,tau);xlabel(ax,'k (m^3)');ylabel(ax,'\tau_0 (s)');
title(ax,'a  Clock candidates','FontWeight','normal');cb=colorbar(ax);cb.FontSize=7.8;cb.Label.String='Mean excess loss (%)';
ax=nexttile(L);C=sortrows(C,'heat');bar(ax,1:10,C.near_optimal_count,'FaceColor',[0 .447 .698],'EdgeColor','none');
xticks(ax,1:10);xticklabels(ax,compose('A%d',1:10));ylim(ax,[0 24]);
xlabel(ax,'Held heat');ylabel(ax,'Candidates within 5% of minimum');title(ax,'b  Near-optima','FontWeight','normal');
ax=nexttile(L,[1 2]);hold(ax,'on');colors=palette();gases=["CO2","CO"];heats=sort(unique(D.heat));
for j=1:2
    z=sortrows(D(D.gas==gases(j),:),'heat');assert(isequal(z.heat,heats));marks={'o','s'};
    h(j)=scatter(ax,z.delta_rmse,(1:10)+(j-1.5)*.18,22,colors(j,:),marks{j},'filled'); %#ok<AGROW>
end
xline(ax,0,'--','Color',[.55 .55 .55],'HandleVisibility','off');yticks(ax,1:10);yticklabels(ax,compose('A%d',1:10));
ylim(ax,[.5 10.5]);set(ax,'YDir','reverse');ylabel(ax,'Held heat');
xlabel(ax,'Aligned minus zero-clock RMSE (m^3/s)');title(ax,'c  Alignment errors','FontWeight','normal');
lg=legend(ax,h,{'CO_2','CO'},'Box','off','FontSize',8,'Orientation','horizontal');lg.Layout.Tile='south';
finish(f,dst,'result_q2_clock_profiles',112);
end

function comparison(src,dst)
D=readtable(fullfile(src,'v3_metric_differences.csv'),'TextType','string');[f,L]=canvas(100,2,2);
metrics=["point_rmse","window30_rmse"];gases=["CO2","CO"];names={'CO_2','CO'};colors=palette();
for row=1:2,for col=1:2
    ax=nexttile(L);hold(ax,'on');z=sortrows(D(D.metric==metrics(row)&D.gas==gases(col),:),'attachment');assert(height(z)==10);
    ordinary=z.attachment~=5;scatter(ax,z.delta(ordinary),z.attachment(ordinary),18,colors(1,:),'filled');
    scatter(ax,z.delta(~ordinary),z.attachment(~ordinary),28,colors(1,:),'d','LineWidth',1.1);
    scatter(ax,mean(z.delta),11,25,[.1 .1 .1],'d','filled');
    xline(ax,0,'--','Color',[.55 .55 .55],'HandleVisibility','off');yline(ax,10.5,':','Color',[.8 .8 .8],'HandleVisibility','off');
    yticks(ax,1:11);yticklabels(ax,[compose('A%d',1:10),"Mean"]);ylim(ax,[.5 11.5]);set(ax,'YDir','reverse');
    lo=min([z.delta;0]);hi=max([z.delta;0]);pad=max((hi-lo)*.15,eps);xlim(ax,[lo-pad hi+pad]);
    if row==1,label='Pointwise';xlabel(ax,'\Delta RMSE (m^3/s)');else,label='30 s volume';xlabel(ax,'\Delta RMSE (m^3)');end
    title(ax,sprintf('%c  %s: %s','a'+(row-1)*2+col-1,names{col},label),'FontWeight','normal');
    if col==1,ylabel(ax,'Held heat');end
end,end
title(L,'Optical fusion - matched process: negative is better','FontSize',8.2,'FontWeight','normal');
finish(f,dst,'result_q3_lowdim_comparison',100);
end

function examples(src,dst)
D=readtable(fullfile(src,'v3_example_curves.csv'),'TextType','string');heats=["6B03205","6C02057"];gases=["CO2","CO"];
colors=palette();[f,L]=canvas(108,1,1);delete(L);h=gobjects(1,3);
for i=1:2,for j=1:2
    z=sortrows(D(D.heat==heats(i)&D.gas==gases(j),:),'time_s');
    x=.11+(j-1)*.495;mainY=.735-(i-1)*.455;residualY=.585-(i-1)*.455;
    ax=axes(f,'Position',[x mainY .365 .20]);hold(ax,'on');
    h(1)=plot(ax,z.time_s,z.observed,'-','Color',[.35 .35 .35],'LineWidth',.8);
    h(2)=plot(ax,z.time_s,z.fusion,'-','Color',colors(1,:),'LineWidth',1.05);
    h(3)=plot(ax,z.time_s,z.process,'--','Color',colors(2,:),'LineWidth',.95);
    if i==2,xline(ax,376,':','Color',[.55 .55 .55],'HandleVisibility','off');end
    xlim(ax,[0 max(z.time_s)]);ylim(ax,[0 inf]);xticklabels(ax,{});ylabel(ax,'Flow (m^3/s)');
    if j==1,gasLabel='CO_2';else,gasLabel='CO';end
    title(ax,sprintf('%c  A%d: %s','a'+(i-1)*2+j-1,1+4*(i-1),gasLabel),'FontWeight','normal');
    legendAx=ax;
    ax=axes(f,'Position',[x residualY .365 .105]);hold(ax,'on');
    plot(ax,z.time_s,z.error30_fusion,'-','Color',colors(1,:),'LineWidth',.8);
    plot(ax,z.time_s,z.error30_process,'--','Color',colors(2,:),'LineWidth',.8);
    yline(ax,0,':','Color',[.55 .55 .55],'HandleVisibility','off');
    if i==2,xline(ax,376,':','Color',[.55 .55 .55],'HandleVisibility','off');end
    xlim(ax,[0 max(z.time_s)]);
    bound=max(25,ceil(max(abs([z.error30_fusion;z.error30_process]),[],'omitnan')/50)*50);
    ylim(ax,[-bound bound]);yticks(ax,[-bound 0 bound]);
    xlabel(ax,'Receiver time (s)');ylabel(ax,'E_{30} (m^3)','FontSize',7.8);
end,end
lg=legend(legendAx,h,{'Observed','Optical fusion','Matched process'},'Orientation','horizontal','Box','off','FontSize',8);
lg.Units='normalized';lg.Position=[.20 .005 .65 .03];
finish(f,dst,'result_q3_oof_examples',108);
end

function horizons(src,dst)
D=readtable(fullfile(src,'horizon_metrics.csv'),'TextType','string');D=D(D.evaluation=="full",:);
models=["oxygen","contrasts6","fusion_brightness6"];protocols=["common_H0","common_H20","common_H60"];
gases=["CO2","CO"];styles={'-o','--s',':d'};colors=palette();[f,L]=canvas(77,1,2);
for j=1:2
    ax=nexttile(L);hold(ax,'on');
    for m=1:3
        y=zeros(1,3);
        for z=1:3,take=D.protocol==protocols(z)&D.model==models(m)&D.gas==gases(j);assert(sum(take)==1 && D.n(take)==12389);y(z)=D.rmse(take);end
        h(m)=plot(ax,[0 20 60],y,styles{m},'Color',colors(m,:),'LineWidth',1.05,'MarkerSize',4); %#ok<AGROW>
    end
    xlabel(ax,'Forecast lead H (s)');ylabel(ax,'Macro RMSE (m^3/s)');xticks(ax,[0 20 60]);ylim(ax,[0 inf]);
    if j==1,title(ax,'a  CO_2','FontWeight','normal');else,title(ax,'b  CO','FontWeight','normal');end
end
title(L,'Fixed companion controls: common receiver targets','FontSize',8.5,'FontWeight','normal');
lg=legend(ax,h,{'Fixed oxygen','Fixed optical','Fixed fusion'},'Orientation','horizontal','Box','off','FontSize',8);lg.Layout.Tile='south';
finish(f,dst,'process_q3_horizons',77);
end

function c=palette()
c=[0 .447 .698;.835 .369 0;0 .62 .45;.55 .3 .65];
end

function [f,L]=canvas(height,nr,nc)
f=figure('Visible','off','Color','white','Units','centimeters','Position',[2 2 14.6 height/10]);
set(f,'DefaultAxesFontName','Arial','DefaultTextFontName','Arial','DefaultAxesFontSize',8.1,...
    'DefaultTextFontSize',8.1,'DefaultAxesLabelFontSizeMultiplier',1,'DefaultAxesTitleFontSizeMultiplier',1.04,...
    'DefaultAxesBox','off','DefaultAxesTickDir','out','DefaultTextInterpreter','tex',...
    'DefaultAxesTickLabelInterpreter','tex','DefaultLegendInterpreter','tex');
L=tiledlayout(f,nr,nc,'TileSpacing','compact','Padding','compact');
end

function node(f,pos,label,color)
annotation(f,'rectangle',pos,'FaceColor',color,'Color',[.4 .4 .4],'LineWidth',.65);
annotation(f,'textbox',pos,'String',label,'HorizontalAlignment','center','VerticalAlignment','middle',...
    'FontName','Arial','FontSize',8,'Interpreter','none','EdgeColor','none','Margin',1,'FitBoxToText','off');
end

function arrow(f,from,to,style,color)
annotation(f,'arrow',[from(1) to(1)],[from(2) to(2)],'LineStyle',style,'Color',color,...
    'LineWidth',.7,'HeadLength',4,'HeadWidth',4);
end

function finish(f,dst,id,height)
stem=fullfile(dst,id);f.Units='centimeters';f.Position(3:4)=[14.6 height/10];
issues=audit_publication_figure(f);
if ~isempty(issues)
    aa=findall(f,'Type','axes');
    for j=1:numel(aa),aa(j).Units='normalized';fprintf('DIAGNOSTIC AXIS %d POSITION ',j);disp(aa(j).Position);fprintf('TIGHT INSET ');disp(aa(j).TightInset);end
    exportgraphics(f,fullfile(dst,'_qa',['diagnostic_' id '.png']),'Resolution',200,'Padding','figure');
end
out=export_publication_figure(f,string(stem),400,true,true);
exportgraphics(f,string(stem)+".png",'Resolution',400,'Units','centimeters','Width',14.6,'Height',height/10,'Padding','figure');
exportgraphics(f,string(stem)+".svg",'ContentType','vector','Units','centimeters','Width',14.6,'Height',height/10,'Padding','figure');
exportgraphics(f,string(stem)+".pdf",'ContentType','vector','Units','centimeters','Width',14.6,'Height',height/10,'Padding','figure');
savefig(f,string(stem)+".fig");rgb=double(imread(string(stem)+".png"))/255;
imwrite(.2126*rgb(:,:,1)+.7152*rgb(:,:,2)+.0722*rgb(:,:,3),out.grayscale);
fprintf('V3 exported: %s (146 x %g mm)\n',id,height);close(f);
end
