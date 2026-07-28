# NakedMoleRat OPSEC Guide

How to actually deploy paper backups so they survive decades, disasters, and
death — without creating a single point of failure or a single point of theft.

> This is operational guidance, not legal advice. For anything
> estate-related, have your attorney confirm the legal side.

## The core rule: three artifacts, never two in one place

Every NakedMoleRat backup produces three things that are useless alone:

| Artifact | What it is | Compromise alone gets an attacker... |
|----------|-----------|--------------------------------------|
| The **paper** | printed ciphertext | nothing (AES-256-GCM) |
| The **password** | decrypts the data | nothing without paper + seed |
| The **seed** | unscrambles the Base58 dictionary | nothing without paper + password |

**Never store any two of them in the same physical location, envelope, or
account.** Whoever holds the paper must not hold either secret. The password
and seed should travel separate paths to the people who will need them.

The seed is deliberately a second, weaker secret: it costs an attacker real
work but is safe to treat as "semi-secret" — the password carries the real
cryptographic weight. Pick a password you would trust against an offline
attacker (five-plus random words); pick a seed that's easy to relay over a
phone call.

---

## Use case 1: Estate continuity ("the lawyer letter")

**Goal:** when you die or are incapacitated, your executor can reach your
accounts, wallets, and instructions — but a burgled safe deposit box, a
snooping bank employee, or a compromised law-office filing cabinet reveals
nothing.

**Important framing:** do NOT encrypt the will itself. A will must be
readable to be probated, and your attorney keeps the signed original anyway.
What you protect is the **annex** — the sensitive companion document the
will refers to:

- inventory of accounts, wallets, and where they live
- wallet seed phrases / private keys
- password-manager master password and 2FA recovery codes
- instructions ("the Trezor is in the fireproof box in the garage")

### Steps

1. **Write the annex** as a plain text file. Keep it under a few KB — one
   printed page of ciphertext holds ~1 KB, and shorter recovers faster.

   ```bash
   nano annex.txt
   ```

2. **Encode it.** Omit `-p` so the password never enters shell history:

   ```bash
   nakedmolerat encode -i annex.txt -o annex-paper.txt -s "kitchen-table-1987"
   ```

3. **Print `annex-paper.txt`** — monospaced font, 12pt+, laser printer if
   possible. Print two copies. See "Print hygiene" below.

4. **Verify before you archive.** Photograph one printed copy with your
   phone and prove the round trip works:

   ```bash
   nakedmolerat scan -i photo.jpg -o check.txt -s "kitchen-table-1987"
   diff annex.txt check.txt
   ```

   A backup you haven't test-restored is a hope, not a backup.

5. **Distribute the three artifacts on three paths:**
   - **Paper copy 1** → your safe deposit box.
   - **Paper copy 2** → your attorney's file, attached to the will, with a
     one-page cover sheet (below).
   - **Password** → sealed envelope held by your executor (or split it:
     half to executor, half to a sibling — forcing two people to cooperate).
   - **Seed** → a different channel entirely: written into the will itself,
     or held by the attorney separately from the paper, or left with your
     spouse. The seed may sit with people you trust with "semi-secret"
     material; the password may not sit with the paper, ever.

6. **The cover sheet** stored with each paper copy should say, in plain
   English: what this document is, that it is worthless without two secrets
   held by [executor] and [attorney/spouse], and how to decode it — the
   GitHub URL, the exact command, and the note that any competent developer
   can run it. Your executor in 2046 will not remember what "NakedMoleRat"
   is. The paper's own `#` header already carries the command syntax.

7. **Refresh annually.** Accounts change. Re-encode, reprint, replace both
   copies, and shred the old ones. Put it on the same calendar reminder as
   your smoke-detector batteries.

8. **Run a recovery drill once.** Hand your executor the sealed envelope
   and a photocopy, and have them actually recover the file with you in the
   room. Every failed drill you run while alive is a disaster avoided later.

---

## Use case 2: Cold-storage wallet seed

**Goal:** a hardware-wallet recovery phrase that survives house fire and
burglary, where a thief who finds the paper gets nothing (unlike a raw
BIP-39 phrase written on the manufacturer's card, which is
game-over-on-sight).

1. Put the phrase in a file **on an offline machine** if the value at stake
   justifies it: `echo "abandon ability able ..." > seed.txt`
2. Encode with a strong password and a memorable seed. Print **three**
   copies: home fireproof box, safe deposit box, trusted family member.
   Because the ciphertext is worthless alone, wide distribution of the
   *paper* is safe — that's the whole point.
3. The password and dictionary seed live in your head and one sealed
   envelope (see use case 1's split pattern for inheritance).
4. `shred -u seed.txt` (or `rm -P` on macOS) when done; empty the trash;
   remember the file also existed in any cloud-synced folder you used.
5. Re-verify each copy yearly with `nakedmolerat scan` — ink fades, paper
   yellows, and Reed-Solomon capacity you've silently lost to degradation
   is capacity you don't have during a real recovery.

## Use case 3: Password-manager emergency kit

**Goal:** the master password + 2FA recovery codes that unlock everything
else, stored outside any digital system.

Same pipeline, one twist: this is the backup you may need **while alive and
locked out** — phone dead, laptop stolen, traveling. Keep one printed copy
somewhere you can reach without any credentials (family member's house
beats safe deposit box — banks have opening hours and require ID you may
have just lost). The password for this backup must be one you can genuinely
remember cold, because by definition you've lost access to everything that
could store it.

---

## Print hygiene

- **Monospaced font, 12pt+, no justification** — proportional fonts smear
  characters together and burn your error-correction budget before the
  paper even ages.
- **Avoid workplace and copy-shop printers.** Enterprise printers spool
  jobs to internal disks and often archive them. Home laser printer is the
  sweet spot. (The content is ciphertext, so even this is
  defense-in-depth, not a hard requirement — that's why encryption is
  layer 1.)
- **Laser over inkjet** (inkjet runs when wet), plain paper over glossy,
  and a sleeve or lamination for anything expected to live 10+ years.
- **Shred drafts and misprints.** Also delete the intermediate
  `*-paper.txt` file — paper was the destination, not the disk.

## What this does NOT protect against

- **A weak password.** Everything rests on it. Length beats cleverness.
- **Forgetting both secrets.** There is no recovery. The three-artifact
  split exists precisely so the secrets can live with *people*, not just
  in your head.
- **Coercion, keyloggers at encode time, or a compromised machine.** Encode
  on a machine you trust.
- **Format drift.** Keep the cover sheet's decode instructions current with
  the repo. v0.2 changed the encoding (alphabet rotation); anything printed
  with v0.1 must be reprinted. Tag which version printed each page —
  future-you will thank you.
