import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

import * as b58 from '../src/lib/base58.js';
import * as rs from '../src/lib/reedsolomon.js';
import * as paper from '../src/lib/paper.js';
import { encodeToPaper, decodeFromPaper } from '../src/lib/pipeline.js';

const fixture = JSON.parse(
  readFileSync(
    fileURLToPath(new URL('./fixtures/python-backup.json', import.meta.url)),
    'utf-8',
  ),
);

const hexToBytes = (hex) =>
  Uint8Array.from(hex.match(/.{2}/g).map((h) => parseInt(h, 16)));

// Deterministic PRNG so damage simulation is reproducible (mulberry32)
function prng(seed) {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

describe('reed-solomon', () => {
  it('round-trips and corrects errors', () => {
    const rand = prng(1);
    const data = Uint8Array.from({ length: 500 }, () => Math.floor(rand() * 256));
    const encoded = rs.rsEncode(data);
    expect(rs.rsDecode(encoded)).toEqual(data);

    const damaged = Uint8Array.from(encoded);
    const positions = new Set();
    while (positions.size < 30) positions.add(Math.floor(rand() * 255));
    for (const p of positions) damaged[p] ^= 0xa5;
    expect(rs.rsDecode(damaged)).toEqual(data);
  });

  it('corrects erasures beyond plain error capacity', () => {
    const rand = prng(2);
    const data = Uint8Array.from({ length: 100 }, () => Math.floor(rand() * 256));
    const encoded = Uint8Array.from(rs.rsEncode(data));
    const positions = [];
    while (positions.length < rs.NSYM) {
      const p = Math.floor(rand() * encoded.length);
      if (!positions.includes(p)) positions.push(p);
    }
    for (const p of positions) encoded[p] = 0;
    expect(rs.rsDecode(encoded, positions)).toEqual(data);
  });

  it('throws when corruption exceeds capacity', () => {
    const data = Uint8Array.from({ length: 150 }, (_, i) => i % 256);
    const encoded = Uint8Array.from(rs.rsEncode(data));
    for (let i = 0; i < 120; i++) encoded[i] ^= 0xff;
    expect(() => rs.rsDecode(encoded)).toThrow();
  });
});

describe('seeded base58', () => {
  it('matches the Python dictionary shuffle', async () => {
    expect(await b58.shuffledAlphabet(fixture.seed)).toBe(fixture.shuffledAlphabet);
  });

  it('round-trips with rotation and masks the byte-boundary pattern', async () => {
    const rand = prng(3);
    const data = Uint8Array.from({ length: 512 }, () => Math.floor(rand() * 256));
    const text = await b58.encode(data, 'rotation-seed');
    const highDigits = new Set([...text].filter((_, i) => i % 2 === 0));
    expect(highDigits.size).toBeGreaterThan(40); // would be <= 5 without rotation
    const { data: decoded, erasures } = await b58.decode(text, 'rotation-seed');
    expect(decoded).toEqual(data);
    expect(erasures).toEqual([]);
  });
});

describe('full pipeline', () => {
  it('round-trips clean text', async () => {
    const payload = new TextEncoder().encode('attack at dawn — bring the 🐀');
    const page = await encodeToPaper(payload, 'pw', 'seed');
    const { bytes, erasureCount } = await decodeFromPaper(page, 'pw', 'seed');
    expect(bytes).toEqual(payload);
    expect(erasureCount).toBe(0);
  });

  it('survives a dropped line plus 5% character corruption', async () => {
    const rand = prng(4);
    const payload = Uint8Array.from({ length: 512 }, () => Math.floor(rand() * 256));
    const page = await encodeToPaper(payload, 'pw', 'seed');

    const lines = page.split('\n').filter(Boolean);
    const dataIdx = lines.flatMap((l, i) => (l.startsWith('#') ? [] : [i]));
    lines.splice(dataIdx[2], 1); // drop a whole line
    const damaged = lines.map((line) => {
      if (line.startsWith('#') || !line.includes(':')) return line;
      const chars = [...line];
      const start = line.indexOf(':') + 1;
      for (let c = start; c < chars.length; c++) {
        if (b58.BASE58_ALPHABET.includes(chars[c]) && rand() < 0.05) {
          let repl;
          do {
            repl = b58.BASE58_ALPHABET[Math.floor(rand() * 58)];
          } while (repl === chars[c]);
          chars[c] = repl;
        }
      }
      return chars.join('');
    });

    const { bytes } = await decodeFromPaper(damaged.join('\n'), 'pw', 'seed');
    expect(bytes).toEqual(payload);
  });

  it('rejects a wrong password', async () => {
    const page = await encodeToPaper(new TextEncoder().encode('secret'), 'right', 's');
    await expect(decodeFromPaper(page, 'wrong', 's')).rejects.toThrow(
      /wrong password or corrupted/,
    );
  });
});

describe('python interop', () => {
  it('decodes a backup produced by the Python CLI', async () => {
    const { bytes, erasureCount } = await decodeFromPaper(
      fixture.paper,
      fixture.password,
      fixture.seed,
    );
    expect(bytes).toEqual(hexToBytes(fixture.payloadHex));
    expect(erasureCount).toBe(0);
  });

  it('decodes the Python backup even after OCR-style damage', async () => {
    const rand = prng(5);
    const lines = fixture.paper.split('\n').filter(Boolean);
    const dataIdx = lines.flatMap((l, i) => (l.startsWith('#') ? [] : [i]));
    lines.splice(dataIdx[1], 1); // dropped line
    const damaged = lines
      .map((line) => {
        if (line.startsWith('#') || !line.includes(':')) return line;
        // OCR turning ':' into ';' plus a few flipped characters
        const chars = [...line.replace(': ', '; ')];
        const start = line.indexOf(':') + 1;
        for (let c = start; c < chars.length; c++) {
          if (b58.BASE58_ALPHABET.includes(chars[c]) && rand() < 0.03) {
            chars[c] = chars[c] === 'a' ? 'b' : 'a';
          }
        }
        return chars.join('');
      })
      .join('\n');

    const { bytes } = await decodeFromPaper(damaged, fixture.password, fixture.seed);
    expect(bytes).toEqual(hexToBytes(fixture.payloadHex));
  });

  it('paper format matches Python byte-for-byte', async () => {
    const reparsed = paper.parsePaper(fixture.paper);
    expect(paper.formatPaper(reparsed)).toBe(fixture.paper);
  });
});
