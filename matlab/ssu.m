function y = ssu(x)
%SSU Safe scaling unit: integer x / 2, ties to the odd neighbour.
%   Same as (x >>> 1) | x[0] in rtl/core/core_ssu.v.  The halved words can be
%   added or subtracted without leaving the word length.
h = floor(x / 2);
y = h + mod(x, 2) .* (1 - mod(h, 2));
end
