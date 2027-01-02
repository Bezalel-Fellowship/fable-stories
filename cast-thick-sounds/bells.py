"""The sounds of "Cast Thick", computed.

The story is about a bell that is really five notes. This writes those notes
as sound: the bell as cast, its five voices woken one at a time by a whistle,
the throb of its lowest voice against a flute, the same bell with the five
brought into agreement, and the old town bell striking seven.

    python bells.py render <out dir>     write the .wav files (refuses to overwrite)
    python bells.py check <out dir>      read them back and measure them
    python bells.py --control            break each sound on purpose; the check must refuse each

Whoever wrote this cannot hear. Every claim the README makes about a file is
measured from the file by `check`, which reads the samples and knows nothing
of how they were made except the numbers in BELLS below.
"""
import math
import os
import sys
import tempfile
import wave

import numpy as np
from scipy.signal import find_peaks, lfilter

SR = 22050


def cents(ratio_cents):
    return 2.0 ** (ratio_cents / 1200.0)


# The five principal partials of a tuned bell, as ratios to the nominal:
# hum two octaves below, prime one octave below, tierce a minor third over
# the prime, quint a fifth over the prime, nominal.
TRUE = {'hum': 0.25, 'prime': 0.5, 'tierce': 0.5 * cents(300),
        'quint': 0.5 * cents(700), 'nominal': 1.0}
ORDER = ['hum', 'prime', 'tierce', 'quint', 'nominal']

# Partials above the nominal. The tuning lathe cannot move these, so they are
# the same in every version of one bell. Ratios are typical figures from
# memory, not measured from any bell.
UPPER = [(1.48, 0.45, 0.5), (2.04, 0.35, 0.35), (2.65, 0.18, 0.2), (3.3, 0.12, 0.15)]

# name -> (relative loudness at the stroke, ring time as a share of the hum's)
VOICE = {'hum': (0.5, 1.0), 'prime': (0.7, 0.7), 'tierce': (1.0, 0.6),
         'quint': (0.25, 0.3), 'nominal': (1.0, 0.5)}

BELLS = {
    # Francois's bell as it came from the mould: a small treble bell, because
    # a whistle has to reach its lowest voice. Cents off true, per voice.
    'as_cast': dict(nominal=2093.0, ring=4.0,
                    off={'hum': +5.0, 'prime': -15.0, 'tierce': +45.0, 'quint': 0.0, 'nominal': 0.0}),
    # The same bell when the five agree.
    'tuned': dict(nominal=2093.0, ring=4.0,
                  off={'hum': 0.0, 'prime': 0.0, 'tierce': 0.0, 'quint': 0.0, 'nominal': 0.0}),
    # The great old bell of the town: the lowest voice most of a tone sharp.
    'old': dict(nominal=392.0, ring=12.0,
                off={'hum': +170.0, 'prime': -50.0, 'tierce': +20.0, 'quint': -30.0, 'nominal': 0.0}),
}

THROB_BEATS = 9
WAKE_HOLD = 2.0     # seconds the whistle rests on a voice
WAKE_BREATH = 0.8   # seconds of no whistle after it, the voice left ringing
WAKE_RING = 0.7     # ring time used for a woken voice (see the README)


def freqs(bell):
    b = BELLS[bell]
    return {k: b['nominal'] * TRUE[k] * cents(b['off'][k]) for k in ORDER}


def ramp(n, edge=0.03):
    e = max(1, int(edge * SR))
    w = np.ones(n)
    if n >= 2 * e:
        w[:e] = np.linspace(0, 1, e)
        w[-e:] = np.linspace(1, 0, e)
    return w


def stroke(bell, seconds, rng):
    """One blow of the clapper: every partial starts together and dies at its own rate."""
    b = BELLS[bell]
    f = freqs(bell)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for k in ORDER:
        amp, share = VOICE[k]
        y += amp * np.exp(-t / (b['ring'] * share)) * np.sin(2 * math.pi * f[k] * t)
    for ratio, amp, share in UPPER:
        y += amp * np.exp(-t / (b['ring'] * share)) * np.sin(2 * math.pi * b['nominal'] * ratio * t)
    click = rng.standard_normal(n) * np.exp(-t / 0.004) * 0.6
    return y + click


def whistle_track(bell):
    """The whistle's frequency and loudness over time, and where each hold and breath falls."""
    f = freqs(bell)
    inst, amp, marks = [], [], []
    now = 0.0
    at = 400.0
    rate = 3.0   # semitones a second
    for k in ORDER:
        semis = 12 * math.log2(f[k] / at)
        n = max(1, int(abs(semis) / rate * SR))
        inst.append(at * (f[k] / at) ** (np.arange(n) / n))
        amp.append(ramp(n))
        now += n / SR
        n = int(WAKE_HOLD * SR)
        inst.append(np.full(n, f[k]))
        amp.append(ramp(n))
        hold0 = now
        now += n / SR
        n = int(WAKE_BREATH * SR)
        inst.append(np.full(n, f[k]))
        amp.append(np.zeros(n))
        marks.append((k, hold0, now, now + n / SR))
        now += n / SR
        at = f[k]
        rate = 6.0
    tail = int(1.5 * SR)
    inst.append(np.full(tail, at))
    amp.append(np.zeros(tail))
    return np.concatenate(inst), np.concatenate(amp), marks


def woken(bell, leave_out=None):
    """A whistle slid upward past the bell; each voice is a resonator the whistle drives."""
    f = freqs(bell)
    inst, amp, marks = whistle_track(bell)
    phase = 2 * math.pi * np.cumsum(inst) / SR
    whistle = amp * (np.sin(phase) + 0.08 * np.sin(2 * phase))
    out = 0.22 * whistle
    r = math.exp(-1.0 / (WAKE_RING * SR))
    for k in ORDER:
        if k == leave_out:
            continue
        w = 2 * math.pi * f[k] / SR
        y = lfilter([1.0], [1.0, -2 * r * math.cos(w), r * r], whistle)
        out = out + 0.6 * y / np.max(np.abs(y))
    return out, marks


def throb(bell, beats=THROB_BEATS):
    """A flute on the true lowest note and the bell's own lowest voice beside it."""
    true = BELLS[bell]['nominal'] * TRUE['hum']
    mine = freqs(bell)['hum']
    rate = abs(mine - true)
    span = beats / rate
    n = int(span * SR)
    t = np.arange(n) / SR
    flute = np.sin(2 * math.pi * true * t) + 0.25 * np.sin(4 * math.pi * true * t) \
        + 0.1 * np.sin(6 * math.pi * true * t)
    voice = np.sin(2 * math.pi * mine * t + math.pi)   # starts at a low point of the throb
    body = 0.5 * flute + 0.5 * voice
    lead = np.zeros(int(0.3 * SR))
    return np.concatenate([lead, body, lead]), rate


def old_bell_seven(rng, strokes=7, gap=2.2):
    n = int((gap * (strokes - 1) + 10.0) * SR)
    y = np.zeros(n)
    for i in range(strokes):
        s = stroke('old', 10.0, rng)
        a = int(i * gap * SR)
        y[a:a + len(s)] += s[:n - a]
    return y


def norm(y, peak=0.8):
    return y * (peak / np.max(np.abs(y)))


def write(path, y):
    if os.path.exists(path):
        sys.exit('refusing to overwrite %s' % path)
    data = (np.clip(y, -1, 1) * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def read(path):
    with wave.open(path, 'rb') as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2 and w.getframerate() == SR, path
        return np.frombuffer(w.readframes(w.getnframes()), dtype='<i2').astype(np.float64) / 32767.0


FILES = ['1_as_cast.wav', '2_whistled_awake.wav', '3_the_throb.wav', '4_tuned.wav',
         '5_old_bell_seven.wav', 'programme.wav']


def render(out, breakage=None):
    """breakage is only for --control: one deliberate fault."""
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(1644)
    parts = []
    y = norm(stroke('tuned' if breakage == 'cast_is_true' else 'as_cast', 10.0, rng))
    write(os.path.join(out, FILES[0]), y); parts.append(y)
    y, _ = woken('as_cast', leave_out='tierce' if breakage == 'four_voices' else None)
    y = norm(y)
    write(os.path.join(out, FILES[1]), y); parts.append(y)
    y, _ = throb('as_cast', beats=7 if breakage == 'seven_beats' else THROB_BEATS)
    y = norm(y, 0.6)
    write(os.path.join(out, FILES[2]), y); parts.append(y)
    y = norm(stroke('as_cast' if breakage == 'tuned_is_cast' else 'tuned', 10.0, rng))
    write(os.path.join(out, FILES[3]), y); parts.append(y)
    y = norm(old_bell_seven(rng, strokes=6 if breakage == 'six_strokes' else 7))
    write(os.path.join(out, FILES[4]), y); parts.append(y)
    gap = np.zeros(int(1.2 * SR))
    whole = []
    for p in parts:
        whole += [p, gap]
    write(os.path.join(out, FILES[5]), np.concatenate(whole[:-1]))


# ---- the second reading: from the samples alone ----

def peak_near(y, f, width_cents=40.0):
    """The strongest frequency within width_cents of f, by a windowed transform
    with the peak's place refined between bins."""
    n = len(y)
    spec = np.abs(np.fft.rfft(y * np.hanning(n)))
    lo = int(f / cents(width_cents) * n / SR)
    hi = int(f * cents(width_cents) * n / SR) + 1
    i = lo + int(np.argmax(spec[lo:hi]))
    a, b, c = np.log(spec[i - 1] + 1e-30), np.log(spec[i] + 1e-30), np.log(spec[i + 1] + 1e-30)
    d = 0.5 * (a - c) / (a - 2 * b + c)
    return (i + d) * SR / n, spec[i]


def off_cents(found, want):
    return 1200.0 * math.log2(found / want)


def check_stroke(y, bell, say):
    ok = True
    f = freqs(bell)
    nominal = BELLS[bell]['nominal']
    for k in ORDER:
        found, _ = peak_near(y, f[k])
        from_true = off_cents(found, nominal * TRUE[k])
        good = abs(off_cents(found, f[k])) < 1.5
        ok &= good
        say('    %-8s %9.2f Hz  %+7.1f cents from true  %s' % (k, found, from_true, 'ok' if good else 'WRONG'))
    return ok


def count_swells(y):
    hop = int(0.01 * SR)
    win = int(0.04 * SR)
    env = np.array([np.sqrt(np.mean(y[i:i + win] ** 2)) for i in range(0, len(y) - win, hop)])
    k = np.ones(9) / 9
    env = np.convolve(env, k, mode='same')
    peaks, _ = find_peaks(env, prominence=0.25 * env.max())
    return len(peaks)


def count_strokes(y, above=4000.0):
    """Blows of the clapper: bursts of sound above every partial of the bell,
    where only the clapper's click is."""
    spec = np.fft.rfft(y)
    spec[:int(above * len(y) / SR)] = 0
    high = np.fft.irfft(spec, len(y))
    hop = int(0.005 * SR)
    env = np.array([0.0] + [np.sqrt(np.mean(high[i:i + hop] ** 2)) for i in range(0, len(high) - hop, hop)])
    # the leading zero lets a blow on the file's first sample count as a peak
    peaks, _ = find_peaks(env, height=0.3 * env.max(), distance=int(0.5 / 0.005))
    return len(peaks)


def check(out, say=print):
    ok = True
    say('1 the bell as cast')
    ok &= check_stroke(read(os.path.join(out, FILES[0])), 'as_cast', say)

    say('2 whistled awake: what rings in each breath after the whistle stops')
    y = read(os.path.join(out, FILES[1]))
    _, _, marks = whistle_track('as_cast')
    f = freqs('as_cast')
    loud = []
    for k, hold0, stop, until in marks:
        seg = y[int((stop + 0.1) * SR):int((until - 0.05) * SR)]
        found, _ = peak_near(seg, f[k], 60.0)
        level = float(np.sqrt(np.mean(seg ** 2)))
        loud.append(level)
        good = abs(off_cents(found, f[k])) < 3.0
        ok &= good
        say('    %-8s %9.2f Hz, level %.3f  %s' % (k, found, level, 'ok' if good else 'WRONG'))
    quiet = min(loud) < 0.25 * max(loud)
    if quiet:
        ok = False
        say('    a voice did not answer: WRONG')

    say('3 the throb')
    y = read(os.path.join(out, FILES[2]))
    swells = count_swells(y)
    good = swells == THROB_BEATS
    ok &= good
    say('    swells counted: %d  %s' % (swells, 'ok' if good else 'WRONG (want %d)' % THROB_BEATS))

    say('4 the bell tuned')
    ok &= check_stroke(read(os.path.join(out, FILES[3])), 'tuned', say)

    say('5 the old bell')
    y = read(os.path.join(out, FILES[4]))
    ok &= check_stroke(y, 'old', say)
    n = count_strokes(y)
    good = n == 7
    ok &= good
    say('    strokes counted: %d  %s' % (n, 'ok' if good else 'WRONG (want 7)'))

    say('programme')
    whole = read(os.path.join(out, FILES[5]))
    parts = [read(os.path.join(out, name)) for name in FILES[:5]]
    want = sum(len(p) for p in parts) + 4 * int(1.2 * SR)
    good = len(whole) == want and np.array_equal(whole[:len(parts[0])], parts[0])
    ok &= good
    say('    %.1f s, the five in order  %s' % (len(whole) / SR, 'ok' if good else 'WRONG'))
    return ok


def control():
    base = os.environ.get('BELLS_TMP') or tempfile.gettempdir()
    faults = ['cast_is_true', 'four_voices', 'seven_beats', 'tuned_is_cast', 'six_strokes']
    d = tempfile.mkdtemp(prefix='bells_ctl_', dir=base)
    good = os.path.join(d, 'good')
    render(good)
    lines = []
    if not check(good, lines.append):
        print('\n'.join(lines))
        sys.exit('control: the unbroken sounds did not pass')
    print('control: the unbroken sounds pass')
    for fault in faults:
        bad = os.path.join(d, fault)
        render(bad, breakage=fault)
        lines = []
        if check(bad, lines.append):
            print('control FAILED: the check passed sounds broken by "%s"' % fault)
            sys.exit(3)
        wrong = [ln.strip() for ln in lines if 'WRONG' in ln]
        print('control: "%s" refused (%d lines wrong; first: %s)' % (fault, len(wrong), wrong[0]))
    print('control ok: %d faults, each refused' % len(faults))


def main():
    a = sys.argv[1:]
    if a == ['--control']:
        control()
    elif len(a) == 2 and a[0] == 'render':
        render(a[1])
        print('wrote %d files to %s' % (len(FILES), a[1]))
    elif len(a) == 2 and a[0] == 'check':
        if not check(a[1]):
            sys.exit(1)
        print('all ok')
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
