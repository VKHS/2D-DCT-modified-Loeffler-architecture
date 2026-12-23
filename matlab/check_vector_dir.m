function nerr = check_vector_dir(dirs)
%CHECK_VECTOR_DIR Compare the MATLAB model with golden vector sets.
%   nerr = check_vector_dir('../vectors/core/tsc')
%   nerr = check_vector_dir({'dirA', 'dirB'})
%   Architecture and TSC settings come from the config.txt of each set.  Prints
%   one PASS/FAIL line per set and raises an error on any mismatch.  Photo sets
%   come from python/scripts/gen_image_vectors.py.

if ischar(dirs), dirs = {dirs}; end
nerr = 0;
for d = 1:numel(dirs)
    [blocks, Zexp, sexp, cfg] = read_vectors(dirs{d});
    [Z, info] = dct2d_modified_loeffler(blocks, cfg);
    s   = double(info.similar) * (2 .^ (0:7)).' + 256 * double(info.skipped) + 512 * info.thr;
    bad = nnz(Z ~= Zexp) + nnz(s ~= sexp);
    if bad == 0, verdict = 'PASS'; else, verdict = 'FAIL'; end
    fprintf('%s: matlab arch=%s vec=%s blocks=%d mismatches=%d\n', verdict, cfg.arch, dirs{d}, size(blocks, 3), bad);
    nerr = nerr + bad;
end
if nerr > 0
    error('check_vector_dir:fail', 'FAIL: %d mismatches', nerr);
end
end
