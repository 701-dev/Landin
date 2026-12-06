# Filters: references from scipy.signal

`numeric/filter` is held against reference values computed outside the
program by [`references.py`](references.py), which prints the tables the
`filter-*` runtime fixtures embed: every float as a hex `f64`, every
fixed-point value as its integer. Each fixture exits 42 only when every
check holds, and otherwise with the number of the first that did not.

The references were computed with Python 3.13.15, scipy 1.17.1, numpy
2.4.4 and mpmath 1.4.1, from Nixpkgs:

```sh
nix shell --impure --expr 'with import <nixpkgs> {};
  python3.withPackages (p: [p.scipy p.numpy p.mpmath])' \
  -c python3 compiler/tests/filter/references.py windows
```

`references.py NAME` prints one fixture's tables, `windows`, `designs`,
`butterworth`, `runs`, `q15` or `q31`, and with no name all of them.

## The fixtures

| fixture | what it holds |
|---|---|
| `runtime/filter-windows` | every shape's symmetric window of 11 points and periodic one of 8 against scipy.signal.get_window, within 2^-50 at f64 and 2^-20 at f32, a symmetric window's halves the same bits; a window of one point 1; Kaiser's β against kaiser_beta and the taps against kaiserord |
| `runtime/filter-fir-design` | five windowed-sinc designs against scipy.signal.firwin, every tap within 2^-50 at f64 and 2^-20 at f32 of the largest, and their responses at five frequencies against freqz, within 2^-48 and 2^-19 |
| `runtime/filter-butterworth` | five Butterworth designs, a lowpass, a highpass, two bandpasses and a bandstop, every coefficient within 2^-49 at f64 and 2^-21 at f32, and their responses against sosfreqz of scipy's own sections, within 2^-46 and 2^-19 |
| `runtime/filter-run` | the FIR filter against scipy.signal.lfilter and two cascades against sosfilt over 40 samples, within 2^-48 at f64 and 2^-19 at f32; each run in blocks of 13, 1 and 26 samples the same bits as in one |
| `runtime/filter-fractional-q15`, `-q31` | three designs' sections as references.py quantizes them, each cascade's output over 32 samples, a full-scale step the lowpass saturates on first, exactly the integers references.py's simulation gives, and the same in blocks; a section of the most negative coefficients at the largest shift saturating where its sum would overflow |
| `runtime/filter-fractional-quantize` | `to_fractional` at q15 and q31: the three designs' float sections to exactly references.py's coefficients and shifts, and a section of powers of two, 2 among them, shifted until 2 fits |
| `runtime/library-shared-filter` | the module's small consumer: a FIR filter across blocks, a one-pole section at f32 and at q15, each exact, calling none of `core/math`'s routines |

## The references

The windows, the windowed-sinc taps and the responses are scipy's own, at
f64, so the bounds above include scipy's rounding as well as the
module's. Kaiser's window in particular is held at β = 14, where forming
I0's argument in the width costs about β floats.

The Butterworth sections are in `numeric/filter`'s convention, which is not
scipy's: every section has a gain of 1 at its reference frequency, where
scipy.signal.butter puts the whole gain in the first section. So
references.py takes the poles scipy's `butter(..., output='zpk')` gives,
pairs each with its conjugate, or two real poles together, and forms
each section's denominator, numerator and gain in mpmath at 200 bits,
ordering the sections by their largest pole's magnitude. It then asserts
that the product of those sections' responses is scipy's sosfreqz of its
own sections within 10^-11 at eight frequencies, so the convention
changes nothing but where the gain is.

The fixed-point references are exact: references.py quantizes the f64
sections as `filter.to_fractional` does, the least shift that brings
every coefficient within 1 and each coefficient rounded to nearest with a
tie upward, and runs the direct form I cascade in Python's integers,
summing the five products exactly, rounding once and saturating.

The float routines use only IEEE arithmetic and `core/math`, and the
fixed-point ones only integers, so every target computes the same bits.

## Firmware

`filter-fractional-q15`, `filter-fractional-q31`,
`filter-fractional-quantize` and `library-shared-filter` execute on
Cortex-M0 and the RV32 lanes at every profile; `to_fractional`'s soft
double arithmetic is why it has a fixture of its own, apart from the
cascades, each of which would otherwise pass 32 KiB on RV32 at
`none/off`. The other
four hold both widths and call `core/math`'s routines, so their images
are past Cortex-M0's 32 KiB with the soft float:
`compiler/tests/cortex-m/corpus.json` records each as a profile limit
with its size, and the Cortex-M7 corpus lane, with 4 MiB of code memory,
executes them.
