"""Chain-matrix (transmission-line) transfer function of the oral tract, velum closed.

Sondhi & Schroeter 1987 / Flanagan 1972 style: every section is a lossy uniform tube
(viscous, thermal and wall losses via a complex propagation constant and characteristic
impedance), cascaded with ABCD matrices from the lips (radiation impedance) to a
closed-glottis volume-velocity source.  TF = U_lips / U_glottis.

Formants are the local maxima of |TF| (with parabolic refinement) in order.
"""
import numpy as np

RHO = 1.14e-3  # g/cm^3 (VTL uses air at body temperature)
C = 35300.0  # cm/s
MU = 1.86e-4  # dyn s/cm^2
KAPPA = 5.5e-5  # cal/(cm s K) thermal conductivity
CP = 0.24  # cal/(g K)
ETA = 1.4


def radiation_impedance(w, area):
    """Flanagan's piston-in-baffle approximation (R and L in parallel)."""
    a = np.sqrt(area / np.pi)
    r = 128.0 * RHO * C / (9.0 * np.pi**2 * area)
    l = 8.0 * RHO / (3.0 * np.pi * a)
    return (r * 1j * w * l) / (r + 1j * w * l)


def transfer_function(lengths, areas, freqs, losses=True, wall=True, radiation=True):
    """|U_lips/U_glottis| complex, for tube sections ordered glottis -> lips."""
    w = 2 * np.pi * np.asarray(freqs, float)
    lengths = np.asarray(lengths, float)
    areas = np.maximum(np.asarray(areas, float), 1e-4)
    n = len(lengths)
    zl = radiation_impedance(w, areas[-1]) if radiation else np.zeros_like(w, dtype=complex)
    p = zl.astype(complex)
    u = np.ones_like(w, dtype=complex)
    for i in range(n - 1, -1, -1):
        a, l = areas[i], lengths[i]
        s = 2 * np.sqrt(np.pi * a)  # perimeter
        zs = 1j * w * RHO / a  # series impedance per length
        ys = 1j * w * a / (RHO * C**2)
        if losses:
            zs = zs + (s / a**2) * np.sqrt(w * RHO * MU / 2) * (1 + 1j)
            ys = ys + s * (ETA - 1) / (RHO * C**2) * np.sqrt(KAPPA * w / (2 * CP * RHO)) * (1 + 1j)
        if wall:
            # wall constants as reported by VTL for JD3 (tube_wall_mass/stiffness/resistance)
            zw = (5000.0 + 1j * w * 2.4 + 1.0e5 / (1j * np.maximum(w, 1e-9))) / s
            ys = ys + 1.0 / zw
        g = np.sqrt(zs * ys)
        zc = np.sqrt(zs / ys)
        ch, sh = np.cosh(g * l), np.sinh(g * l)
        p, u = ch * p + zc * sh * u, (sh / zc) * p + ch * u
    return 1.0 / u  # U_out/U_in with U_out = 1


def peaks(freqs, mag, n=3, fmin=150.0):
    """First n local maxima above fmin with parabolic refinement (frequency grid uniform)."""
    m = np.asarray(mag, float)
    idx = np.where((m[1:-1] > m[:-2]) & (m[1:-1] >= m[2:]))[0] + 1
    out = []
    df = freqs[1] - freqs[0]
    for i in idx:
        if freqs[i] < fmin:
            continue
        a, b, c = np.log(m[i - 1]), np.log(m[i]), np.log(m[i + 1])
        d = a - 2 * b + c
        off = 0.5 * (a - c) / d if d != 0 else 0.0
        out.append(freqs[i] + off * df)
        if len(out) == n:
            break
    return np.array(out)


def formants(lengths, areas, n=3, fmax=5500.0, df=2.0, **kw):
    f = np.arange(df, fmax, df)
    tf = transfer_function(lengths, areas, f, **kw)
    return peaks(f, np.abs(tf), n=n)
