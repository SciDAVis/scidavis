import os, sys, math
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *


def make(name, xs, ys):
    t = M.newTable(name, 2, len(xs))
    for i, (x, y) in enumerate(zip(xs, ys)):
        t.setCell(1, i + 1, x); t.setCell(2, i + 1, y)
    g = M.plot(t, "2", 1)
    g.confirmClose(False); t.confirmClose(False)
    return t, g, g.activeLayer(), t.name() + "_2"      # the name differs if it was taken


def newest_curve(l):
    names = l.curves()
    c = l.curve(len(names) - 1)
    n = c.dataSize()
    return [c.x(i) for i in range(n)], [c.y(i) for i in range(n)]


def largest_error(got, want):
    return max(abs(a - b) for a, b in zip(got, want)) if len(got) == len(want) else "%d points, not %d" % (len(got), len(want))


def window_names():
    return set(w.name() for w in M.app.windows())


def result_in_new_window(before):
    """Differentiation and FFT write into a new (hidden) table and a new graph window."""
    new = [w for w in M.app.windows() if w.name() not in before]
    for w in new:
        if hasattr(w, "activeLayer"):
            return newest_curve(w.activeLayer())
    return None, None


def tests():
    xs = [0.5 * i for i in range(0, 41)]          # 0 .. 20

    @case
    def integration_of_parabola():
        t, g, l, c = make("integ", xs, [x * x for x in xs])
        it = M.Integration(l, c, 0.0, 20.0)
        it.run()
        near("integral of x^2 on [0,20] = 8000/3", it.result(), 8000.0 / 3.0, 1e-3)

    @case
    def integration_of_constant_subrange():
        t, g, l, c = make("integc", xs, [4.0] * len(xs))
        it = M.Integration(l, c, 2.0, 7.0); it.run()
        near("integral of 4 on [2,7] = 20", it.result(), 20.0, 1e-6)

    @case
    def differentiation_of_line():
        t, g, l, c = make("diff", xs, [3 * x + 1 for x in xs])
        before = window_names()
        M.Differentiation(l, c).run()
        _, ys = result_in_new_window(before)
        check("a result graph was created", ys is not None)
        check("derivative of 3x+1 is 3 everywhere", ys and all(abs(y - 3) < 1e-9 for y in ys), ys and ys[:5])

    @case
    def differentiation_of_parabola():
        t, g, l, c = make("diff2", xs, [x * x for x in xs])
        before = window_names()
        M.Differentiation(l, c).run()
        dx, dy = result_in_new_window(before)
        err = max(abs(y - 2 * x) for x, y in zip(dx, dy)) if dy else 1e9
        check("derivative of x^2 is 2x (central differences)", err < 1e-9, err)

    @case
    def interpolation_of_a_line():
        t, g, l, c = make("interp", xs, [2 * x - 1 for x in xs])
        for method in (0, 1, 2):
            ip = M.Interpolation(l, c, xs[0], xs[-1], method)
            ip.setOutputPoints(100); ip.run()
            ox, oy = newest_curve(l)
            err = max(abs(y - (2 * x - 1)) for x, y in zip(ox, oy))
            check("interpolation method %d keeps a straight line" % method, err < 1e-6 and len(ox) == 100,
                  (err, len(ox)))

    @case
    def smoothing_keeps_a_constant():
        t, g, l, c = make("smooth", xs, [5.0] * len(xs))
        for method in (1, 2, 3):
            s = M.SmoothFilter(l, c)
            s.setMethod(method)
            if method == 1:
                s.setSmoothPoints(2, 2); s.setPolynomOrder(3)
            else:
                s.setSmoothPoints(3)
            s.run()
            _, oy = newest_curve(l)
            # Savitzky-Golay is exact for constants up to the first and last point
            inner = oy if method != 1 else oy
            check("smoothing method %d keeps a constant" % method, all(abs(y - 5) < 1e-9 for y in inner), inner[:4])

    @case
    def savitzky_golay_keeps_a_cubic_to_the_edges():
        cub = [0.01 * x ** 3 - 0.2 * x ** 2 + x + 3 for x in xs]
        t, g, l, c = make("sgcubic", xs, cub)
        s = M.SmoothFilter(l, c); s.setMethod(1); s.setSmoothPoints(3, 3); s.setPolynomOrder(3); s.run()
        _, oy = newest_curve(l)
        err = max(abs(a - b) for a, b in zip(oy, cub))
        check("a cubic passes the order-3 filter unchanged, edges included", err < 1e-8, err)

    @case
    def smoothing_reduces_noise():
        import random
        random.seed(3)
        noisy = [math.sin(x / 3) + random.gauss(0, 0.2) for x in xs]
        t, g, l, c = make("smooth2", xs, noisy)
        s = M.SmoothFilter(l, c); s.setMethod(3); s.setSmoothPoints(5); s.run()
        _, oy = newest_curve(l)
        def rough(v): return sum((v[i + 1] - v[i]) ** 2 for i in range(len(v) - 1))
        check("the moving average is smoother than the data", rough(oy) < rough(noisy), (rough(oy), rough(noisy)))

    @case
    def fft_smoothing_cuts_at_the_right_frequency():
        """The limit is 1 / (points * step): 10 points of 100 in 1 s are 10 Hz. The limit itself is kept."""
        for n in (100, 101):
            wave = lambda f, i: math.cos(2 * math.pi * f * i / n + 1)
            for points, keep in ((10, (3, 10)), (5, (3, 10, 11, 19)), (2, (3, 10, 11, 19, 40))):
                t, g, l, c = make("cut", [i / n for i in range(n)], [sum(wave(f, i) for f in (3, 10, 11, 19, 40)) for i in range(n)])
                s = M.SmoothFilter(l, c); s.setMethod(2); s.setSmoothPoints(points); s.run()
                err = largest_error(newest_curve(l)[1], [sum(wave(f, i) for f in keep) for i in range(n)])
                check("FFT smoothing over %d points of %d" % (points, n), err < 1e-9, err)

    @case
    def hidden_windows_are_listed_once():
        t, g, l, c = make("hid", xs, xs)
        M.SmoothFilter(l, c).run()                              # makes a hidden table
        t.hide()
        names = [w.name() for w in M.app.windows()]
        check("app.windows() has every window once", len(names) == len(set(names)) and t.name() in names, names)

    @case
    def fft_finds_the_frequency():
        n, fs, f0 = 256, 256.0, 16.0
        tx = [i / fs for i in range(n)]
        t, g, l, c = make("sine16", tx, [math.sin(2 * math.pi * f0 * x) for x in tx])
        before = window_names()
        fft = M.FFT(l, c); fft.setSampling(1.0 / fs)  # the sampling interval, not the rate
        fft.run()
        fx, fy = result_in_new_window(before)
        check("FFT result graph was created", fy is not None, [(w.name(), type(w).__name__) for w in M.app.windows() if w.name() not in before])
        if fy is None:
            return
        peak = max(range(len(fy)), key=lambda i: abs(fy[i]))
        near("frequency of the largest peak", fx[peak], f0, 1e-6)

    def spectrum(source, *names, **settings):
        """The table of the result: frequency, real, imaginary, amplitude, angle."""
        before = window_names()
        fft = M.FFT(source, *names)
        for k, v in settings.items():
            getattr(fft, k)(v)
        fft.run()
        r = [w for w in M.app.windows() if w.name() not in before and hasattr(w, "numRows")]
        return [[r[0].cell(c, i + 1) for i in range(r[0].numRows())] for c in range(1, 6)] if len(r) == 1 else [[]] * 5

    @case
    def fft_agrees_with_numpy():
        try:
            import numpy as np
        except ImportError:
            return                                              # a build without numpy
        rnd = np.random.default_rng(2)
        step = 0.25
        for n in (32, 33, 31):                                  # even, odd, prime
            re, im = rnd.normal(size=n), rnd.normal(size=n)
            t, g, l, c = make("num", (step * np.arange(n)).tolist(), re.tolist())
            z = M.newTable("cplx", 2, n); z.confirmClose(False)
            for i in range(n):
                z.setCell(1, i + 1, float(re[i])); z.setCell(2, i + 1, float(im[i]))
            zn = [z.name() + "_1", z.name() + "_2"]
            f = np.arange(n) / (n * step)
            # shifted: zero frequency in the middle, at n // 2
            for what, args, shift, inverse, want in (
                    ("curve", (l, c), False, False, np.fft.fft(re)),
                    ("curve, shifted", (l, c), True, False, np.fft.fft(re)),
                    ("real column", (z, zn[0]), False, False, np.fft.fft(re)),
                    ("complex columns", (z, *zn), False, False, np.fft.fft(re + 1j * im)),
                    ("complex columns, shifted", (z, *zn), True, False, np.fft.fft(re + 1j * im)),
                    ("inverse", (z, *zn), False, True, np.fft.ifft(re + 1j * im))):
                fr, a, b, amp, ang = spectrum(*args, setSampling=step, shiftFrequencies=shift, setInverseFFT=inverse, normalizeAmplitudes=False)
                x = np.fft.fftshift(want) if shift else want
                wf = f - (n // 2) / (n * step) if shift else f
                name = "FFT of %s, %d points: " % (what, n)
                for part, got, right in (("frequencies", fr, wf), ("real part", a, x.real), ("imaginary part", b, x.imag), ("amplitudes", amp, abs(x))):
                    err = largest_error(got, right.tolist())
                    check(name + part, isinstance(err, float) and err < 1e-9, err)
                # an angle is known up to a whole turn
                err = max(abs(np.exp(1j * p) - q / abs(q)) for p, q in zip(ang, x)) if len(ang) == n else ang
                check(name + "angles", isinstance(err, float) and err < 1e-7, err)
            amp = spectrum(l, c, setSampling=step)[3]
            check("normalized amplitudes, %d points: the largest is 1" % n, amp and abs(max(amp) - 1) < 1e-12, amp[:4])
            want = np.fft.fftshift(abs(np.fft.fft(re)))
            check("normalized amplitudes, %d points: the shape is kept" % n, largest_error(amp, (want / want.max()).tolist()) < 1e-9, amp[:4])

    @case
    def fft_of_zeros():
        t, g, l, c = make("zeros", xs, [0] * len(xs))
        r = spectrum(l, c, setSampling=0.5)
        check("FFT of zeros: zeros, not NaN", len(r[3]) == len(xs) and all(v == 0 for v in r[1] + r[2] + r[3]), r[3][:4])

    @case
    def fft_filter_low_pass_removes_the_high_frequency():
        n, fs = 256, 256.0
        tx = [i / fs for i in range(n)]
        sig = [math.sin(2 * math.pi * 4 * x) + math.sin(2 * math.pi * 60 * x) for x in tx]
        t, g, l, c = make("fftf", tx, sig)
        flt = M.FFTFilter(l, c); flt.setFilterType(M.FFTFilter.FilterType.LowPass); flt.setCutoff(20.0); flt.run()
        _, oy = newest_curve(l)
        want = [math.sin(2 * math.pi * 4 * x) for x in tx]
        err = max(abs(a - b) for a, b in zip(oy[8:-8], want[8:-8]))
        check("low pass keeps the 4 Hz wave, drops the 60 Hz one", err < 1e-9, err)

    def filtered(name, tx, ty, kind, *limits, offset=True):
        t, g, l, c = make(name, tx, ty)
        flt = M.FFTFilter(l, c); flt.setFilterType(kind)
        flt.setBand(*limits) if len(limits) == 2 else flt.setCutoff(*limits)
        flt.enableOffset(offset); flt.run()
        return newest_curve(l)

    F = M.FFTFilter.FilterType

    @case
    def fft_filters_do_not_change_what_passes():
        """Whole periods in evenly spaced data: the answer is known exactly. A limit equal to a frequency of the data:
        low and high pass keep it, band pass drops it, band block keeps it."""
        waves = {0: 3.0, 5: 1.0, 20: 0.5, 45: 2.0}             # Hz: amplitude, 0 is the constant part
        for n in (100, 101):                                    # 1 s, but not from zero
            tx = [7 + i / n for i in range(n)]
            part = lambda keep: [sum(a * math.cos(2 * math.pi * f * i / n + f) if f else a for f, a in waves.items() if f in keep) for i in range(n)]
            for what, kind, limits, offset, keep in (
                    ("low pass, everything", F.LowPass, (1000,), True, (0, 5, 20, 45)),
                    ("low pass 30", F.LowPass, (30,), True, (0, 5, 20)),
                    ("low pass at a frequency", F.LowPass, (20,), True, (0, 5, 20)),
                    ("high pass 30", F.HighPass, (30,), True, (45,)),
                    ("high pass at a frequency", F.HighPass, (20,), True, (20, 45)),
                    ("band pass", F.BandPass, (10, 30), False, (20,)),
                    ("band pass with the constant", F.BandPass, (10, 30), True, (0, 20)),
                    ("band pass between frequencies", F.BandPass, (5, 45), False, (20,)),
                    ("band block", F.BandBlock, (10, 30), True, (0, 5, 45)),
                    ("band block without the constant", F.BandBlock, (10, 30), False, (5, 45)),
                    ("band block at frequencies", F.BandBlock, (5, 45), True, (0, 5, 45))):
                ox, oy = filtered("exact", tx, part(waves), kind, *limits, offset=offset)
                err = largest_error(oy, part(keep))
                check("%s, %d points" % (what, n), isinstance(err, float) and err < 1e-9, err)
                check("%s, %d points: the same x" % (what, n), largest_error(ox, tx) == 0, ox[:3])

    @case
    def fft_filters_agree_with_numpy():
        """Noise has every frequency, and a period that is not whole: an independent calculation gives the answer."""
        try:
            import numpy as np
        except ImportError:
            return                                              # a build without numpy
        rnd = np.random.default_rng(1)
        for n in (256, 251):
            step = 0.04
            tx, ty = 3 + step * np.arange(n), rnd.normal(size=n)
            f, s = np.fft.rfftfreq(n, step), np.fft.rfft(ty)
            for what, kind, limits, keep in (("low pass", F.LowPass, (4.321,), f < 4.321), ("high pass", F.HighPass, (4.321,), f > 4.321),
                                             ("band pass", F.BandPass, (2.111, 7.777), (f > 2.111) & (f < 7.777)),
                                             ("band block", F.BandBlock, (2.111, 7.777), (f < 2.111) | (f > 7.777))):
                ox, oy = filtered("noise", tx.tolist(), ty.tolist(), kind, *limits, offset=what == "band block")
                err = largest_error(oy, np.fft.irfft(s * keep, n).tolist())
                check("%s of noise as in numpy, %d points" % (what, n), isinstance(err, float) and err < 1e-9, err)

    @case
    def fft_filter_of_rounded_unsorted_and_uneven_x():
        n = 90
        wave = lambda x: math.sin(2 * math.pi * 3 * x) + math.sin(2 * math.pi * 40 * x)
        ty = [wave(i / n) for i in range(n)]
        ox, oy = filtered("rounded", [round(i / n, 5) for i in range(n)], ty, F.LowPass, 1000)
        check("x rounded to 5 digits: y is not resampled", largest_error(oy, ty) < 1e-9, largest_error(oy, ty))
        order = sorted(range(n), key=lambda i: i * 37 % n)
        ox, oy = filtered("unsorted", [i / n for i in order], [ty[i] for i in order], F.LowPass, 1000)
        check("points in any order are sorted by x", largest_error(oy, ty) < 1e-9, largest_error(oy, ty))
        # uneven points are put on an even grid from the first x to the last; a straight line survives that exactly
        tx = [(i / 50) ** 2 for i in range(51)]
        ox, oy = filtered("uneven", tx, [2 * x + 1 for x in tx], F.LowPass, 1000)
        check("uneven x: an even grid over the whole range", largest_error(ox, [i / 50 for i in range(51)]) < 1e-12, (ox[:2], ox[-2:]))
        check("uneven x: y of the grid", largest_error(oy, [2 * i / 50 + 1 for i in range(51)]) < 1e-9, (oy[:2], oy[-2:]))


start(tests, lang=None)
