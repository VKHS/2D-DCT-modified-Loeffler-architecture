function nerr = check_vector_dir(dirs)
%CHECK_VECTOR_DIR Compare the MATLAB model with vector sets <dir>/exact and <dir>/tsc.
%   nerr = check_vector_dir('../build/image_vectors/retina_8')
%   nerr = check_vector_dir({'dirA', 'dirB'})
%   Prints one PASS/FAIL line per set and mode and raises an error on any
%   mismatch. The photo sets come from python/scripts/gen_image_vectors.py.

if ischar(dirs), dirs = {dirs}; end
nerr = 0;
modes = {'exact', 'tsc'};
for d = 1:numel(dirs)
    for i = 1:numel(modes)
        cfg = default_config();
        if strcmp(modes{i}, 'exact')
            cfg.tsc_enable  = false;
            cfg.approx_mode = 0;
        end
        [blocks, Fexp, sexp] = read_vectors(fullfile(dirs{d}, modes{i}));
        [F, info] = dct2d_modified_loeffler(blocks, cfg);
        s = double(info.replaced) * (2 .^ (0:7)).' + 256 * double(info.approx);
        bad = nnz(F ~= Fexp) + nnz(s ~= sexp);
        if bad == 0, verdict = 'PASS'; else, verdict = 'FAIL'; end
        fprintf('%s: matlab set=%s mode=%s blocks=%d mismatches=%d\n', verdict, dirs{d}, modes{i}, ...
                size(blocks, 3), bad);
        nerr = nerr + bad;
    end
end
if nerr > 0
    error('check_vector_dir:fail', 'FAIL: %d mismatches', nerr);
end
end
