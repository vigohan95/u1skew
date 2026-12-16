# Is my U1 out of square? (about 15 minutes)

You don't need to install anything for this part.

1. Slice `skew_square_100.stl` with your normal PLA profile and print it as it comes in, without rotating it. With the stock U1 0.4 printer and 0.20mm Standard, Snapmaker Orca 2.4.1 estimates 11 minutes. It is a 100 mm frame, 2 mm tall.
2. One inside corner is filled in. That is corner A, front-left on the bed. Going round: B front-right, C back-right, D back-left.
3. With calipers, on the outside corners, measure:
   - `AC`, the diagonal from A to C
   - `BD`, the diagonal from B to D
   - `AD`, the left edge

Post the three numbers on the forum thread or in a GitHub issue even if AC and BD agree to about 0.05 mm. A square U1 is a data point I don't have yet. If they're further apart than that, I'll reply with the factor. Or work it out yourself: `u1skew calc --ac <AC> --bd <BD> --ad <AD>`, then the main README covers the rest.

A second square printed with the factor, measured the same way, is the before/after I'm still missing. No one has run u1skew on a real U1 yet.

Before anyone printed it, this square went through the simulated out-of-square printer in `bench/closed_loop.py`: at 0.286° of skew the diagonals read 0.70 mm apart, one round of `calc` and `fix` brings that to 0.01 mm. Numbers in `bench/RESULTS.md`.

The STL comes from `python bench/square_stl.py skew_square_100.stl --mark 8`. The filled corner sits inside the frame, so the outer edges you measure are the same as on the plain square in `bench/`.
