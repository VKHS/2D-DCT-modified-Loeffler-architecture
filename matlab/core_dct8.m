function [Y, stages] = core_dct8(X, cf)
%CORE_DCT8 12-bit modified Loeffler engine of the paper (rows of X).
%   Y = CORE_DCT8(X, CF) transforms every row of the integer N-by-8 matrix X
%   exactly like rtl/core/core_dct_engine.v: a rank of safe scaling units in
%   front of each of the four stages, constants round(c*2^CF), one rounding per
%   rotation output, odd half shifted left by one bit at the end.  All outputs
%   have the scale 1/sqrt(8) relative to the orthonormal DCT.
%
%   [Y, STAGES] = CORE_DCT8(X, CF) also returns the words after every stage.

if nargin < 2, cf = 10; end
K = ldct_constants(cf);
r = 2^(cf - 1);
q = 2^cf;

% stage 1: butterflies
s = ssu(double(X));
a = [s(:,1) + s(:,8), s(:,2) + s(:,7), s(:,3) + s(:,6), s(:,4) + s(:,5), ...
     s(:,4) - s(:,5), s(:,3) - s(:,6), s(:,2) - s(:,7), s(:,1) - s(:,8)];

% stage 2: even butterflies, rotation C3 on lanes 4,7 and C1 on lanes 5,6
s  = ssu(a);
p3 = K.O3_K * (s(:,5) + s(:,8));
p1 = K.O1_K * (s(:,6) + s(:,7));
b  = [s(:,1) + s(:,4), s(:,2) + s(:,3), s(:,2) - s(:,3), s(:,1) - s(:,4), ...
      floor((p3 + K.O3_A * s(:,8) + r) / q), floor((p1 + K.O1_A * s(:,7) + r) / q), ...
      floor((p1 - K.O1_B * s(:,6) + r) / q), floor((p3 - K.O3_B * s(:,5) + r) / q)];

% stage 3: outputs 0, 4, 2, 6 are complete; odd butterflies
s  = ssu(b);
pe = K.E_K * (s(:,3) + s(:,4));
y0 = s(:,1) + s(:,2);
y4 = s(:,1) - s(:,2);
y2 = floor((pe + K.E_A * s(:,4) + r) / q);
y6 = floor((pe - K.E_B * s(:,3) + r) / q);
d  = [s(:,5) + s(:,7), s(:,8) - s(:,6), s(:,5) - s(:,7), s(:,8) + s(:,6)];

% stage 4: outputs 7, 1, 3, 5
s  = ssu(d);
y1 = s(:,4) + s(:,1);
y7 = s(:,4) - s(:,1);
y3 = floor((K.R2 * s(:,2) + r) / q);
y5 = floor((K.R2 * s(:,3) + r) / q);

Y = [y0, 2 * y1, y2, 2 * y3, y4, 2 * y5, y6, 2 * y7];
if nargout > 1
    stages = struct('stage1', a, 'stage2', b, 'stage3', [y0 y4 y2 y6 d], 'stage4', Y);
end
end
