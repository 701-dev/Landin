#!/usr/bin/env python3
"""Reference values the filter-* runtime fixtures embed.

Computed outside the program with scipy.signal, numpy and mpmath, whose
versions compiler/tests/filter/README.md names, and printed as the Landin
tables the fixtures hold, every float a hex f64.  Run it under the
environment that README gives; `python3 references.py NAME` prints one
fixture's tables.
"""
import sys

import mpmath
import numpy as np
from scipy import signal

mpmath.mp.prec = 200


def hexf(x):
    """A hex float as Landin writes one: digits on both sides of the point."""
    x = float(x)
    if x == 0.0:
        return "-0.0" if np.signbit(x) else "0.0"
    text = x.hex()
    mantissa, exponent = text.split("p")
    whole, fraction = mantissa.split(".")
    fraction = fraction.rstrip("0") or "0"
    return f"{whole}.{fraction}p{exponent}"


def table(name, values, kind="f64", per_line=3):
    values = list(values)
    if kind == "f64":
        items = [hexf(v) for v in values]
    else:
        items = [str(int(v)) for v in values]
    lines = []
    for i in range(0, len(items), per_line):
        lines.append(", ".join(items[i:i + per_line]))
    head = f"{name}: [{len(values)}]{kind} = ["
    pad = " " * len(head)
    return head + (",\n" + pad).join(lines) + "]"


# ---- windows ---------------------------------------------------------------

SHAPES = [("rectangular", "boxcar", None), ("bartlett", "bartlett", None),
          ("hann", "hann", None), ("hamming", "hamming", None),
          ("blackman", "blackman", None), ("blackman_harris", "blackmanharris", None),
          ("flat_top", "flattop", None), ("tukey", "tukey", 0.5),
          ("gaussian", "gaussian", 2.5), ("kaiser", "kaiser", 14.0)]
SYMMETRIC = 11
PERIODIC = 8


def scipy_window(name, param, n, periodic):
    spec = name if param is None else (name, param)
    return signal.get_window(spec, n, fftbins=periodic)


def windows():
    out = []
    values = []
    for _, name, param in SHAPES:
        values += list(scipy_window(name, param, SYMMETRIC, False))
        values += list(scipy_window(name, param, PERIODIC, True))
    out.append("--  Each shape's symmetric window of 11 points, then its periodic one of 8,\n"
               "--  in `shapes`' order, from scipy.signal.get_window.")
    out.append(table("windows", values))
    attens = [15.0, 30.0, 60.0, 120.0]
    out.append("--  Kaiser's beta at 15, 30, 60 and 120 dB, from scipy.signal.kaiser_beta.")
    out.append(table("betas", [signal.kaiser_beta(a) for a in attens]))
    widths = [(60.0, 0.1), (30.0, 0.05), (90.0, 0.25), (8.0, 1.0)]
    counts = [signal.kaiserord(a, w)[0] for a, w in widths]
    out.append("--  scipy.signal.kaiserord's taps for (60 dB, 0.1), (30, 0.05), (90, 0.25) and\n"
               "--  (8, 1).")
    out.append(table("lengths", counts, kind="usize", per_line=4))
    return out


# ---- FIR design --------------------------------------------------------------

def designs():
    beta = signal.kaiser_beta(60.0)
    taps = []
    taps.append(signal.firwin(21, 0.3, window="hamming"))
    taps.append(signal.firwin(21, 0.4, window="blackman", pass_zero=False))
    taps.append(signal.firwin(20, [0.2, 0.5], window=("kaiser", beta), pass_zero=False))
    taps.append(signal.firwin(21, [0.3, 0.6], window="hann"))
    taps.append(signal.firwin(15, 0.5, window=("tukey", 0.5)))
    values = [v for t in taps for v in t]
    out = ["--  scipy.signal.firwin's taps: a lowpass of 21 at 0.3 by Hamming's window;\n"
           "--  a highpass of 21 at 0.4 by Blackman's; a bandpass of 20 from 0.2 to 0.5\n"
           "--  by Kaiser's at kaiser_beta(60); a bandstop of 21 from 0.3 to 0.6 by\n"
           "--  Hann's; a lowpass of 15 at 0.5 by Tukey's at 0.5.",
           table("designed", values)]
    frequencies = [0.0, 0.1, 0.3, 0.55, 1.0]
    w = np.pi * np.array(frequencies)
    responses = []
    for t in taps:
        _, h = signal.freqz(t, worN=w)
        for v in h:
            responses += [v.real, v.imag]
    out.append("--  scipy.signal.freqz of each design at 0, 0.1, 0.3, 0.55 and 1, the real\n"
               "--  and imaginary parts in turn.")
    out.append(table("fir_responses", responses))
    return out


# ---- Butterworth --------------------------------------------------------------

BUTTER = [(5, 0.2, "lowpass"), (4, 0.35, "highpass"), (3, (0.15, 0.4), "bandpass"),
          (3, (0.05, 0.9), "bandpass"), (2, (0.2, 0.5), "bandstop")]


def section_response(s, f):
    z1 = mpmath.exp(-1j * mpmath.pi * f)
    b0, b1, b2, a1, a2 = s
    return (b0 + b1 * z1 + b2 * z1 * z1) / (1 + a1 * z1 + a2 * z1 * z1)


def my_sections(order, wn, btype):
    """The design in numeric/filter's convention, from scipy's poles: each
    conjugate pair, or pair of real poles, a section, its numerator the
    form's, its gain 1 at the reference frequency, ascending by radius."""
    z, p, k = signal.butter(order, wn, btype, output="zpk")
    poles = [mpmath.mpc(complex(q)) for q in p]
    upper = [q for q in poles if q.imag > 1e-9]
    reals = [q for q in poles if abs(q.imag) <= 1e-9]
    groups = [(q, mpmath.conj(q)) for q in upper]
    if len(reals) == 1:
        groups.append((reals[0].real,))
    elif len(reals) == 2:
        groups.append((reals[0].real, reals[1].real))
    else:
        assert not reals
    if btype in ("bandpass", "bandstop"):
        lo, hi = [mpmath.tan(mpmath.pi * mpmath.mpf(x) / 2) for x in wn]
        centre = 2 * mpmath.atan(mpmath.sqrt(lo * hi)) / mpmath.pi
    sections = []
    for g in groups:
        if len(g) == 1:
            a1, a2 = -g[0], mpmath.mpf(0)
            num = [1, 1, 0] if btype == "lowpass" else [1, -1, 0]
        else:
            a1 = (-(g[0] + g[1])).real
            a2 = (g[0] * g[1]).real
            if btype == "lowpass":
                num = [1, 2, 1]
            elif btype == "highpass":
                num = [1, -2, 1]
            elif btype == "bandpass":
                num = [1, 0, -1]
            else:
                c = mpmath.cos(mpmath.pi * centre)
                num = [1, -2 * c, 1]
        s = [mpmath.mpf(num[0]), mpmath.mpf(num[1]), mpmath.mpf(num[2]), a1, a2]
        ref = {"lowpass": 0, "highpass": 1, "bandpass": centre if btype == "bandpass" else 0,
               "bandstop": 0}[btype]
        gain = abs(section_response(s, ref))
        s = [s[0] / gain, s[1] / gain, s[2] / gain, a1, a2]
        sections.append(s)

    def radius(s):
        a1, a2 = s[3], s[4]
        d = a1 * a1 - 4 * a2
        if d < 0:
            return mpmath.sqrt(a2)
        return (abs(a1) + mpmath.sqrt(d)) / 2
    sections.sort(key=radius)
    sos = signal.butter(order, wn, btype, output="sos")
    for f in [0.0, 0.07, 0.21, 0.33, 0.5, 0.71, 0.93, 1.0]:
        mine = mpmath.mpf(1)
        for s in sections:
            mine *= section_response(s, f)
        _, theirs = signal.sosfreqz(sos, worN=[np.pi * f])
        assert abs(complex(mine) - theirs[0]) <= 1e-11 * max(1, abs(theirs[0])), (order, wn, btype, f)
    return sections, sos


def butterworths():
    values = []
    responses = []
    frequencies = [0.0, 0.1, 0.3, 0.55, 1.0]
    for order, wn, btype in BUTTER:
        sections, sos = my_sections(order, wn, btype)
        for s in sections:
            values += [float(v) for v in s]
        _, h = signal.sosfreqz(sos, worN=np.pi * np.array(frequencies))
        for v in h:
            responses += [v.real, v.imag]
    out = ["--  The sections of a lowpass of order 5 at 0.2, a highpass of 4 at 0.35,\n"
           "--  bandpasses of 3 from 0.15 to 0.4 and from 0.05 to 0.9, and a bandstop of\n"
           "--  2 from 0.2 to 0.5: b0, b1, b2, a1, a2 of each in turn, from scipy.signal.\n"
           "--  butter's poles in numeric/filter's convention, by references.py.",
           table("sections", values),
           "--  scipy.signal.sosfreqz of each design's own sections at 0, 0.1, 0.3, 0.55\n"
           "--  and 1, the real and imaginary parts in turn.",
           table("responses", responses)]
    return out


# ---- running filters --------------------------------------------------------

def signal_input():
    rng = np.random.default_rng(73)
    return rng.integers(-1024, 1024, size=40) / 1024.0


def runs():
    x = signal_input()
    taps = signal.firwin(21, 0.3, window="hamming")
    y = signal.lfilter(taps, [1.0], x)
    sections, _ = my_sections(5, 0.2, "lowpass")
    sos = np.array([[float(v) for v in s[:3]] + [1.0] + [float(v) for v in s[3:]] for s in sections])
    z = signal.sosfilt(sos, x)
    sections_bp, _ = my_sections(3, (0.15, 0.4), "bandpass")
    sos_bp = np.array([[float(v) for v in s[:3]] + [1.0] + [float(v) for v in s[3:]]
                       for s in sections_bp])
    zb = signal.sosfilt(sos_bp, x)
    return ["--  The input, 40 multiples of 2^-10 from numpy's generator at seed 73.",
            table("input", x),
            "--  scipy.signal.lfilter of the Hamming lowpass of 21 taps at 0.3.",
            table("fir_output", y),
            "--  scipy.signal.sosfilt of the lowpass of order 5 and of the bandpass of\n"
            "--  order 3 from 0.15 to 0.4, each by its sections as `sections` holds them.",
            table("lowpass_output", z),
            table("bandpass_output", zb)]


# ---- fractional cascades ---------------------------------------------------

def to_fraction(x, bits):
    """The fraction nearest x, a tie upward, saturated, as an integer."""
    v = mpmath.floor(mpmath.mpf(x) * 2 ** bits + mpmath.mpf(1) / 2)
    return int(max(-2 ** bits, min(2 ** bits - 1, v)))


def quantize(sections, bits):
    out = []
    for s in sections:
        c = [float(v) for v in s]
        shift = 0
        while max(c) / 2 ** shift >= 1.0 or min(c) / 2 ** shift < -1.0:
            shift += 1
        out.append([to_fraction(v / 2 ** shift, bits) for v in c] + [shift])
    return out


def run_fractional(q, x, bits):
    """The direct form I cascade in exact integers."""
    lo, hi = -2 ** bits, 2 ** bits - 1
    state = [[0, 0, 0, 0] for _ in q]
    out = []
    for v in x:
        for i, s in enumerate(q):
            b0, b1, b2, a1, a2, shift = s
            x1, x2, y1, y2 = state[i]
            acc = b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
            y = (acc + (1 << (bits - 1 - shift))) >> (bits - shift)
            y = max(lo, min(hi, y))
            state[i] = [v, x1, y, y1]
            v = y
        out.append(v)
    return out


def fractionals(bits):
    designs = [my_sections(4, 0.25, "lowpass")[0], my_sections(2, (0.2, 0.5), "bandpass")[0],
               my_sections(3, 0.6, "highpass")[0]]
    floats = [float(v) for d in designs for s in d for v in s]
    rng = np.random.default_rng(1473 + bits)
    x = [int(v) for v in rng.integers(-2 ** bits // 4, 2 ** bits // 4, size=32)]
    x[0:8] = [2 ** bits - 1] * 8
    x[8:16] = [-2 ** bits] * 8
    out = ["--  The sections of a lowpass of order 4 at 0.25, a bandpass of 2 from 0.2\n"
           "--  to 0.5 and a highpass of 3 at 0.6, as `sections` holds them.",
           table("floats", floats)]
    ints = []
    outputs = []
    for d in designs:
        q = quantize(d, bits)
        for s in q:
            ints += s
        outputs += run_fractional(q, x, bits)
    kind = "i64"
    out += [f"--  Each section's five coefficients as fractions of 2^{bits} and its shift.",
            table("quantized", ints, kind=kind, per_line=6),
            "--  The input: eight samples at each end of the range, a step the\n"
            "--  lowpass overshoots and saturates on, then numpy's generator at seed\n"
            f"--  {1473 + bits} within a quarter of the range.",
            table("signal", x, kind=kind, per_line=6),
            "--  Each design's output, in exact integers by references.py.",
            table("outputs", outputs, kind=kind, per_line=6)]
    return out


PARTS = {"windows": windows, "designs": designs, "butterworth": butterworths, "runs": runs,
         "q15": lambda: fractionals(15), "q31": lambda: fractionals(31)}

if __name__ == "__main__":
    names = sys.argv[1:] or list(PARTS)
    for n in names:
        print(f"-- [{n}]")
        print("\n".join(PARTS[n]()))
