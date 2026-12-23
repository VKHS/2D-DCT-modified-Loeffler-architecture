function [Z, info] = dct2d_modified_loeffler(blocks, cfg)
%DCT2D_MODIFIED_LOEFFLER Bit-accurate model of the 2-D DCT processor.
%   [Z, INFO] = DCT2D_MODIFIED_LOEFFLER(BLOCKS, CFG) transforms the 8x8xN stack
%   of 8-bit pixel blocks (BLOCKS(r+1, k+1, n) = pixel k of row r) with one of
%   the two architectures, see DCT_CONFIG:
%
%       core          x = (p - 128) * 16,  12-bit engine with safe scaling
%                     units for both passes,  Z = 2 * F
%       row_parallel  x = (p - 128) * 4,   words grow by three bits per pass,
%                     Z = F, rounded
%
%   Both run  row DCT -> TSC unit -> column DCT.  Z(v+1, u+1, n) is the output
%   word of vertical frequency v and horizontal frequency u and Z * CFG.OUT_LSB
%   the orthonormal 2-D DCT F.  INFO holds the decisions of the TSC unit.

if nargin < 2, cfg = dct_config(); end
n = size(blocks, 3);
X = double(blocks) - 128;

rows_of = @(A) reshape(permute(A, [2 1 3]), 8, []).';          % 8N-by-8, one row per line
cols_of = @(A) reshape(A, 8, []).';                            % 8N-by-8, one column per line

if strcmp(cfg.arch, 'core')
    Y = core_dct8(rows_of(X * 16), cfg.cf);
else
    Y = loeffler_dct8_fixed(rows_of(X * 2^cfg.rf), cfg.cf);
end
Y = permute(reshape(Y.', 8, 8, n), [2 1 3]);                   % (r, u, n)

[R, similar, skipped, thr, line] = tsc_unit(Y, cfg);

if strcmp(cfg.arch, 'core')
    Z = core_dct8(cols_of(R), cfg.cf);
else
    s = cfg.rf + 3;
    Z = floor((loeffler_dct8_fixed(cols_of(R), cfg.cf) + 2^(s - 1)) / 2^s);
end
Z = reshape(Z.', 8, 8, n);                                     % (v, u, n)

info = struct('similar', similar, 'skipped', skipped, 'thr', thr, 'line', line);
info.rows = R;
end
