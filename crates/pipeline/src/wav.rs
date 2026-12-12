//! Minimal WAV reader (PCM 8/16/24/32 bit and IEEE float 32, any channel count mixed down to mono).
//! Adapters convert every corpus format (FLAC, MP3, ...) to WAV with ffmpeg; no codec dependencies here.

pub struct Wav {
    pub rate: u32,
    /// Mono samples, normalised to +-1.
    pub samples: Vec<f32>,
    /// Sample-rate-independent check value: fraction of samples (all channels) at full scale.
    pub clip_frac: f64,
    pub peak: f64,
}

fn u16le(b: &[u8], i: usize) -> u16 {
    u16::from_le_bytes([b[i], b[i + 1]])
}
fn u32le(b: &[u8], i: usize) -> u32 {
    u32::from_le_bytes([b[i], b[i + 1], b[i + 2], b[i + 3]])
}

pub fn parse(b: &[u8]) -> Result<Wav, String> {
    if b.len() < 12 || &b[0..4] != b"RIFF" || &b[8..12] != b"WAVE" {
        return Err("not a RIFF/WAVE file".into());
    }
    let (mut fmt, mut data): (Option<(u16, u16, u32, u16)>, Option<&[u8]>) = (None, None);
    let mut i = 12;
    while i + 8 <= b.len() {
        let id = &b[i..i + 4];
        let mut len = u32le(b, i + 4) as usize;
        let body = i + 8;
        if body + len > b.len() {
            len = b.len() - body; // truncated or streamed (length 0xFFFFFFFF) file: take what is there
        }
        if id == b"fmt " && len >= 16 {
            let mut tag = u16le(b, body);
            if tag == 0xFFFE && len >= 26 {
                tag = u16le(b, body + 24); // WAVE_FORMAT_EXTENSIBLE: sub-format
            }
            fmt = Some((tag, u16le(b, body + 2), u32le(b, body + 4), u16le(b, body + 14)));
        } else if id == b"data" {
            data = Some(&b[body..body + len]);
        }
        i = body + len + (len & 1);
    }
    let (tag, ch, rate, bits) = fmt.ok_or("no fmt chunk")?;
    let data = data.ok_or("no data chunk")?;
    let ch = ch as usize;
    if ch == 0 || rate == 0 {
        return Err("bad fmt chunk".into());
    }
    let bytes = (bits / 8) as usize;
    let read = |p: usize| -> Result<f32, String> {
        Ok(match (tag, bits) {
            (1, 8) => (data[p] as f32 - 128.0) / 128.0,
            (1, 16) => i16::from_le_bytes([data[p], data[p + 1]]) as f32 / 32768.0,
            (1, 24) => (i32::from_le_bytes([0, data[p], data[p + 1], data[p + 2]]) >> 8) as f32 / 8388608.0,
            (1, 32) => i32::from_le_bytes([data[p], data[p + 1], data[p + 2], data[p + 3]]) as f32 / 2147483648.0,
            (3, 32) => f32::from_le_bytes([data[p], data[p + 1], data[p + 2], data[p + 3]]),
            _ => return Err(format!("unsupported WAV format tag {tag}, {bits} bit")),
        })
    };
    let frames = data.len() / (bytes.max(1) * ch);
    let (mut samples, mut clipped, mut peak) = (Vec::with_capacity(frames), 0usize, 0f64);
    for f in 0..frames {
        let mut m = 0f32;
        for c in 0..ch {
            let v = read((f * ch + c) * bytes)?;
            if v.abs() >= 0.999 {
                clipped += 1;
            }
            peak = peak.max(v.abs() as f64);
            m += v;
        }
        samples.push(m / ch as f32);
    }
    Ok(Wav {
        rate,
        samples,
        clip_frac: clipped as f64 / (frames * ch).max(1) as f64,
        peak,
    })
}

/// Write 16-bit mono PCM (used by tests).
pub fn write16(x: &[f32], rate: u32) -> Vec<u8> {
    let mut o = Vec::new();
    o.extend(b"RIFF");
    o.extend(((36 + 2 * x.len()) as u32).to_le_bytes());
    o.extend(b"WAVEfmt ");
    o.extend(16u32.to_le_bytes());
    o.extend([1, 0, 1, 0]);
    o.extend(rate.to_le_bytes());
    o.extend((rate * 2).to_le_bytes());
    o.extend([2, 0, 16, 0]);
    o.extend(b"data");
    o.extend(((2 * x.len()) as u32).to_le_bytes());
    for v in x {
        o.extend(((v * 32768.0).round().clamp(-32768.0, 32767.0) as i16).to_le_bytes());
    }
    o
}
