"""Small MP3 copies of the checked .wav files, for playing on a phone.

    python to_mp3.py <wav dir> <mp3 dir>

Needs PyAV. Each copy is decoded again and held against its .wav: the same
length within a tenth of a second, and the strongest frequency between 400
and 700 Hz (or 90 to 130 Hz for the old bell) within two cents of the .wav's.
Refuses to overwrite.
"""
import math
import os
import sys

import av
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bells


def encode(y, path):
    out = av.open(path, 'w')
    st = out.add_stream('libmp3lame', rate=bells.SR)
    st.bit_rate = 96000
    st.layout = 'mono'
    data = (np.clip(y, -1, 1) * 32767).astype('<i2')
    step = 1152
    for a in range(0, len(data), step):
        chunk = data[a:a + step]
        fr = av.AudioFrame.from_ndarray(chunk.reshape(1, -1), format='s16', layout='mono')
        fr.sample_rate = bells.SR
        fr.pts = a
        for pkt in st.encode(fr):
            out.mux(pkt)
    for pkt in st.encode(None):
        out.mux(pkt)
    out.close()


def decode(path):
    got = []
    with av.open(path) as c:
        rs = av.AudioResampler(format='s16', layout='mono', rate=bells.SR)
        for fr in c.decode(audio=0):
            for r in rs.resample(fr):
                got.append(r.to_ndarray().reshape(-1))
    return np.concatenate(got).astype(np.float64) / 32767.0


def strongest(y, lo, hi):
    n = len(y)
    spec = np.abs(np.fft.rfft(y * np.hanning(n)))
    a, b = int(lo * n / bells.SR), int(hi * n / bells.SR)
    i = a + int(np.argmax(spec[a:b]))
    return i * bells.SR / n


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, dst = sys.argv[1:]
    os.makedirs(dst, exist_ok=True)
    for name in bells.FILES:
        out = os.path.join(dst, name[:-4] + '.mp3')
        if os.path.exists(out):
            sys.exit('refusing to overwrite %s' % out)
    for name in bells.FILES:
        y = bells.read(os.path.join(src, name))
        out = os.path.join(dst, name[:-4] + '.mp3')
        encode(y, out)
        z = decode(out)
        lo, hi = (90.0, 130.0) if 'old' in name else (400.0, 700.0)
        fy, fz = strongest(y, lo, hi), strongest(z, lo, hi)
        drift = 1200 * math.log2(fz / fy)
        dlen = abs(len(z) - len(y)) / bells.SR
        assert dlen < 0.1, (name, dlen)
        assert abs(drift) < 2.0, (name, fy, fz)
        print('%-24s %6.1f s  %4d KB  length off %.3f s, strongest low note %.2f Hz (%+.2f cents from the wav)'
              % (os.path.basename(out), len(z) / bells.SR, os.path.getsize(out) // 1024, dlen, fz, drift))
    print('all ok')


if __name__ == '__main__':
    main()
