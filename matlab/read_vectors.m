function [blocks, Z, status, cfg] = read_vectors(dirname)
%READ_VECTORS Load a golden vector set, e.g. vectors/core/tsc.
%   BLOCKS(r+1, k+1, n)  pixels            input_rows.hex, pixel 0 in the last digits
%   Z(v+1, u+1, n)       output words      expected_cols.hex
%   STATUS(n)            {thr[3:0], skipped, similar[7:0]}   expected_status.hex
%   CFG                  configuration of the run            config.txt

cfg = dct_config();
kv = read_config(fullfile(dirname, 'config.txt'));
if isfield(kv, 'architecture'), cfg = dct_config(kv.architecture); end
cfg.tsc_enable = str2double(kv.tsc_enable) ~= 0;
cfg.tsc_skip   = str2double(kv.tsc_skip) ~= 0;
cfg.t0         = str2double(kv.t0);
cfg.step       = str2double(kv.step);
cfg.tmax       = str2double(kv.tmax);

d = read_hex_digits(fullfile(dirname, 'input_rows.hex'));           % 8N-by-16
P = d(:, 15:-2:1) * 16 + d(:, 16:-2:2);
blocks = uint8(permute(reshape(P.', 8, 8, []), [2 1 3]));

d = read_hex_digits(fullfile(dirname, 'expected_cols.hex'));        % 8N-by-24
W = d(:, 22:-3:1) * 256 + d(:, 23:-3:2) * 16 + d(:, 24:-3:3);
W(W >= 2048) = W(W >= 2048) - 4096;
Z = reshape(W.', 8, 8, []);

d = read_hex_digits(fullfile(dirname, 'expected_status.hex'));
status = d * [4096; 256; 16; 1];
end

function kv = read_config(path)
kv  = struct();
fid = fopen(path, 'r');
if fid < 0, error('read_vectors:open', 'cannot open %s', path); end
while true
    l = fgetl(fid);
    if ~ischar(l), break; end
    p = strfind(l, ' = ');
    if ~isempty(p), kv.(strtrim(l(1:p(1)))) = strtrim(l(p(1) + 3:end)); end
end
fclose(fid);
end

function d = read_hex_digits(path)
%   digit values, one line of the file per row
raw = fileread(path);
raw = raw(raw ~= 13);
len = find(raw == 10, 1) - 1;
c   = double(raw(raw ~= 10));
d   = reshape(c - 48 - 39 * (c > 57), len, []).';
end
