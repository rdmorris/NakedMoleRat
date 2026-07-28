// Reed-Solomon over GF(2^8), byte-compatible with the Python `reedsolo`
// library at its defaults (prim 0x11d, generator alpha=2, fcr=0) so paper
// backups made by the CLI decode in the browser and vice versa.
// NSYM=80 parity bytes per 255-byte codeword: corrects up to 40 errors, or
// up to 80 known-position erasures, per codeword.

export const NSYM = 80;
const NSIZE = 255;
const PRIM = 0x11d;

export class RSError extends Error {}

const GF_EXP = new Uint8Array(512);
const GF_LOG = new Uint8Array(256);
{
  let x = 1;
  for (let i = 0; i < 255; i++) {
    GF_EXP[i] = x;
    GF_LOG[x] = i;
    x <<= 1;
    if (x & 0x100) x ^= PRIM;
  }
  for (let i = 255; i < 512; i++) GF_EXP[i] = GF_EXP[i - 255];
}

const gfMul = (a, b) => (a === 0 || b === 0 ? 0 : GF_EXP[GF_LOG[a] + GF_LOG[b]]);

function gfDiv(a, b) {
  if (b === 0) throw new RSError('division by zero');
  if (a === 0) return 0;
  return GF_EXP[(GF_LOG[a] + 255 - GF_LOG[b]) % 255];
}

function gfPow(x, power) {
  let p = (GF_LOG[x] * power) % 255;
  if (p < 0) p += 255;
  return GF_EXP[p];
}

const gfInv = (x) => GF_EXP[255 - GF_LOG[x]];

// Polynomials are plain arrays, index 0 = highest-degree coefficient
// (same convention as reedsolo).

function polyMul(p, q) {
  const r = new Array(p.length + q.length - 1).fill(0);
  for (let j = 0; j < q.length; j++) {
    for (let i = 0; i < p.length; i++) {
      r[i + j] ^= gfMul(p[i], q[j]);
    }
  }
  return r;
}

function polyAdd(p, q) {
  const r = new Array(Math.max(p.length, q.length)).fill(0);
  for (let i = 0; i < p.length; i++) r[i + r.length - p.length] = p[i];
  for (let i = 0; i < q.length; i++) r[i + r.length - q.length] ^= q[i];
  return r;
}

const polyScale = (p, x) => p.map((c) => gfMul(c, x));

function polyEval(p, x) {
  let y = p[0];
  for (let i = 1; i < p.length; i++) y = gfMul(y, x) ^ p[i];
  return y;
}

function generatorPoly(nsym) {
  let g = [1];
  for (let i = 0; i < nsym; i++) g = polyMul(g, [1, gfPow(2, i)]);
  return g;
}

const GEN = generatorPoly(NSYM);

function encodeChunk(data) {
  const out = new Uint8Array(data.length + NSYM);
  out.set(data);
  for (let i = 0; i < data.length; i++) {
    const coef = out[i];
    if (coef !== 0) {
      for (let j = 1; j < GEN.length; j++) out[i + j] ^= gfMul(GEN[j], coef);
    }
  }
  out.set(data); // synthetic division scrambled the message part; restore it
  return out;
}

function calcSyndromes(msg, nsym) {
  const synd = [0]; // reedsolo pads with a leading 0 for mathematical precision
  for (let i = 0; i < nsym; i++) synd.push(polyEval(msg, gfPow(2, i)));
  return synd;
}

function forneySyndromes(synd, erasePos, nmess) {
  const posRev = erasePos.map((p) => nmess - 1 - p);
  const fsynd = synd.slice(1);
  for (let i = 0; i < erasePos.length; i++) {
    const x = gfPow(2, posRev[i]);
    for (let j = 0; j < fsynd.length - 1; j++) {
      fsynd[j] = gfMul(fsynd[j], x) ^ fsynd[j + 1];
    }
  }
  return fsynd;
}

function findErrorLocator(synd, nsym, eraseCount) {
  let errLoc = [1];
  let oldLoc = [1];
  const syndShift = synd.length - nsym;
  for (let i = 0; i < nsym - eraseCount; i++) {
    const K = i + syndShift;
    let delta = synd[K];
    for (let j = 1; j < errLoc.length; j++) {
      delta ^= gfMul(errLoc[errLoc.length - 1 - j], synd[K - j]);
    }
    oldLoc = oldLoc.concat([0]);
    if (delta !== 0) {
      if (oldLoc.length > errLoc.length) {
        const newLoc = polyScale(oldLoc, delta);
        oldLoc = polyScale(errLoc, gfInv(delta));
        errLoc = newLoc;
      }
      errLoc = polyAdd(errLoc, polyScale(oldLoc, delta));
    }
  }
  while (errLoc.length && errLoc[0] === 0) errLoc.shift();
  const errs = errLoc.length - 1;
  if (errs * 2 + eraseCount > nsym) {
    throw new RSError('too many errors to recover');
  }
  return errLoc;
}

function findErrors(errLocReversed, nmess) {
  const errs = errLocReversed.length - 1;
  const errPos = [];
  for (let i = 0; i < nmess; i++) {
    if (polyEval(errLocReversed, gfPow(2, i)) === 0) errPos.push(nmess - 1 - i);
  }
  if (errPos.length !== errs) {
    throw new RSError('could not locate the errors');
  }
  return errPos;
}

function findErrataLocator(ePos) {
  let eLoc = [1];
  for (const i of ePos) eLoc = polyMul(eLoc, polyAdd([1], [gfPow(2, i), 0]));
  return eLoc;
}

function findErrorEvaluator(synd, errLoc, nsym) {
  const product = polyMul(synd, errLoc);
  return product.slice(product.length - (nsym + 1)); // remainder mod x^(nsym+1)
}

function correctErrata(msgIn, synd, errPos) {
  const coefPos = errPos.map((p) => msgIn.length - 1 - p);
  const errLoc = findErrataLocator(coefPos);
  const errEval = findErrorEvaluator(
    synd.slice().reverse(),
    errLoc,
    errLoc.length - 1,
  ).reverse();

  const X = coefPos.map((cp) => gfPow(2, -(255 - cp)));
  const E = new Array(msgIn.length).fill(0);
  for (let i = 0; i < X.length; i++) {
    const Xi = X[i];
    const XiInv = gfInv(Xi);
    let errLocPrime = 1;
    for (let j = 0; j < X.length; j++) {
      if (j !== i) errLocPrime = gfMul(errLocPrime, 1 ^ gfMul(XiInv, X[j]));
    }
    if (errLocPrime === 0) throw new RSError('could not find error magnitude');
    let y = polyEval(errEval.slice().reverse(), XiInv);
    y = gfMul(gfPow(Xi, 1), y);
    E[errPos[i]] = gfDiv(y, errLocPrime);
  }
  const out = Uint8Array.from(msgIn);
  for (let k = 0; k < out.length; k++) out[k] ^= E[k];
  return out;
}

function decodeChunk(msgIn, erasePos) {
  if (msgIn.length <= NSYM) {
    throw new RSError('message chunk too short to contain data');
  }
  const msg = Uint8Array.from(msgIn);
  for (const p of erasePos) msg[p] = 0;
  if (erasePos.length > NSYM) throw new RSError('too many erasures to recover');

  let synd = calcSyndromes(Array.from(msg), NSYM);
  if (Math.max(...synd) === 0) return msg.slice(0, msg.length - NSYM);

  const fsynd = forneySyndromes(synd, erasePos, msg.length);
  const errLoc = findErrorLocator(fsynd, NSYM, erasePos.length);
  const errPos = findErrors(errLoc.slice().reverse(), msg.length);

  const corrected = correctErrata(msg, synd, erasePos.concat(errPos));
  synd = calcSyndromes(Array.from(corrected), NSYM);
  if (Math.max(...synd) > 0) throw new RSError('could not correct message');
  return corrected.slice(0, corrected.length - NSYM);
}

export function rsEncode(data) {
  const chunkSize = NSIZE - NSYM;
  const parts = [];
  for (let i = 0; i < data.length; i += chunkSize) {
    parts.push(encodeChunk(data.slice(i, i + chunkSize)));
  }
  return concat(parts);
}

export function rsDecode(data, erasePos = []) {
  const parts = [];
  for (let start = 0; start < data.length; start += NSIZE) {
    const chunk = data.slice(start, start + NSIZE);
    const chunkErase = erasePos
      .filter((p) => p >= start && p < start + NSIZE)
      .map((p) => p - start);
    parts.push(decodeChunk(chunk, chunkErase));
  }
  return concat(parts);
}

function concat(parts) {
  const total = parts.reduce((n, p) => n + p.length, 0);
  const out = new Uint8Array(total);
  let offset = 0;
  for (const p of parts) {
    out.set(p, offset);
    offset += p.length;
  }
  return out;
}
