function t = threshold_table(row_lsb)
%THRESHOLD_TABLE Integer thresholds TI(m+1), m = 0..15, of the TSC unit.
%   abs(dY) < TI(m+1) decides exactly like abs(dX)/255 < m*0.001, where X is the
%   orthonormal row DCT and Y = X * ROW_LSB the integer row word.
t = ceil(round((0:15) * 0.001 * 255 * row_lsb * 1e9) / 1e9);
end
