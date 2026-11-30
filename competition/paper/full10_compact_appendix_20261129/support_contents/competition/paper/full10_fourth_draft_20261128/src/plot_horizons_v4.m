function plot_horizons_v4(root,inputCsv,outputFolder)
% Structure-matched seven-lead diagnostic. Numerical fitting is performed by
% replay_leads_v4.py; this function only draws the saved precise estimates.
arguments
    root (1,1) string
    inputCsv (1,1) string
    outputFolder (1,1) string
end
addpath(fullfile(root,'utils'));
assert(isfile(inputCsv));assert(isfolder(outputFolder));
D=readtable(inputCsv,'TextType','string');
assert(all(D.start==60));
f=figure('Visible','off','Color','white','Units','centimeters',...
    'Position',[2 2 14.6 7.7]);
set(f,'DefaultAxesFontName','Arial','DefaultTextFontName','Arial',...
    'DefaultAxesFontSize',8.1,'DefaultTextFontSize',8.1,...
    'DefaultAxesLabelFontSizeMultiplier',1,'DefaultAxesTitleFontSizeMultiplier',1.04,...
    'DefaultAxesBox','off','DefaultAxesTickDir','out','DefaultTextInterpreter','tex',...
    'DefaultAxesTickLabelInterpreter','tex','DefaultLegendInterpreter','tex');
L=tiledlayout(f,1,2,'TileSpacing','compact','Padding','compact');
models=["optical_mix","process_mix"];gases=["CO2","CO"];
colors=[0 .447 .698;.835 .369 0];styles={'-o','--s'};
values=zeros(7,2,2);
for j=1:2
    ax=nexttile(L);hold(ax,'on');
    h=gobjects(2,1);
    for m=1:2
        take=D.model==models(m)&D.gas==gases(j);
        z=sortrows(D(take,:),'H');assert(isequal(z.H,(0:10:60)'));
        values(:,m,j)=z.rmse;
        h(m)=plot(ax,z.H,z.rmse,styles{m},'Color',colors(m,:),...
            'LineWidth',1.05,'MarkerSize',4,'MarkerFaceColor','white');
    end
    xlabel(ax,'Forecast lead H (s)');ylabel(ax,'Macro RMSE (m^3/s)');
    xticks(ax,0:10:60);xlim(ax,[-2 62]);ylim(ax,[0 inf]);
    if j==1,title(ax,'a  CO_2','FontWeight','normal');else,title(ax,'b  CO','FontWeight','normal');end
end
title(L,'Common receiver targets: v \geq 60 s','FontSize',8.5,'FontWeight','normal');
lg=legend(ax,h,{'Optical half mixture','Matched process mixture'},...
    'Orientation','horizontal','Box','off','FontSize',8);
lg.Layout.Tile='south';
assert(values(7,1,2)>values(7,2,2),'Retain the adverse CO comparison at H=60.');
stem=fullfile(outputFolder,'process_q3_horizons');
out=export_publication_figure(f,stem,400,true,true);
exportgraphics(f,stem+".png",'Resolution',400,'Units','centimeters',...
    'Width',14.6,'Height',7.7,'Padding','figure');
exportgraphics(f,stem+".svg",'ContentType','vector','Units','centimeters',...
    'Width',14.6,'Height',7.7,'Padding','figure');
exportgraphics(f,stem+".pdf",'ContentType','vector','Units','centimeters',...
    'Width',14.6,'Height',7.7,'Padding','figure');
savefig(f,stem+".fig");
rgb=double(imread(stem+".png"))/255;
imwrite(.2126*rgb(:,:,1)+.7152*rgb(:,:,2)+.0722*rgb(:,:,3),out.grayscale);
close(f);fprintf('V4: precise seven-lead horizon figure exported in MATLAB.\n');
end
