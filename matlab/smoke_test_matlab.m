function smoke_test_matlab()
%SMOKE_TEST_MATLAB Check the MATLAB/Octave model against the golden vectors.
%   Runs from any folder:   matlab -batch "run('matlab/smoke_test_matlab.m')"
%                           octave --no-gui --eval "cd matlab; smoke_test_matlab"
%   Raises an error (non-zero exit status in batch mode) on any mismatch.

here = fileparts(mfilename('fullpath'));
vec  = fullfile(here, '..', 'vectors');
nerr = 0;

% 1) floating-point Loeffler data flow == orthonormal DCT-II
T = dct_matrix8();
x = 100 * sin((1:800).' * 0.37 + (0:7) * 1.3);        % 800 deterministic test rows
e = max(max(abs(loeffler_dct8(x) / sqrt(8) - x * T.')));
fprintf('float Loeffler vs DCT matrix    : max |error| = %.3g\n', e);
nerr = nerr + (e > 1e-9);

% 2) quantised constants, shared with RTL and HLS
K = struct2cell(ldct_constants(10));
n = nnz([K{:}] ~= [554 784 1892 851 -283 1420 1004 -805 1204 1448]);
K = struct2cell(ldct_constants(13));
n = n + nnz([K{:}] ~= [4433 6270 15137 6811 -2260 11363 8035 -6436 9633 11585]);
fprintf('rotation constants, CF = 10, 13 : %d mismatches\n', n);
nerr = nerr + n;

% 3) safe scaling: halving with ties to odd, sums stay inside 12 bits
w = (-2048:2047).';
s = ssu(w);
n = nnz(abs(2 * s - w) > 1) + nnz(mod(w, 2) == 1 & mod(s, 2) == 0) + (2 * min(s) < -2048) + (2 * max(s) > 2047);
fprintf('safe scaling unit, all words    : %d errors\n', n);
nerr = nerr + n;

% 4) the 12-bit engine against the DCT matrix (error bound in output LSBs)
x = round(2047 * sin((1:4000).' * 0.731 + (0:7) * 2.17));
e = max(max(abs(core_dct8(x, 10) - x * T.' / sqrt(8))));
fprintf('12-bit engine vs DCT matrix     : max |error| = %.2f LSB\n', e);
nerr = nerr + (e > 6);

% 5) bit-exact processors on the golden vectors
names = {'exact', 'tsc', 'ladder0', 'ladder1', 'ladder2'};
sets  = [strcat('core/', names), strcat('row_parallel/', names)];
nerr  = nerr + check_vector_dir(strcat(vec, '/', sets));

if nerr == 0
    fprintf('PASS: MATLAB model matches the golden vectors\n');
else
    error('smoke_test_matlab:fail', 'FAIL: %d errors', nerr);
end
end
