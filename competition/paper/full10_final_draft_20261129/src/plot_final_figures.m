function plot_final_figures(root,mode)
% Final unit/chemical labels from accepted native MATLAB figures. No refit.
arguments
    root (1,1) string
    mode (1,1) string = "all"
end
base=fullfile(root,'competition/figures/full10_sixth_paper_20261128');
dest=fullfile(root,'competition/figures/full10_final_paper_20261129');
here=fullfile(root,'competition/paper/full10_final_draft_20261129');
addpath(fullfile(root,'utils'));
files=dir(fullfile(base,'*.fig'));
records=struct('id',{},'numerical_arrays_unchanged',{},'width_mm',{},'height_mm',{});
for k=1:numel(files)
    [~,id]=fileparts(files(k).name);id=string(id);
    changed=startsWith(id,'result_q2_six_')||id=="result_q2_progress_relations"||id=="raw_q1_coherent_change";
    if mode=="pilot"&&id~="result_q2_six_6B03270",continue;end
    if mode=="progress"&&id~="result_q2_progress_relations",continue;end
    if mode=="remaining"&&isfile(fullfile(dest,id+".fig")),continue;end
    if ~changed
        for ext=[".fig",".png",".pdf",".svg"]
            copyfile(fullfile(base,id+ext),fullfile(dest,id+ext));
        end
        qa=fullfile(dest,'_qa');if ~isfolder(qa),mkdir(qa);end
        copyfile(fullfile(base,'_qa',id+"_grayscale.png"),fullfile(qa,id+"_grayscale.png"));
        fprintf('Retained accepted MATLAB exports: %s\n',id);continue
    end
    f=openfig(fullfile(base,id+".fig"),'invisible');before=plotted_arrays(f);
    f.Units='centimeters';sz=f.Position(3:4);f.Position=[2 2 14.6 sz(2)*14.6/sz(1)];
    axesList=findall(f,'Type','axes');
    for j=1:numel(axesList)
        ax=axesList(j);
        if startsWith(id,'result_q2_six_')
            t=string(ax.Title.String);
            if contains(t,'Oxygen flow'),ax.YLabel.String='Oxygen flow (m^3/s)';end
            if contains(t,'Oxygen volume'),ax.YLabel.String='Oxygen volume (m^3)';end
            if contains(t,'CO2 flow'),ax.YLabel.String='CO_2 flow (m^3/s)';ax.Title.String=replace(t,'CO2','CO_2');end
            if contains(t,'CO flow'),ax.YLabel.String='CO flow (m^3/s)';end
            if contains(t,'CO2 volume'),ax.YLabel.String='CO_2 volume (m^3)';ax.Title.String=replace(t,'CO2','CO_2');end
            if contains(t,'CO volume'),ax.YLabel.String='CO volume (m^3)';end
            ax.YLabel.Interpreter='tex';ax.Title.Interpreter='tex';
        elseif id=="result_q2_progress_relations"
            old=string(ax.YLabel.String);
            old=replace(old,'CO2','CO_2');old=replace(old,'m3','m^3');
            ax.YLabel.String=old;ax.YLabel.Interpreter='tex';
            ax.XLabel.String=replace(string(ax.XLabel.String),'m3','m^3');
            ax.XLabel.Interpreter='tex';
        end
    end
    if id=="raw_q1_coherent_change"
        bars=findall(f,'Type','colorbar');
        for j=1:numel(bars),bars(j).Label.String='log_{10}(1 + I/I_*)';end
    end
    assert(isequaln(before,plotted_arrays(f)),'Scientific plotted arrays changed');
    issues=audit_publication_figure(f);assert(isempty(issues),join(issues,'; '));
    stem=fullfile(dest,id);out=export_publication_figure(f,stem,400,true,true);
    exportgraphics(f,stem+".png",'Resolution',400,'Units','centimeters','Width',14.6,'Height',f.Position(4),'Padding','figure');
    exportgraphics(f,stem+".svg",'ContentType','vector','Units','centimeters','Width',14.6,'Height',f.Position(4),'Padding','figure');
    exportgraphics(f,stem+".pdf",'ContentType','vector','Units','centimeters','Width',14.6,'Height',f.Position(4),'Padding','figure');
    savefig(f,stem+".fig");rgb=double(imread(stem+".png"))/255;
    imwrite(.2126*rgb(:,:,1)+.7152*rgb(:,:,2)+.0722*rgb(:,:,3),out.grayscale);
    records(end+1)=struct('id',id,'numerical_arrays_unchanged',true,'width_mm',146,'height_mm',f.Position(4)*10); %#ok<AGROW>
    close(f);fprintf('MATLAB final labels exported: %s\n',id);
end
receipt=struct('status','AUTHOR_PASS','mode',mode,'scope','Label/export revision only; arrays exactly equal native baseline FIG.', 'changed_figures',records);
fid=fopen(fullfile(here,'qa',"matlab_final_labels_"+mode+".json"),'w');fprintf(fid,'%s',jsonencode(receipt,PrettyPrint=true));fclose(fid);
end

function data=plotted_arrays(f)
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
