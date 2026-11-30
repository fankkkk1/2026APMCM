function refine_oof_spacing_final(root)
% Increase the separation between A1/A5 panel groups without altering arrays.
arguments
    root (1,1) string
end
addpath(fullfile(root,'utils'));
base=fullfile(root,'competition/figures/full10_sixth_paper_20261128/result_q3_oof_examples.fig');
dest=fullfile(root,'competition/figures/full10_final_paper_20261129/result_q3_oof_examples');
f=openfig(base,'invisible');before=arrays(f);f.Units='centimeters';
oldH=f.Position(4);newH=oldH+1.0;f.Position=[2 2 14.6 newH];
axesList=findall(f,'Type','axes');
for j=1:numel(axesList)
    ax=axesList(j);ax.Units='normalized';p=ax.Position;
    extra=double(p(2)>.5);
    ax.Position=[p(1) (p(2)*oldH+extra)/newH p(3) p(4)*oldH/newH];
end
drawnow;assert(isequaln(before,arrays(f)),'Scientific plotted arrays changed');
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
receipt=struct('status','AUTHOR_PASS','numerical_arrays_unchanged',true,'height_cm',newH,'width_cm',14.6,'additional_group_gap_cm',1.0);
fid=fopen(fullfile(root,'competition/paper/full10_final_draft_20261129/qa/oof_spacing_refinement.json'),'w');fprintf(fid,'%s',jsonencode(receipt,PrettyPrint=true));fclose(fid);
close(f);fprintf('OOF panel spacing refinement complete\n');
end

function data=arrays(f)
data={};objects=findall(f);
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
