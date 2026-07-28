// Seeded Base58, byte-compatible with the Python implementation:
// HKDF-SHA256 Fisher-Yates dictionary shuffle + per-byte rotation offsets
// from a counter-mode SHA-256 stream. Fixed-width: 1 byte = 2 characters.

export const BASE58_ALPHABET =
  '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz';

const HKDF_SALT = new TextEncoder().encode('nakedmolerat/base58-dictionary');
const SHUFFLE_INFO = new TextEncoder().encode('fisher-yates-shuffle');
const ROTATION_INFO = new TextEncoder().encode('per-position-rotation');
const STREAM_LEN = 1024;

export class Base58Error extends Error {}

async function hkdf(seed, info, length) {
  const key = await crypto.subtle.importKey(
    'raw',
    new TextEncoder().encode(seed),
    'HKDF',
    false,
    ['deriveBits'],
  );
  const bits = await crypto.subtle.deriveBits(
    { name: 'HKDF', hash: 'SHA-256', salt: HKDF_SALT, info },
    key,
    length * 8,
  );
  return new Uint8Array(bits);
}

export async function shuffledAlphabet(seed) {
  const stream = await hkdf(seed, SHUFFLE_INFO, STREAM_LEN);
  const chars = BASE58_ALPHABET.split('');
  let pos = 0;
  for (let i = chars.length - 1; i > 0; i--) {
    const bound = i + 1;
    const limit = 256 - (256 % bound); // rejection sampling keeps it unbiased
    let byte;
    do {
      if (pos >= stream.length) throw new Base58Error('HKDF stream exhausted');
      byte = stream[pos++];
    } while (byte >= limit);
    const j = byte % bound;
    [chars[i], chars[j]] = [chars[j], chars[i]];
  }
  return chars.join('');
}

async function rotationOffsets(seed, count) {
  const key = await hkdf(seed, ROTATION_INFO, 32);
  const limit = 256 - (256 % 58);
  const offsets = new Uint8Array(count);
  let filled = 0;
  let counter = 0n;
  const buf = new Uint8Array(40);
  buf.set(key);
  const view = new DataView(buf.buffer);
  while (filled < count) {
    view.setBigUint64(32, counter, false);
    counter++;
    const block = new Uint8Array(await crypto.subtle.digest('SHA-256', buf));
    for (const byte of block) {
      if (byte < limit) {
        offsets[filled++] = byte % 58;
        if (filled === count) break;
      }
    }
  }
  return offsets;
}

export async function encode(data, seed) {
  const alphabet = await shuffledAlphabet(seed);
  const offsets = await rotationOffsets(seed, data.length);
  const out = new Array(data.length * 2);
  for (let i = 0; i < data.length; i++) {
    const rot = offsets[i];
    out[2 * i] = alphabet[(Math.floor(data[i] / 58) + rot) % 58];
    out[2 * i + 1] = alphabet[((data[i] % 58) + rot) % 58];
  }
  return out.join('');
}

export async function decode(text, seed) {
  const alphabet = await shuffledAlphabet(seed);
  const index = new Map([...alphabet].map((c, i) => [c, i]));
  const chars = [...text].filter((c) => !/\s/.test(c));
  if (chars.length % 2 !== 0) {
    throw new Base58Error(
      `input has ${chars.length} characters; expected an even count (2 per byte)`,
    );
  }
  const n = chars.length / 2;
  const offsets = await rotationOffsets(seed, n);
  const data = new Uint8Array(n);
  const erasures = [];
  for (let i = 0; i < n; i++) {
    const rot = offsets[i];
    const hi = index.get(chars[2 * i]);
    const lo = index.get(chars[2 * i + 1]);
    let value = null;
    if (hi !== undefined && lo !== undefined) {
      value = ((hi - rot + 58) % 58) * 58 + ((lo - rot + 58) % 58);
    }
    if (value === null || value > 255) {
      data[i] = 0;
      erasures.push(i);
    } else {
      data[i] = value;
    }
  }
  return { data, erasures };
}
