// AES-256-GCM + PBKDF2-HMAC-SHA256 via WebCrypto, byte-compatible with the
// Python CLI: blob = salt (16) || nonce (12) || ciphertext+tag.

const SALT_SIZE = 16;
const NONCE_SIZE = 12;
const ITERATIONS = 600000;

export class DecryptionError extends Error {}

async function deriveKey(password, salt, usage) {
  const material = await crypto.subtle.importKey(
    'raw',
    new TextEncoder().encode(password),
    'PBKDF2',
    false,
    ['deriveKey'],
  );
  return crypto.subtle.deriveKey(
    { name: 'PBKDF2', hash: 'SHA-256', salt, iterations: ITERATIONS },
    material,
    { name: 'AES-GCM', length: 256 },
    false,
    [usage],
  );
}

export async function encrypt(data, password) {
  const salt = crypto.getRandomValues(new Uint8Array(SALT_SIZE));
  const nonce = crypto.getRandomValues(new Uint8Array(NONCE_SIZE));
  const key = await deriveKey(password, salt, 'encrypt');
  const ciphertext = new Uint8Array(
    await crypto.subtle.encrypt({ name: 'AES-GCM', iv: nonce }, key, data),
  );
  const blob = new Uint8Array(SALT_SIZE + NONCE_SIZE + ciphertext.length);
  blob.set(salt);
  blob.set(nonce, SALT_SIZE);
  blob.set(ciphertext, SALT_SIZE + NONCE_SIZE);
  return blob;
}

export async function decrypt(blob, password) {
  if (blob.length < SALT_SIZE + NONCE_SIZE + 16) {
    throw new DecryptionError('encrypted blob is too short to be valid');
  }
  const salt = blob.slice(0, SALT_SIZE);
  const nonce = blob.slice(SALT_SIZE, SALT_SIZE + NONCE_SIZE);
  const ciphertext = blob.slice(SALT_SIZE + NONCE_SIZE);
  const key = await deriveKey(password, salt, 'decrypt');
  try {
    return new Uint8Array(
      await crypto.subtle.decrypt({ name: 'AES-GCM', iv: nonce }, key, ciphertext),
    );
  } catch {
    throw new DecryptionError('decryption failed: wrong password or corrupted data');
  }
}
