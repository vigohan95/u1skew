# Skew Correction

Klipper can correct a gantry whose X and Y axes are not at 90 degrees. The U1 firmware already has the module (`skew_correction`), it is just not turned on. This plugin turns it on with the number you measured.

## Measure

1. Install the plugin with XY skew at 0. Nothing is corrected yet.
2. Print a 100 mm skew square. Measure the diagonals AC and BD and the side AD.
3. In the console run `CALC_MEASURED_SKEW AC=141.6 BD=141.1 AD=100.0` with your numbers. Or use the calculator at https://vigohan95.github.io/u1skew/
4. Put the radians value in the plugin's XY skew field. Klipper restarts.

`GET_CURRENT_SKEW` shows what is loaded. Print the square again to check AC and BD now match.

## Limits

- Only print moves are corrected. Tool change moves use `toolhead.manual_move`, which skips the transform.
- The profile is loaded when Klipper starts and stays on for every print. Set the field to 0 to measure again.
- Do not also post-process the same files with u1skew.
- Not yet tried on a real U1.
