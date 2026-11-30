function run_interchange_checks(inputDir, outputFile)
% Synthetic exchange checks only. No competition data and no figures.
arguments
    inputDir (1,:) char
    outputFile (1,:) char
end
if isfile(outputFile)
    error('Output already exists: %s',outputFile);
end
out7=fullfile(inputDir,'roundtrip_v7.mat');
out73=fullfile(inputDir,'roundtrip_v73.mat');
if isfile(out7) || isfile(out73)
    error('Fresh round-trip outputs required');
end
a=load(fullfile(inputDir,'exchange_input.mat'));
assert(isequal(size(a.values_m),[3,2]));
assert(isequal(a.valid_mask,isfinite(a.values_m)));
assert(isequaln(a.values_m,[1,NaN;3,4;5,6]));
assert(isequal(a.matrix,[1,2;3,4;5,6]));
assert(isequal(a.matrix(:),[1;3;5;2;4;6]));
assert(isequal(size(a.row_vector),[1,3]));
assert(isequal(size(a.column_vector),[3,1]));
assert(isa(a.ids_int64,'int64'));
base=bitshift(int64(1),53);
assert(a.ids_int64(1)==base && a.ids_int64(2)==base+int64(1));
assert(a.ids_int64(2)-a.ids_int64(1)==int64(1));
assert(iscell(a.labels) && strcmp(a.labels{1},'001') && strcmp(a.labels{2},'002'));
assert(isa(a.time_unix_s,'int64'));
times=datetime(double(a.time_unix_s),'ConvertFrom','posixtime','TimeZone','UTC');
times.Format='yyyy-MM-dd''T''HH:mm:ss''Z''';
assert(string(times(1))=="2026-11-23T00:00:00Z");
rowOne=load(fullfile(inputDir,'oned_row.mat'));
colOne=load(fullfile(inputDir,'oned_column.mat'));
assert(isequal(size(rowOne.vector),[1,3]));
assert(isequal(size(colOne.vector),[3,1]));
save(out7,'-struct','a','-v7');
save(out73,'-struct','a','-v7.3');
record=struct('status','PASS','not_competition_evidence',true, ...
    'matlab_version',version,'release',version('-release'), ...
    'ids_preserved_as_int64',true,'leading_zero_labels_preserved',true, ...
    'valid_mask_preserved',true,'matrix_axes_preserved',true, ...
    'matlab_linear_order',a.matrix(:)', ...
    'utc_time_strings',{cellstr(string(times))}, ...
    'note','Version7 and version7.3 written explicitly; Python reader must honor file format.');
fid=fopen(outputFile,'w','n','UTF-8');
assert(fid>=0,'Cannot open output');
cleaner=onCleanup(@()fclose(fid));
fprintf(fid,'%s\n',jsonencode(record,PrettyPrint=true));
fprintf('Exchange contract checks PASS\n');
end
