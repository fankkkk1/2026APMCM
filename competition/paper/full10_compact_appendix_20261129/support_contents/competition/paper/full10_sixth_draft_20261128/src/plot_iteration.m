function plot_iteration(root,generation,mode)
% Figures from immutable V4 CSVs/FIGs. No fit, interpolation or new samples.
arguments
    root (1,1) string
    generation (1,1) double {mustBeMember(generation,[5 6])}
    mode (1,1) string = "full"
end
words=["fifth","sixth"];word=words(generation-4);
base=fullfile(root,'competition/paper/full10_fourth_draft_20261128');
here=fullfile(root,'competition/paper',"full10_"+word+"_draft_20261128");
old=fullfile(root,'competition/figures/full10_fourth_paper_20261128');
dest=fullfile(root,'competition/figures',"full10_"+word+"_paper_20261128");
addpath(fullfile(root,'utils'));
if mode=="details",comparison(base,dest);horizons(base,dest,generation);return;end
if ~ismember(mode,["surfaces","layout","lowrank"])
    onset(base,dest);
    if mode=="pilot",return;end
    comparison(base,dest);horizons(base,dest,generation);
end
skip=["result_q2_onset","result_q3_lowdim_comparison","process_q3_horizons"];
files=dir(fullfile(old,'*.fig'));
for i=1:numel(files)
    [~,id]=fileparts(files(i).name);
    if ismember(string(id),skip),continue;end
    if mode=="surfaces"&&~startsWith(string(id),'result_q1_surfaces'),continue;end
    if mode=="layout"&&~ismember(string(id),["result_q1_lowrank_blocks","result_q3_oof_examples"]),continue;end
    if mode=="lowrank"&&string(id)~="result_q1_lowrank_blocks",continue;end
    if mode=="resume"&&isfile(fullfile(dest,id+".fig")),continue;end
    if generation==5
        for ext=[".png",".svg",".pdf",".fig"]
            copyfile(fullfile(old,id+ext),fullfile(dest,id+ext));
        end
        qa=fullfile(dest,'_qa');if ~isfolder(qa),mkdir(qa);end
        gray=fullfile(old,'_qa',id+"_grayscale.png");
        if isfile(gray),copyfile(gray,fullfile(qa,id+"_grayscale.png"));end
        fprintf('V5 retained exact MATLAB asset: %s\n',id);
    else
        f=openfig(fullfile(old,files(i).name),'invisible');
        before=plotdata(f);
        f.Units='centimeters';p=f.Position;
        f.Position=[2 2 14.6 p(4)*14.6/p(3)];
        % Change only physical typography; scientific plotting objects stay fixed.
        textObjects=findall(f,'-property','FontSize');
        for j=1:numel(textObjects)
            if textObjects(j).FontSize<7.8,textObjects(j).FontSize=7.8;end
        end
        axesObjects=findall(f,'Type','axes');
        for j=1:numel(axesObjects)
            axesObjects(j).FontSize=max(axesObjects(j).FontSize,8);
            axesObjects(j).TickDir='out';
        end
        if startsWith(string(id),'result_q1_surfaces')
            layouts=findall(f,'Type','tiledlayout');
            for ll=1:numel(layouts),layouts(ll).Padding='loose';layouts(ll).TileSpacing='loose';end
            bars=findall(f,'Type','colorbar');
            for bb=1:numel(bars),bars(bb).Label.String='log_{10}(1 + J/I_*)';end
            labels=findall(f,'Type','text');
            for j=1:numel(labels)
                if ischar(labels(j).String)||isstring(labels(j).String)
                    labels(j).String=replace(string(labels(j).String),'log_{10}(I + 1)','log_{10}(1 + J/I_*)');
                end
            end
        end
        if string(id)=="result_q1_lowrank_blocks"
            for aa=1:numel(axesObjects)
                ax=axesObjects(aa);name=string(ax.Title.String);
                if startsWith(name,"a")||startsWith(name,"b")
                    xx=ax.XLim;span=diff(xx);ax.XLim=xx+[-.06 .06]*span;
                    curves=findall(ax,'Type','line');values=[];
                    for cc=1:numel(curves),values=[values;curves(cc).YData(:)];end %#ok<AGROW>
                    values=values(isfinite(values));assert(~isempty(values));
                    ax.YLim=[0 max(values)*1.08];
                end
            end
        end
        if string(id)=="result_q3_oof_examples"
            layouts=findall(f,'Type','tiledlayout');
            for ll=1:numel(layouts),layouts(ll).TileSpacing='loose';end
        end
        assert(isequaln(before,plotdata(f)),'Typography changed scientific plotted arrays');
        finish(f,dest,string(id),f.Position(4));
    end
end
fprintf('V%d all manuscript figures exported/retained.\n',generation);
end

function [f,L]=canvas(height,rows,columns)
f=figure('Visible','off','Color','white','Units','centimeters','Position',[2 2 14.6 height]);
set(f,'DefaultAxesFontName','Arial','DefaultTextFontName','Arial',...
    'DefaultAxesFontSize',8,'DefaultTextFontSize',8,...
    'DefaultAxesLabelFontSizeMultiplier',1,'DefaultAxesTitleFontSizeMultiplier',1.05,...
    'DefaultAxesBox','off','DefaultAxesTickDir','out',...
    'DefaultTextInterpreter','tex','DefaultAxesTickLabelInterpreter','tex');
L=tiledlayout(f,rows,columns,'TileSpacing','compact','Padding','compact');
end

function onset(base,dest)
E=readtable(fullfile(base,'figure_inputs/onset_events.csv'),'TextType','string');
E=E(E.origin_s==10&E.threshold_m3_s==1,:);assert(height(E)==10);
M=readtable(fullfile(base,'results/diagnostics_v4/onset_macro.csv'),'TextType','string');
M=M(M.threshold==1,:);
blue=[0 .447 .698];orange=[.835 .369 0];gray=[.35 .35 .35];
[f,L]=canvas(8.4,1,2);ax=nexttile(L);hold(ax,'on');
high=E.heat=="6C02057";left=max(E.early_q_m3_s(~high));right=E.early_q_m3_s(high);
patch(ax,[left right right left],[0 0 62 62],[.94 .94 .94],'EdgeColor','none','HandleVisibility','off');
q=linspace(min(E.early_q_m3_s),max(E.early_q_m3_s),200);
h(1)=plot(ax,q,110.869./q,'--','Color',blue,'LineWidth',1);
h(2)=scatter(ax,E.early_q_m3_s(~high),E.onset_s(~high),22,gray,'filled');
h(3)=scatter(ax,E.early_q_m3_s(high),E.onset_s(high),38,'k','d','LineWidth',1);
text(ax,4.8,7,{'No observed heats','between flow regimes'},'HorizontalAlignment','center','FontSize',8);
xlabel(ax,{'First-10-s oxygen rate','(m^3/s)'});ylabel(ax,'Receiver crossing time (s)');
xlim(ax,[1.8 7.5]);ylim(ax,[0 62]);title(ax,'a  Flow support','FontWeight','normal');
legend(ax,h,{'Descriptive 1/q fit','Nine ordinary heats','A5: high flow'},'Location','northeast','Box','off','FontSize',7.8);
ax=nexttile(L);hold(ax,'on');methods=["inverse_flow","mean_constant","median_constant"];
labels={'Inverse flow','Mean constant','Median constant'};c=[blue;orange;gray];marks={'o','s','^'};
for j=1:3
    a=M.absolute_error(M.support=="all10"&M.model==methods(j));
    b=M.absolute_error(M.support=="ordinary9"&M.model==methods(j));
    assert(isscalar(a)&&isscalar(b));
    y=[1 2]+(j-2)*.19;
    hh(j)=scatter(ax,[a b],y,28,c(j,:),marks{j},'LineWidth',1.1); %#ok<AGROW>
end
xlim(ax,[0 8]);ylim(ax,[.55 2.45]);yticks(ax,[1 2]);yticklabels(ax,{'All 10','A5 removed'});
xlabel(ax,'Held-heat MAE (s)');title(ax,'b  Timing rules','FontWeight','normal');
ax.YDir='reverse';
lg=legend(ax,hh,labels,'Box','off','FontSize',7.8,'Orientation','horizontal');lg.Layout.Tile='south';
finish(f,dest,'result_q2_onset',8.4);
end

function comparison(base,dest)
D=readtable(fullfile(base,'figure_inputs/v3_metric_differences.csv'),'TextType','string');
[f,L]=canvas(10,2,2);gases=["CO2","CO"];metrics=["point_rmse","window30_rmse"];
blue=[0 .447 .698];
for r=1:2
    for j=1:2
        ax=nexttile(L);hold(ax,'on');z=sortrows(D(D.metric==metrics(r)&D.gas==gases(j),:),'attachment');
        assert(height(z)==10);y=(1:10)';
        xline(ax,0,':','Color',[.4 .4 .4]);
        for k=1:10,plot(ax,[0 z.delta(k)],[k k],'-','Color',[.75 .75 .75],'LineWidth',.6);end
        scatter(ax,z.delta,y,16,blue,'o','filled');
        high=z.attachment==5;scatter(ax,z.delta(high),y(high),32,'k','d','MarkerFaceColor','white','LineWidth',1);
        scatter(ax,mean(z.delta),11.7,30,'k','d','filled');
        yticks(ax,[1:10 11.7]);yticklabels(ax,[cellstr(compose('A%d',1:10)) {'Mean'}]);
        xx=[0;z.delta];span=max(xx)-min(xx);
        xlim(ax,[min(xx)-.08*span max(xx)+.08*span]);
        ylim(ax,[.4 12.4]);ax.YDir='reverse';
        if r==1,xlabel(ax,'RMSE difference (m^3/s)');else,xlabel(ax,'30 s volume difference (m^3)');end
        letter=char('a'+(r-1)*2+j-1);title(ax,sprintf('%c  %s',letter,strrep(gases(j),'CO2','CO_2')),'FontWeight','normal');
        if j==2,ax.YTickLabel=[];end
    end
end
title(L,'Optical minus matched process: negative favors optical','FontSize',8.3,'FontWeight','normal');
finish(f,dest,'result_q3_lowdim_comparison',10);
end

function horizons(base,dest,generation)
D=readtable(fullfile(base,'results/diagnostics_v4/horizon_metrics.csv'),'TextType','string');
assert(all(D.start==60));
if generation==5,height=7.7;rows=1;else,height=11;rows=2;end
[f,L]=canvas(height,rows,2);gases=["CO2","CO"];models=["optical_mix","process_mix"];
colors=[0 .447 .698;.835 .369 0];styles={'-o','--s'};
for j=1:2
    ax=nexttile(L);hold(ax,'on');
    for m=1:2
        z=sortrows(D(D.model==models(m)&D.gas==gases(j),:),'H');assert(isequal(z.H,(0:10:60)'));
        h(m)=plot(ax,z.H,z.rmse,styles{m},'Color',colors(m,:),'LineWidth',1,'MarkerSize',3.5,'MarkerFaceColor','white'); %#ok<AGROW>
    end
    xlabel(ax,'Forecast lead H (s)');ylabel(ax,'Macro RMSE (m^3/s)');
    xlim(ax,[-2 62]);xticks(ax,0:20:60);
    values=D.rmse(D.gas==gases(j));ylim(ax,[0 max(values)*1.06]);
    title(ax,sprintf('%c  %s forecast',char('a'+j-1),strrep(gases(j),'CO2','CO_2')),'FontWeight','normal','FontSize',8);
end
lg=legend(ax,h,{'Optical half mixture','Matched process mixture'},'Orientation','horizontal','Box','off','FontSize',7.8);lg.Layout.Tile='south';
if generation==6
    S=readtable(fullfile(base,'results/diagnostics_v4/strata_macro.csv'),'TextType','string');
    bands=["C<500","500<=C<1500","1500<=C<2500","C>=2500"];
    counts=[2492 3830 3781 3486];
    for j=1:2
        ax=nexttile(L);hold(ax,'on');xline(ax,0,':','Color',[.4 .4 .4]);delta=zeros(1,4);
        for k=1:4
            z=S(S.support=="complete"&S.gas==gases(j)&S.stratum==bands(k),:);
            assert(all(z.heats==10)&&all(z.frames==counts(k)));
            delta(k)=z.rmse(z.model=="optical_mix")-z.rmse(z.model=="process_mix");
        end
        scatter(ax,delta,1:4,28,colors(1,:),'o','filled');
        yticks(ax,1:4);yticklabels(ax,{'<500','500-1500','1500-2500','>=2500'});ax.YDir='reverse';ylim(ax,[.5 4.5]);
        xlabel(ax,'RMSE difference (m^3/s)');ylabel(ax,'Raw oxygen C (m^3)');
        title(ax,sprintf('%c  %s progress',char('c'+j-1),strrep(gases(j),'CO2','CO_2')),'FontWeight','normal');
        assert(delta(1)>0&&delta(4)>0,'Retain both adverse progress regions.');
    end
end
finish(f,dest,'process_q3_horizons',height);
end

function finish(f,dest,id,height)
stem=fullfile(dest,string(id));
out=export_publication_figure(f,stem,400,true,true);
for ext=["png","svg","pdf"]
    if ext=="png"
        exportgraphics(f,stem+"."+ext,'Resolution',400,'Units','centimeters','Width',14.6,'Height',height,'Padding','figure');
    else
        exportgraphics(f,stem+"."+ext,'ContentType','vector','Units','centimeters','Width',14.6,'Height',height,'Padding','figure');
    end
end
savefig(f,stem+".fig");
rgb=double(imread(stem+".png"))/255;
imwrite(.2126*rgb(:,:,1)+.7152*rgb(:,:,2)+.0722*rgb(:,:,3),out.grayscale);
close(f);fprintf('MATLAB exported %s\n',id);
end

function data=plotdata(f)
data={};
objects=findall(f);
for i=1:numel(objects)
    if ismember(string(objects(i).Type),["line","surface","image","scatter","bar","patch"])
        r=struct('type',string(objects(i).Type));
        for property=["XData","YData","ZData","CData"]
            if isprop(objects(i),property),r.(property)=objects(i).(property);end
        end
        data{end+1}=r; %#ok<AGROW>
    end
end
end
