function cfg = dct_config(arch, mode)
%DCT_CONFIG Word lengths and TSC settings (identical to RTL, HLS and Python).
%   CFG = DCT_CONFIG('core')          processor of the paper (default)
%   CFG = DCT_CONFIG('row_parallel')  variant with two engines, one row per clock
%   CFG = DCT_CONFIG(ARCH, 'exact')   the same with the TSC unit switched off

if nargin < 1, arch = 'core'; end
if nargin < 2, mode = 'tsc'; end

cfg.arch = arch;
switch arch
    case 'core'
        cfg.word    = 12;                 % word length of the paper
        cfg.cf      = 10;                 % fractional bits of the 12-bit constants
        cfg.row_lsb = 2^4 / sqrt(8);      % LSBs per unit of the orthonormal row DCT
        cfg.out_lsb = 0.5;                % weight of the output LSB
    case 'row_parallel'
        cfg.cf      = 13;                 % fractional bits of the constants
        cfg.rf      = 2;                  % guard bits from the row to the column pass
        cfg.row_lsb = sqrt(8) * 2^2;
        cfg.out_lsb = 1;
    otherwise
        error('dct_config:arch', 'unknown architecture %s', arch);
end

cfg.tsc_enable = strcmp(mode, 'tsc');     % stage 1: replace similar rows
cfg.tsc_skip   = strcmp(mode, 'tsc');     % stage 2: rows 4..7 follow row 3
cfg.t0         = 5;                       % default threshold  0.005
cfg.step       = 1;                       % adaptive step      0.001
cfg.tmax       = 10;                      % maximum threshold  0.010
end
