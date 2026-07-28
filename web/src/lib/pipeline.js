// Full pipeline orchestration, mirroring the CLI:
// encode: AES-256-GCM -> Reed-Solomon -> seeded Base58 -> paper layout
// decode: paper reassembly -> seeded Base58 -> Reed-Solomon -> AES-256-GCM

import * as aes from './crypto.js';
import * as b58 from './base58.js';
import * as rs from './reedsolomon.js';
import * as paper from './paper.js';

export async function encodeToPaper(dataBytes, password, seed) {
  const blob = await aes.encrypt(dataBytes, password);
  const armored = rs.rsEncode(blob);
  const text = await b58.encode(armored, seed);
  return paper.formatPaper(text);
}

export async function decodeFromPaper(rawText, password, seed) {
  const text = paper.parsePaper(rawText);
  const { data, erasures } = await b58.decode(text, seed);
  const blob = rs.rsDecode(data, erasures);
  const bytes = await aes.decrypt(blob, password);
  return { bytes, erasureCount: erasures.length };
}
