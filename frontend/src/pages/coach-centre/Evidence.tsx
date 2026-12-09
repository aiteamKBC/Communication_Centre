import { Paperclip } from 'lucide-react';
import { useId, useRef, useState } from 'react';
import { evidenceUrl } from './desk';
import type { EvidenceFile } from './types';

/** What the server keeps (callcentre/coach_evidence.py): these types, up to 10 MB. */
const TYPES = ['pdf', 'png', 'jpg', 'jpeg', 'gif', 'webp', 'heic', 'doc', 'docx', 'xls', 'xlsx', 'txt', 'csv', 'eml', 'msg'];
const MAX_BYTES = 10 * 1024 * 1024;
const ACCEPT = TYPES.map(type => `.${type}`).join(',');

const fileSize = (bytes: number) =>
  bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`;

function problem(file: File) {
  const type = file.name.includes('.') ? file.name.split('.').pop()!.toLowerCase() : '';
  if (!TYPES.includes(type)) return 'Choose a PDF, image, Word, Excel, CSV, text or email file.';
  if (file.size > MAX_BYTES) return 'Choose a file of 10 MB or smaller.';
  if (!file.size) return 'This file is empty.';
  return '';
}

/** An optional file attached to an action on the desk as its evidence; nothing while files cannot be kept (``on``). */
export function EvidencePicker({ on, file, onChange }: { on: boolean; file: File | null; onChange: (file: File | null) => void }) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [error, setError] = useState('');
  if (!on) return null;

  function choose(chosen: File | undefined) {
    const wrong = chosen ? problem(chosen) : '';
    setError(wrong);
    onChange(chosen && !wrong ? chosen : null);
    if (wrong && input.current) input.current.value = '';
  }

  function clear() {
    setError('');
    onChange(null);
    if (input.current) input.current.value = '';
  }

  return (
    <div className="cc-evidence-pick">
      <label htmlFor={id}>Evidence (optional)</label>
      {file ? (
        <div className="cc-evidence-chosen">
          <span><Paperclip size={16} aria-hidden="true" style={{ verticalAlign: 'middle' }} /> {file.name} <span className="ec-muted">· {fileSize(file.size)}</span></span>
          <button type="button" className="ed-sheet-link" onClick={clear}>Remove</button>
        </div>
      ) : (
        <input id={id} ref={input} type="file" accept={ACCEPT} onChange={event => choose(event.target.files?.[0])} />
      )}
      <small className={error ? 'cc-evidence-error' : 'ec-muted'} role={error ? 'alert' : undefined}>
        {error || 'One file: PDF, image, Word, Excel, CSV, text or email (.eml, .msg), up to 10 MB.'}
      </small>
    </div>
  );
}

/** A file attached on a desk, as a download link; ``director`` when a director is looking. */
export function EvidenceLink({ director, file, label = 'Evidence' }: { director: boolean; file?: EvidenceFile | null; label?: string }) {
  if (!file) return null;
  return (
    <a className="cc-evidence-link" href={evidenceUrl(director, file.id)} download={file.name} title={`${label}: ${file.name}`}>
      <Paperclip size={16} aria-hidden="true" style={{ verticalAlign: 'middle' }} /> {file.name} <span className="ec-muted">({fileSize(file.size)})</span>
    </a>
  );
}
