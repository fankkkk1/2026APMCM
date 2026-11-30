function inspect_native_fig_text()
% Independent read-only inspection; do not save or re-export scientific figures.
root=fileparts(mfilename('fullpath'));for j=1:5,root=fileparts(root);end
folder=fullfile(root,'competition/figures/b_full10_20261126');files=dir(fullfile(folder,'*.fig'));assert(numel(files)==35);
records=struct([]);
for i=1:numel(files)
 f=openfig(fullfile(files(i).folder,files(i).name),'invisible');txt=findall(f,'-property','String');labels=strings(0,1);sizes=[];classes=strings(0,1);
 for j=1:numel(txt)
  value=strjoin(string(txt(j).String),newline);
  if strlength(strtrim(value))>0,labels(end+1,1)=value;classes(end+1,1)=string(class(txt(j)));if isprop(txt(j),'FontSize'),sizes(end+1)=txt(j).FontSize;end,end
 end
 assert(~isempty(labels),'Native text was absent: %s',files(i).name);
 records(i).fig=files(i).name;records(i).native_string_objects=numel(txt);records(i).nonempty_native_text_or_annotations=numel(labels);records(i).labels=cellstr(labels);records(i).object_classes=cellstr(classes);records(i).minimum_native_text_font_pt=min(sizes);
 close(f);
end
out=struct('status','PASS','scope','Read-only native FIG text-object inspection; scientific FIGs never saved or re-exported','matlab_version',version,'figures',numel(files),'records',records);
dest=fullfile(root,'competition/logs/repro/b_full10_20261126/qa/native_fig_text_check.json');fid=fopen(dest,'w','n','UTF-8');fprintf(fid,'%s',jsonencode(out,'PrettyPrint',true));fclose(fid);disp('All35FIGs have native nonempty editable text objects.');
end
