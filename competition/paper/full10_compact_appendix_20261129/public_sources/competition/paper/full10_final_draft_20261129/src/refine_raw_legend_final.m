function refine_raw_legend_final(root)
% Move both lower-panel legends outside data, retaining native arrays/axes.
arguments
    root (1,1) string
end
addpath(fullfile(root,'utils'));
base=fullfile(root,'competition/figures/full10_sixth_paper_20261128/raw_q1_coherent_change.fig');
dest=fullfile(root,'competition/figures/full10_final_paper_20261129/raw_q1_coherent_change');
f=openfig(base,'invisible');[before,objects]=arrays(f);f.Units='centimeters';
oldH=f.Position(4);newH=oldH+1.2;f.Position=[2 2 14.6 newH];
layout=findall(f,'Type','tiledlayout');assert(numel(layout)==1);
axesList=findall(f,'Type','axes');legends=findall(f,'Type','legend');bars=findall(f,'Type','colorbar');
positions=cell(numel(axesList),1);
for j=1:numel(axesList),positions{j}=axesList(j).Position;end
barPositions=cell(numel(bars),1);
for j=1:numel(bars),barPositions{j}=bars(j).Position;end
for j=1:numel(axesList),axesList(j).Parent=f;end
for j=1:numel(legends),legends(j).Parent=f;end
for j=1:numel(bars),bars(j).Parent=f;end
delete(layout);
for j=1:numel(axesList)
    p=positions{j};axesList(j).Units='normalized';
    axesList(j).Position=[p(1) (p(2)*oldH+1.2)/newH p(3) p(4)*oldH/newH];
end
bars=findall(f,'Type','colorbar');
for j=1:numel(bars)
    p=barPositions{j};bars(j).Units='normalized';
    bars(j).Position=[p(1) (p(2)*oldH+1.2)/newH p(3) p(4)*oldH/newH];
    bars(j).Label.String='log_{10}(1 + I/I_*)';
end
drawnow;
legends=findall(f,'Type','legend');
for j=1:numel(legends)
    leg=legends(j);leg.Units='normalized';p=leg.Position;leg.Location='none';
    ax=leg.Axes;ap=ax.Position;
    leg.Position=[ap(1)+(ap(3)-p(3))/2 .20/newH p(3) .70/newH];
end
drawnow;assert(isequaln(before,arrays(f,objects)),'Scientific plotted arrays changed');
issues=audit_publication_figure(f);assert(isempty(issues),join(issues,'; '));
out=export_publication_figure(f,dest,400,true,true);
for ext=[".png",".svg",".pdf"]
    if ext==".png"
        exportgraphics(f,dest+ext,'Resolution',400,'Units','centimeters','Width',14.6,'Height',newH,'Padding','figure');
    else
        exportgraphics(f,dest+ext,'ContentType','vector','Units','centimeters','Width',14.6,'Height',newH,'Padding','figure');
    end
end
savefig(f,dest+".fig");rgb=double(imread(dest+".png"))/255;
imwrite(.2126*rgb(:,:,1)+.7152*rgb(:,:,2)+.0722*rgb(:,:,3),out.grayscale);
receipt=struct('status','AUTHOR_PASS','numerical_arrays_unchanged',true,'height_cm',newH,'width_cm',14.6,'legend_count',numel(legends),'legend_placement','Both legends below lower-panel axes, outside data');
fid=fopen(fullfile(root,'competition/paper/full10_final_draft_20261129/qa/raw_legend_refinement.json'),'w');fprintf(fid,'%s',jsonencode(receipt,PrettyPrint=true));fclose(fid);
close(f);fprintf('Raw optical legend refinement complete\n');
end

function [data,objects]=arrays(f,objects)
if nargin<2
    candidates=findall(f);keep=false(size(candidates));
    for k=1:numel(candidates)
        keep(k)=ismember(string(candidates(k).Type),["line","surface","image","scatter","bar","patch"]);
    end
    objects=candidates(keep);
end
data={};
for i=1:numel(objects)
    if ismember(string(objects(i).Type),["line","surface","image","scatter","bar","patch"])
        row=struct('type',string(objects(i).Type));
        for property=["XData","YData","ZData","CData"]
            if isprop(objects(i),property),row.(property)=objects(i).(property);end
        end
        data{end+1}=row; %#ok<AGROW>
    end
end
end
