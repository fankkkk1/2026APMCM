% Read saved native MATLAB figures; write only an independent QA inspection.
root='C:/Users/DELL/Documents/ChatGPT/2026APMCM';
stage=fullfile(root,'competition/research/b_deep5h_20261126');
out=fullfile(stage,'qa/figure_component_v2');if ~isfolder(out),mkdir(out);end
files=dir(fullfile(stage,'figures','*.fig'));records=cell(numel(files),1);
for i=1:numel(files)
 f=openfig(fullfile(files(i).folder,files(i).name),'invisible');
 r=struct('file',files(i).name);r.figure_position=f.Position;r.figure_units=f.Units;
 ax=findall(f,'Type','axes');allaxes=cell(numel(ax),1);
 for j=1:numel(ax)
  a=ax(j);z=struct('title',{a.Title.String},'xlabel',{a.XLabel.String},'ylabel',{a.YLabel.String},...
   'xlim',a.XLim,'ylim',a.YLim,'xscale',a.XScale,'yscale',a.YScale,'font_name',a.FontName,...
   'font_size',a.FontSize,'position',a.Position,'units',a.Units,'clim',a.CLim,...
   'xtick',a.XTick,'ytick',a.YTick,'xticklabels',{a.XTickLabel},'yticklabels',{a.YTickLabel});
  kids=allchild(a);plots=cell(numel(kids),1);
  for k=1:numel(kids)
   h=kids(k);p=struct('type',h.Type);
   props={'XData','YData','CData','DisplayName','LineStyle','Marker','Value','InterceptAxis','Color','String','FontSize','Position'};
   for m=1:numel(props)
    prop=props{m};if isprop(h,prop)
     v=h.(prop);if isnumeric(v)||islogical(v)||ischar(v)||isstring(v)||iscell(v),p.(lower(prop))=v;end
    end
   end
   plots{k}=p;
  end
  z.objects=plots;allaxes{j}=z;
 end
 r.axes=allaxes;lg=findall(f,'Type','legend');legends=cell(numel(lg),1);
 for j=1:numel(lg),legends{j}=struct('strings',{lg(j).String},'fontsize',lg(j).FontSize,'position',lg(j).Position,'units',lg(j).Units);end
 r.legends=legends;
 tx=findall(f,'Type','textboxshape');boxes=cell(numel(tx),1);
 for j=1:numel(tx),boxes{j}=struct('string',{tx(j).String},'position',tx(j).Position,'fontsize',tx(j).FontSize);end
 r.annotation_text=boxes;
 records{i}=r;close(f);
end
path=fullfile(out,'native_objects.json');fid=fopen(path,'w','n','UTF-8');fwrite(fid,jsonencode(records),'char');fclose(fid);
fprintf('Inspected %d native saved figures.\n',numel(files));
