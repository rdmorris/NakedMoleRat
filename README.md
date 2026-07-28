NakedMoleRat is a lightweight CLI utility designed to safely bridge the gap between digital secrets and physical paper. Standard text backups are vulnerable to optical lookalike errors (O vs 0), ink bleed, and physical degradation.

NakedMoleRat solves this using a strict three-layer pipeline:

Storage: Data is encrypted with AES-256-GCM (via PBKDF2).

Resilience: Ciphertext is wrapped in Reed-Solomon error-correcting codes to survive up to 15% physical paper degradation or scanner artifacts.

Transport: The payload is encoded using a deterministically shuffled, homoglyph-free Base58 alphabet (via HKDF) to ensure 100% OCR reliability while defeating automated visual surveillance.
