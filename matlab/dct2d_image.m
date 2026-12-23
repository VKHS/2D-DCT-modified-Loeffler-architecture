function [C, info] = dct2d_image(img, cfg)
%DCT2D_IMAGE Blockwise 2-D DCT of a grey 8-bit image with the processor model.
%   [C, INFO] = DCT2D_IMAGE(IMG, CFG) returns the coefficient image C (same
%   size as IMG, 8x8 blocks of orthonormal DCT coefficients) and the decisions of
%   the TSC unit, also as maps on the block grid.

if nargin < 2, cfg = dct_config(); end
img = double(img);
[h, w] = size(img);
H = 8 * ceil(h / 8);
W = 8 * ceil(w / 8);
img = img([1:h, h * ones(1, H - h)], [1:w, w * ones(1, W - w)]);   % edge padding
B = reshape(permute(reshape(img, 8, H / 8, 8, W / 8), [1 3 2 4]), 8, 8, []);
[Z, info] = dct2d_modified_loeffler(B, cfg);
C = reshape(permute(reshape(Z, 8, 8, H / 8, W / 8), [1 3 2 4]), H, W) * cfg.out_lsb;
C = C(1:h, 1:w);
info.similar_map = reshape(sum(info.similar, 2), H / 8, W / 8);
info.skipped_map = reshape(info.skipped, H / 8, W / 8);
end
