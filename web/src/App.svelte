<script>
  import { encodeToPaper, decodeFromPaper } from './lib/pipeline.js';

  let mode = $state('encode');
  let inputData = $state('');
  let password = $state('');
  let seed = $state('TerminalVelocity2026');
  let outputResult = $state('');
  let statusMsg = $state('');
  let errorMsg = $state('');
  let busy = $state(false);

  const toHex = (bytes) =>
    [...bytes].map((b) => b.toString(16).padStart(2, '0')).join('');

  async function handleProcess() {
    errorMsg = '';
    statusMsg = '';
    outputResult = '';
    busy = true;
    try {
      if (!password) throw new Error('a password is required');
      if (!seed) throw new Error('a seed is required');
      if (mode === 'encode') {
        const bytes = new TextEncoder().encode(inputData);
        if (bytes.length === 0) throw new Error('nothing to encode');
        outputResult = await encodeToPaper(bytes, password, seed);
        const dataLines = outputResult
          .split('\n')
          .filter((l) => l && !l.startsWith('#')).length;
        statusMsg = `Encoded ${bytes.length} bytes into ${dataLines} printable lines. Print in a monospaced font.`;
      } else {
        const { bytes, erasureCount } = await decodeFromPaper(inputData, password, seed);
        try {
          outputResult = new TextDecoder('utf-8', { fatal: true }).decode(bytes);
          statusMsg = `Recovered ${bytes.length} bytes.`;
        } catch {
          outputResult = toHex(bytes);
          statusMsg = `Recovered ${bytes.length} bytes of binary data (shown as hex).`;
        }
        if (erasureCount > 0) {
          statusMsg += ` Reed-Solomon repaired ${erasureCount} unreadable byte(s).`;
        }
      }
    } catch (err) {
      errorMsg = err.message;
    } finally {
      busy = false;
    }
  }
</script>

<main>
  <h1>🐀 NakedMoleRat Web</h1>
  <p class="tagline">
    Client-side resilient paper-backup encoder/decoder. Everything — AES-256-GCM,
    Reed-Solomon, seeded Base58 — runs in your browser. Nothing leaves this page.
  </p>

  <div class="mode-switch" role="tablist">
    <button
      role="tab"
      aria-selected={mode === 'encode'}
      class:active={mode === 'encode'}
      onclick={() => (mode = 'encode')}>Encode to Paper Format</button>
    <button
      role="tab"
      aria-selected={mode === 'decode'}
      class:active={mode === 'decode'}
      onclick={() => (mode = 'decode')}>Decode from Text/OCR</button>
  </div>

  <div class="form">
    <label>
      <span>{mode === 'encode' ? 'Secret data:' : 'Scanned/pasted backup text:'}</span>
      <textarea
        bind:value={inputData}
        rows="8"
        spellcheck="false"
        placeholder={mode === 'encode'
          ? 'Enter secret text or key...'
          : 'Paste the OCR text here, header lines and all...'}></textarea>
    </label>

    <div class="row">
      <label>
        <span>Password:</span>
        <input type="password" bind:value={password} autocomplete="off" />
      </label>
      <label>
        <span>Seed:</span>
        <input type="text" bind:value={seed} autocomplete="off" spellcheck="false" />
      </label>
    </div>

    <button class="go" onclick={handleProcess} disabled={busy}>
      {#if busy}Working...{:else}{mode === 'encode' ? 'Generate Backup Block' : 'Recover Original Data'}{/if}
    </button>
  </div>

  {#if errorMsg}
    <div class="error"><strong>Error:</strong> {errorMsg}</div>
  {/if}

  {#if outputResult}
    <div class="result">
      <h2>Result</h2>
      {#if statusMsg}<p class="status">{statusMsg}</p>{/if}
      <textarea readonly value={outputResult} rows="12" spellcheck="false"></textarea>
    </div>
  {/if}

  <p class="hint">
    Tip: after encoding, try deleting a whole line or mangling a few characters,
    then decode it back — Reed-Solomon will repair the damage.
  </p>
</main>

<style>
  :global(body) {
    margin: 0;
    background: #f6f5f1;
    color: #1c1c1c;
  }
  main {
    max-width: 44rem;
    margin: 0 auto;
    padding: 2rem 1.25rem 4rem;
    font-family: ui-monospace, 'SF Mono', Menlo, Consolas, monospace;
  }
  h1 {
    font-size: 1.5rem;
    margin: 0 0 0.25rem;
  }
  .tagline {
    font-size: 0.85rem;
    opacity: 0.75;
    margin: 0 0 1.5rem;
    line-height: 1.5;
  }
  .mode-switch {
    display: flex;
    gap: 0.75rem;
    margin-bottom: 1rem;
  }
  .mode-switch button {
    padding: 0.5rem 1rem;
    border: 1.5px solid #1c1c1c;
    background: transparent;
    font: inherit;
    cursor: pointer;
  }
  .mode-switch button.active {
    background: #1c1c1c;
    color: #f6f5f1;
  }
  .form {
    display: flex;
    flex-direction: column;
    gap: 1rem;
  }
  label {
    display: flex;
    flex-direction: column;
    gap: 0.3rem;
    font-size: 0.85rem;
    flex: 1;
  }
  .row {
    display: flex;
    gap: 1rem;
    flex-wrap: wrap;
  }
  textarea,
  input {
    border: 1.5px solid #1c1c1c;
    background: #fff;
    padding: 0.6rem;
    font: inherit;
    font-size: 0.8rem;
    resize: vertical;
  }
  textarea {
    white-space: pre;
    overflow-x: auto;
  }
  .go {
    padding: 0.85rem;
    border: none;
    background: #1d4ed8;
    color: #fff;
    font: inherit;
    font-weight: 700;
    cursor: pointer;
  }
  .go:disabled {
    opacity: 0.6;
    cursor: wait;
  }
  .error {
    margin-top: 1.5rem;
    padding: 1rem;
    border: 1.5px solid #dc2626;
    background: #fef2f2;
    color: #b91c1c;
    font-size: 0.85rem;
  }
  .result {
    margin-top: 1.5rem;
  }
  .result h2 {
    font-size: 1rem;
    margin: 0 0 0.25rem;
  }
  .result textarea {
    width: 100%;
    box-sizing: border-box;
    background: #fbfaf7;
  }
  .status {
    font-size: 0.8rem;
    color: #166534;
    margin: 0 0 0.5rem;
  }
  .hint {
    margin-top: 2rem;
    font-size: 0.75rem;
    opacity: 0.6;
    line-height: 1.5;
  }
</style>
