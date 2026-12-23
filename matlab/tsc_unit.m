function [R, similar, skipped, thr, line] = tsc_unit(Y, cfg)
%TSC_UNIT Threshold Set and Comparison unit.
%   [R, SIMILAR, SKIPPED, THR, LINE] = TSC_UNIT(Y, CFG) processes the integer
%   row spectra Y(r+1, u+1, n) of N blocks.
%
%   Stage 1: row r is similar to the kept row r-1 when all eight coefficients
%            differ by less than the threshold.  It then takes the kept spectrum
%            and the register-bank line of its predecessor.  The threshold starts
%            at CFG.T0 in every block and rises by CFG.STEP after every row that
%            is not similar, up to CFG.TMAX (unit 0.001).
%   Stage 2: when rows 1, 2 and 3 are similar, rows 4..7 are taken as similar.
%
%   R        row spectra after replacement               8-by-8-by-N
%   SIMILAR  SIMILAR(n, r+1): row r uses the kept row    N-by-8 logical
%   SKIPPED  second stage applied to block n             N-by-1 logical
%   THR      threshold index after the block             N-by-1
%   LINE     LINE(n, r+1): register-bank line of row r   N-by-8

n       = size(Y, 3);
ti      = threshold_table(cfg.row_lsb);
R       = Y;
similar = false(n, 8);
skipped = false(n, 1);
thr     = cfg.t0 * ones(n, 1);
line    = zeros(n, 8);
kept    = reshape(Y(1, :, :), 8, n);
top     = true(n, 1);

for r = 1:7
    y     = reshape(Y(r + 1, :, :), 8, n);
    below = max(abs(y - kept), [], 1).' < reshape(ti(thr + 1), n, 1);
    s     = (below & cfg.tsc_enable) | skipped;
    kept(:, ~s)       = y(:, ~s);
    R(r + 1, :, :)    = reshape(kept, 1, 8, n);
    similar(:, r + 1) = s;
    line(:, r + 1)    = line(:, r) + ~s;
    thr(~s)           = min(thr(~s) + cfg.step, cfg.tmax);
    if r <= 3, top = top & s; end
    if r == 3, skipped = top & cfg.tsc_skip & cfg.tsc_enable; end
end
end
