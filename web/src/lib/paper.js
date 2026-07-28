// Paper layout, byte-compatible with the Python implementation: numbered
// 60-character lines in 12 groups of 5, '#' metadata header, label-based
// reassembly that turns dropped/torn lines into erasure placeholders.

export const GROUP_SIZE = 5;
export const GROUPS_PER_LINE = 12;
export const CHARS_PER_LINE = GROUP_SIZE * GROUPS_PER_LINE;
export const PLACEHOLDER = '?';

export class PaperError extends Error {}

export function formatPaper(text) {
  const nLines = Math.max(1, Math.ceil(text.length / CHARS_PER_LINE));
  const width = String(nLines).length;
  // "chars"/"rows" use only Base58-safe letters so the CLI's OCR whitelist
  // can reproduce this line ("lines" contains 'l', excluded from Base58)
  const header =
    '# NakedMoleRat v1 paper backup -- print in a monospaced font\n' +
    `# chars=${text.length} rows=${nLines}\n` +
    '# Recover: nakedmolerat decode -i <file> -o <out> -p <password> -s <seed>\n';
  const lines = [];
  for (let i = 0; i < nLines; i++) {
    const chunk = text.slice(i * CHARS_PER_LINE, (i + 1) * CHARS_PER_LINE);
    const groups = [];
    for (let j = 0; j < chunk.length; j += GROUP_SIZE) {
      groups.push(chunk.slice(j, j + GROUP_SIZE));
    }
    lines.push(`${String(i + 1).padStart(width, '0')}: ` + groups.join(' '));
  }
  return header + lines.join('\n') + '\n';
}

// Lenient: OCR may drop the '#' or squeeze whitespace; pre-v0.2.1 pages say "lines="
const META_RE = /chars\s*=\s*(\d+)\s*(?:rows|lines|ines)\s*=\s*(\d+)/;
const LINE_RE = /^\s*(\d{1,6})\s*[:;.,]\s*(.*)$/; // lenient: OCR mangles ':'

export function parsePaper(raw) {
  let totalChars = null;
  let totalLines = null;
  const payloads = new Map();
  for (const line of raw.split('\n')) {
    const stripped = line.trim();
    if (!stripped) continue;
    const meta = stripped.match(META_RE);
    if (meta) {
      totalChars = parseInt(meta[1], 10);
      totalLines = parseInt(meta[2], 10);
      continue;
    }
    if (stripped.startsWith('#')) continue;
    const match = line.match(LINE_RE);
    if (!match) continue; // unreadable label: the line's span stays erased
    const idx = parseInt(match[1], 10);
    const payload = match[2].replace(/\s/g, '');
    if (payloads.has(idx)) {
      if (payloads.get(idx) !== payload) payloads.set(idx, null); // conflict
    } else {
      payloads.set(idx, payload);
    }
  }

  if (totalChars === null) {
    if (payloads.size === 0) throw new PaperError('no readable data lines found');
    const last = Math.max(...payloads.keys());
    const tail = payloads.get(last);
    if (tail === null) {
      throw new PaperError(
        'cannot determine backup length: metadata header missing and final line unreadable',
      );
    }
    totalLines = last;
    totalChars = (last - 1) * CHARS_PER_LINE + tail.length;
  }

  const out = new Array(totalChars).fill(PLACEHOLDER);
  for (const [idx, payload] of payloads) {
    if (payload === null || idx < 1 || idx > totalLines) continue;
    const start = (idx - 1) * CHARS_PER_LINE;
    const expected = Math.min(CHARS_PER_LINE, totalChars - start);
    if (payload.length !== expected) continue; // torn line: erase, don't misalign
    for (let i = 0; i < expected; i++) out[start + i] = payload[i];
  }
  return out.join('');
}
