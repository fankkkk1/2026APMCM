function audit_native_figure()
% Independent read-only audit of the saved MATLAB FIG. No drawing/export.
here=fileparts(mfilename('fullpath'));
out=fullfile(here,'native_fig_audit.json');
assert(~isfile(out),'Fresh evidence file required');
base=fileparts(fileparts(fileparts(here)));
f=openfig(fullfile(base,'figures','coverage_v2','L001_cluster_coverage.fig'),'invisible');
cleanup=onCleanup(@()close(f));
allaxes=findall(f,'Type','axes');
positions=zeros(numel(allaxes),1);
for k=1:numel(allaxes), positions(k)=allaxes(k).Position(1); end
[~,idx]=sort(positions);allaxes=allaxes(idx);
assert(numel(allaxes)==3);
rows=[];titles=cell(3,1);
% MATLAB normalizes the source aliases 's' and 'd' when loading FIG.
rho=[0,.5,.9];markers={'o','square','^','diamond'};
for k=1:3
    a=allaxes(k);titles{k}=a.Title.String;
    assert(strcmp(a.XScale,'log') && isequal(a.YLim,[0,1]));
    bars=findall(a,'-isa','matlab.graphics.chart.primitive.ErrorBar');
    assert(numel(bars)==4);
    for j=1:4
        h=bars(j);m=find(strcmp(markers,h.Marker));assert(isscalar(m));
        x=h.XData(:);y=h.YData(:);
        assert(isequal(x,[10;30;100]));
        rows=[rows;[x,repmat(rho(k),3,1),repmat(m,3,1),y,y-h.YNegativeDelta(:),y+h.YPositiveDelta(:)]]; %#ok<AGROW>
    end
end
texts=findall(f,'Type','text');
strings=cell(numel(texts),1);fontSizes=zeros(numel(texts),1);
for k=1:numel(texts)
    strings{k}=texts(k).String;fontSizes(k)=texts(k).FontSize;
end
assert(numel(texts)>0);
record=struct('status','PASS','learning_only',true,'matlab_version',version, ...
    'saved_fig_loaded',true,'editable_native_text_objects',numel(texts), ...
    'native_text_strings',{strings},'native_text_font_sizes',fontSizes, ...
    'titles',{titles},'native_errorbar_rows',rows, ...
    'note','Native FIG has text objects; this does not make outlined SVG glyphs editable text.');
fid=fopen(out,'w','n','UTF-8');assert(fid>=0);c=onCleanup(@()fclose(fid));
fprintf(fid,'%s\n',jsonencode(record,PrettyPrint=true));
fprintf('Native FIG audit PASS\n');
end
