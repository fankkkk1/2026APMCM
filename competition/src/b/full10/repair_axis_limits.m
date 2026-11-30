function repair_axis_limits()
% Narrow native-figure repair: add headroom without changing any drawn data.
root=mfilename('fullpath');for n=1:5,root=fileparts(root);end
cd(root);addpath('utils');folder='competition/figures/b_full10_20261126';
ids=["result_q1_blocks","raw_q3_domains","result_q3_horizons"];records=struct([]);
for i=1:numel(ids)
 stem=fullfile(folder,ids(i));f=openfig(stem+".fig",'invisible');ax=findall(f,'Type','axes');changed=0;
 for j=1:numel(ax)
  if ids(i)=="raw_q3_domains" && ~contains(string(ax(j).Title.String),'Supply'),continue;end
  lines=findall(ax(j),'Type','line');top=0;
  for k=1:numel(lines),y=lines(k).YData;y=y(isfinite(y));if ~isempty(y),top=max(top,max(y));end,end
  if top>0,ax(j).YLim=[0 top*1.12];changed=changed+1;end
 end
 out=export_publication_figure(f,stem,300,true,true);height=90;if ids(i)=="result_q3_horizons",height=100;end
 exportgraphics(f,stem+".png",'Resolution',300,'Units','centimeters','Width',16,'Height',height/10,'Padding','figure');exportgraphics(f,stem+".svg",'ContentType','vector','Units','centimeters','Width',16,'Height',height/10,'Padding','figure');exportgraphics(f,stem+".pdf",'ContentType','vector','Units','centimeters','Width',16,'Height',height/10,'Padding','figure');savefig(f,stem+".fig");rgb=double(imread(stem+".png"))/255;imwrite(.2126*rgb(:,:,1)+.7152*rgb(:,:,2)+.0722*rgb(:,:,3),out.grayscale);
 records(i).id=ids(i);records(i).changed_axes=changed;records(i).headroom_fraction=.12;records(i).data_changed=false;close(f);
end
fid=fopen('competition/logs/repro/b_full10_20261126/axis_headroom_repairs.json','w','n','UTF-8');fprintf(fid,'%s',jsonencode(records,'PrettyPrint',true));fclose(fid);
end
