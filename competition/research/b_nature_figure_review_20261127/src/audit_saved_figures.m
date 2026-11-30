function audit_saved_figures(root)
% Read saved MATLAB graphics without saving or exporting them.
base=fullfile(root,'competition','research','b_nature_figure_review_20261127');
items=jsondecode(fileread(fullfile(base,'notes','current_figure_inventory.json')));
rows=cell(numel(items),1);
for i=1:numel(items)
    path=fullfile(root,replace(string(items(i).path),".png",".fig"));
    f=openfig(path,'invisible');
    cleanup=onCleanup(@() close(f));
    f.Units='centimeters';
    row=struct('number',items(i).number,'path',char(path), ...
        'native_width_mm',10*f.Position(3),'native_height_mm',10*f.Position(4));
    hs=findall(f,'-property','FontSize');
    sizes=[]; names=strings(0,1); labels=cell(numel(hs),1);
    for j=1:numel(hs)
        h=hs(j); sizes(end+1)=double(h.FontSize); %#ok<AGROW>
        if isprop(h,'FontName'),names(end+1)=string(h.FontName);end %#ok<AGROW>
        label=struct('type',h.Type,'size',h.FontSize);
        if isprop(h,'FontUnits'),label.units=h.FontUnits;end
        if isprop(h,'String'),label.text=h.String;end
        labels{j}=label;
    end
    row.font_sizes_pt=unique(sizes);row.font_names=cellstr(unique(names));
    row.minimum_font_size=min(sizes);
    row.font_objects=labels;
    axs=findall(f,'Type','axes'); axesRows=cell(numel(axs),1);
    for j=1:numel(axs)
        ax=axs(j);
        ar=struct('title',{ax.Title.String},'x_label',{ax.XLabel.String}, ...
            'y_label',{ax.YLabel.String},'z_label',{ax.ZLabel.String}, ...
            'x_limits',ax.XLim,'y_limits',ax.YLim,'z_limits',ax.ZLim, ...
            'x_ticks',ax.XTick,'x_tick_labels',{ax.XTickLabel}, ...
            'y_ticks',ax.YTick,'y_tick_labels',{ax.YTickLabel}, ...
            'color_limits',ax.CLim,'x_scale',ax.XScale,'y_scale',ax.YScale, ...
            'view',ax.View,'position',ax.Position,'position_units',ax.Units, ...
            'font_size',ax.FontSize,'font_name',ax.FontName, ...
            'box',ax.Box,'line_width',ax.LineWidth);
        ar.lines=numel(findall(ax,'Type','line'));
        ar.surfaces=numel(findall(ax,'Type','surface'));
        ims=findall(ax,'Type','image');imRows=cell(numel(ims),1);
        for z=1:numel(ims)
            im=ims(z);imRows{z}=struct('x_data',im.XData,'y_data',im.YData, ...
                'matrix_shape',size(im.CData));
        end
        ar.images=imRows;axesRows{j}=ar;
    end
    row.axes=axesRows;row.axis_count=numel(axs);rows{i}=row;
    fprintf('Read figure %d: %d axes, minimum font %.2f pt\n', ...
        row.number,row.axis_count,row.minimum_font_size);
    clear cleanup
end
record=struct('purpose','Read-only native graphics audit for revision advice', ...
    'matlab_version',version,'figures',{rows});
fid=fopen(fullfile(base,'qa','native_figure_audit.json'),'w','n','UTF-8');
assert(fid>=0);cleanup=onCleanup(@() fclose(fid));
fprintf(fid,'%s',jsonencode(record,'PrettyPrint',true));
end
