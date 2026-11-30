% Read the saved clock figure only; no new scientific plot is drawn.
root='C:/Users/DELL/Documents/ChatGPT/2026APMCM';
stage=fullfile(root,'competition/research/b_deep5h_20261126');
out=fullfile(stage,'qa/clock_figure_v1');if ~isfolder(out),mkdir(out);end
f=openfig(fullfile(stage,'figures/result_q2_clock_profiles.fig'),'invisible');
ax=findall(f,'Type','axes');allaxes=cell(numel(ax),1);
for j=1:numel(ax)
 a=ax(j);z=struct('title',{a.Title.String},'xlabel',{a.XLabel.String},'ylabel',{a.YLabel.String},...
  'xlim',a.XLim,'ylim',a.YLim,'font_size',a.FontSize,'position',a.Position,'clim',a.CLim);
 kids=allchild(a);plots=cell(numel(kids),1);
 for k=1:numel(kids)
  h=kids(k);p=struct('type',h.Type);
  props={'XData','YData','CData','DisplayName','LineStyle','Marker','Value','Color','String','FontSize','Position'};
  for m=1:numel(props)
   prop=props{m};if isprop(h,prop)
    v=h.(prop);if isnumeric(v)||islogical(v)||ischar(v)||isstring(v)||iscell(v),p.(lower(prop))=v;end
   end
  end
  plots{k}=p;
 end
 z.objects=plots;allaxes{j}=z;
end
record=struct('figure','result_q2_clock_profiles','axes',{allaxes});
fid=fopen(fullfile(out,'native_objects.json'),'w','n','UTF-8');fwrite(fid,jsonencode(record),'char');fclose(fid);
close(f);fprintf('Inspected saved native clock figure.\n');
