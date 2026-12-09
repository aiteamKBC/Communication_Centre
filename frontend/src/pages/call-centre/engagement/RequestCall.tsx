import { useEffect, useMemo, useState } from 'react';
import type { ChangeEvent, FormEvent } from 'react';
import { api, post } from '../api';
import Dialog from './Dialog';
import { fileText, importedLearners } from './csvLearners';

type Learner = { email: string; name: string; phone: string; programme: string; coach: string; organisation: string };
type Specialist = { id: number; display_name: string };
type Props = { open: boolean; csrf: string; today: string; agents: Specialist[]; onClose: () => void; onCreated: (message: string) => void };
type Result = { created: number; already: number; given: Record<string, number> };
type MatchRow = { name: string; email: string; match: { email: string; name: string; phone: string } | null; how: string; problem: string };

const SHOWN = 200;
const LIMIT = 300;

/** "Extra calls by manager": add a call for each learner of a list from the merged LMS + Aptem directory, for the
 * learner's own specialist (or the shared queue), one specialist, or spread at random across the specialists. */
export default function RequestCall({ open, csrf, today, agents, onClose, onCreated }: Props) {
  const [learners, setLearners] = useState<Learner[] | null>(null);
  const [loadError, setLoadError] = useState('');
  const [search, setSearch] = useState('');
  const [chosen, setChosen] = useState<string[]>([]);
  const [assign, setAssign] = useState('shared');
  const [phone, setPhone] = useState('');
  const [due, setDue] = useState(today);
  const [title, setTitle] = useState('');
  const [purpose, setPurpose] = useState('');
  const [formUrl, setFormUrl] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [requestKey, setRequestKey] = useState(() => crypto.randomUUID());
  const [chosenOnly, setChosenOnly] = useState(false);
  const [imported, setImported] = useState<{ file: string; rows: MatchRow[] } | null>(null);
  const [importing, setImporting] = useState(false);

  useEffect(() => {
    if (!open || learners) return;
    api<{ learners: Learner[] }>('learners/')
      .then(data => setLearners(data.learners))
      .catch(reason => setLoadError(reason instanceof Error ? reason.message : 'The learner list could not be loaded.'));
  }, [open, learners]);

  const byEmail = useMemo(() => new Map((learners || []).map(l => [l.email, l])), [learners]);
  const matching = useMemo(() => {
    const query = search.trim().toLowerCase();
    const only = new Set(chosen);
    return (learners || []).filter(l => (!chosenOnly || only.has(l.email))
      && (!query || [l.name, l.email, l.programme, l.coach, l.organisation].join(' ').toLowerCase().includes(query)));
  }, [learners, search, chosenOnly, chosen]);
  const shown = matching.slice(0, SHOWN);
  const picked = new Set(chosen);
  const allShownPicked = shown.length > 0 && shown.every(l => picked.has(l.email));
  const single = chosen.length === 1 ? byEmail.get(chosen[0]) : undefined;
  const noNumber = chosen.filter(email => !byEmail.get(email)?.phone).length;

  function toggle(email: string, on: boolean) {
    setChosen(current => on ? [...current, email] : current.filter(item => item !== email));
    setPhone('');
  }

  function toggleShown(on: boolean) {
    const emails = new Set(shown.map(l => l.email));
    setChosen(current => on ? [...current, ...shown.map(l => l.email).filter(email => !current.includes(email))]
      : current.filter(email => !emails.has(email)));
    setPhone('');
  }

  /** Match the file's learners on the server (it knows every learner's second email) and add the matches to the list. */
  async function importFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    setImporting(true);
    setError('');
    try {
      const rows = importedLearners(await fileText(file));
      if (!rows.length) throw new Error('The file has no learners in it.');
      const result = await post<{ rows: MatchRow[] }>('requests/match/', csrf, { rows });
      const found = result.rows.flatMap(row => row.match ? [row.match.email] : []);
      setChosen(current => [...current, ...found.filter((email, index) => !current.includes(email) && found.indexOf(email) === index)]);
      setPhone('');
      setImported({ file: file.name, rows: result.rows });
      if (found.length) setChosenOnly(true);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The file could not be imported.');
    } finally {
      setImporting(false);
    }
  }

  function close() {
    setError('');
    onClose();
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      const result = await post<Result>('requests/', csrf, {
        request_key: requestKey, learner_emails: chosen, phone: single ? phone : '', due_date: due, title, purpose, form_url: formUrl.trim(),
        assign: assign === 'shared' || assign === 'random' ? assign : Number(assign),
      });
      const given = Object.entries(result.given).map(([who, count]) => `${who} ${count}`).join(', ');
      onCreated(result.created
        ? `${result.created} ${result.created === 1 ? 'call' : 'calls'} added to Extra Calls by Manager (${given}).`
          + (result.already ? ` ${result.already} already added.` : '')
        : 'These calls were already added.');
      setRequestKey(crypto.randomUUID());
      setChosen([]);
      setPhone('');
      setTitle('');
      setPurpose('');
      setFormUrl('');
      setSearch('');
      setImported(null);
      setChosenOnly(false);
      onClose();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The calls could not be added.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open={open} onClose={close}>
      <h2>Extra calls by manager</h2>
      {error && <p className="ec-modal-error danger" role="alert">{error}</p>}
      {loadError && <p className="ec-modal-error danger" role="alert">{loadError}</p>}
      <form id="ec-task" className="ec-form" onSubmit={submit}>
        <div className="wide ec-buttons">
          <label className="ec-button">
            {importing ? 'Matching…' : 'Import learners (Excel or CSV)'}
            <input type="file" accept=".csv,.xlsx,.xls,.xlsm,.ods,text/csv" className="ed-sr-only" disabled={importing || !learners} onChange={importFile} />
          </label>
          <span className="ec-muted">A Name column and an Email column (in Excel, on the first sheet). Learners are matched by email, or by name when the email is not found.</span>
        </div>
        {imported && <ImportReport file={imported.file} rows={imported.rows} onDismiss={() => setImported(null)} />}
        <label className="wide">Find learners
          <input type="search" value={search} placeholder="Name, email, programme, coach or employer" onChange={event => setSearch(event.target.value)} />
        </label>
        <div className="wide">
          <div className="ec-allocation-toolbar">
            <label><input type="checkbox" checked={allShownPicked} disabled={!shown.length} onChange={event => toggleShown(event.target.checked)} /> Choose all shown</label>
            <span className="ec-muted">
              {learners ? `${matching.length} found${matching.length > SHOWN ? `, first ${SHOWN} shown` : ''}` : 'Loading learners…'}
              {' · '}<strong>{chosen.length} chosen</strong>
            </span>
            <label><input type="checkbox" checked={chosenOnly} onChange={event => setChosenOnly(event.target.checked)} /> Show chosen only</label>
            {chosen.length > 0 && <button type="button" onClick={() => { setChosen([]); setPhone(''); setChosenOnly(false); }}>Clear</button>}
          </div>
          <div className="ec-table-wrap ec-allocation-roster" style={{ maxHeight: 280 }}>
            <table>
              <thead><tr><th scope="col"><span className="ed-sr-only">Chosen</span></th><th scope="col">Learner</th><th scope="col">Programme</th><th scope="col">Coach</th><th scope="col">Phone</th></tr></thead>
              <tbody>
                {shown.map(l => (
                  <tr key={l.email}>
                    <td><input type="checkbox" aria-label={`Choose ${l.name || l.email}`} checked={picked.has(l.email)} onChange={event => toggle(l.email, event.target.checked)} /></td>
                    <td>{l.name || l.email}<small>{l.email}</small></td>
                    <td>{l.programme || 'Not recorded'}</td>
                    <td>{l.coach || 'Not recorded'}</td>
                    <td>{l.phone || <span className="ec-tag red">No number</span>}</td>
                  </tr>
                ))}
                {learners && !shown.length && <tr><td colSpan={5} className="ec-muted">No learner matches the search.</td></tr>}
              </tbody>
            </table>
          </div>
          {chosen.length > LIMIT && <p className="danger">Choose at most {LIMIT} learners at a time.</p>}
          {noNumber > 0 && !single && <p className="danger">{noNumber} chosen {noNumber === 1 ? 'learner has' : 'learners have'} no phone number. Remove them from the list.</p>}
        </div>
        <label>Who makes the calls
          <select name="assign" value={assign} onChange={event => setAssign(event.target.value)}>
            <option value="shared">Each learner’s own specialist (or the shared queue)</option>
            <option value="random">Random, shared evenly between specialists</option>
            <optgroup label="One specialist">
              {agents.map(agent => <option key={agent.id} value={agent.id}>{agent.display_name}</option>)}
            </optgroup>
          </select>
        </label>
        <label>Due date
          <input name="due_date" type="date" required min={today} value={due} onChange={event => setDue(event.target.value)} />
        </label>
        {single && (
          <label className="wide">Phone to call {single.name ? `${single.name} on` : ''}
            <input name="phone" type="tel" placeholder={single.phone || '+44…'} maxLength={40} value={phone} onChange={event => setPhone(event.target.value)} />
          </label>
        )}
        <label className="wide">Call title
          <input name="title" required minLength={3} maxLength={180} placeholder="A supportive check-in" value={title} onChange={event => setTitle(event.target.value)} />
        </label>
        <label className="wide">Purpose and suggested approach
          <textarea name="purpose" required minLength={10} maxLength={4000} placeholder="Explain the context, what to ask and the intended outcome." value={purpose} onChange={event => setPurpose(event.target.value)} />
        </label>
        <label className="wide">Form link (optional)
          <input name="form_url" type="url" pattern="https://.*" maxLength={1000} placeholder="https://forms.zohopublic.eu/…" value={formUrl} onChange={event => setFormUrl(event.target.value)} />
          <small className="ec-muted">Each call shows an Open form button. The specialist fills it in on the call and ticks it as saved to close the call.</small>
        </label>
        <p className="wide ec-muted">
          {assign === 'shared' ? 'Each call joins Extra Calls by Manager on the desk of the specialist who looks after the learner, or the shared queue.'
            : assign === 'random' ? 'Each call goes to one specialist picked at random, evenly shared. Specialists marked absent and employer specialists are left out.'
              : 'Every call goes to this specialist only, whoever looks after the learner.'}
          {' '}A call closes when it is resolved.
        </p>
        <button className="primary" type="submit" disabled={busy || !chosen.length || chosen.length > LIMIT}>
          {busy ? 'Adding…' : !chosen.length ? 'Add calls' : `Add ${chosen.length} ${chosen.length === 1 ? 'call' : 'calls'}`}
        </button>
      </form>
    </Dialog>
  );
}

/** What the import found: how many learners it matched, the ones matched by name only (to check), and those it could not. */
function ImportReport({ file, rows, onDismiss }: { file: string; rows: MatchRow[]; onDismiss: () => void }) {
  const matched = rows.filter(row => row.match);
  const byName = matched.filter(row => row.how === 'name');
  const missed = rows.filter(row => !row.match);
  const noNumber = matched.filter(row => !row.match?.phone);
  return (
    <div className={`wide ec-alert${missed.length ? '' : ' ec-success'}`} role="status">
      <p><strong>{file}:</strong> {matched.length} of {rows.length} matched and added to the list.
        {noNumber.length > 0 && ` ${noNumber.length} of them ${noNumber.length === 1 ? 'has' : 'have'} no phone number.`}</p>
      {byName.length > 0 && (
        <details>
          <summary>{byName.length} matched by name only: check them</summary>
          <ul>{byName.map((row, index) => <li key={index}>{row.name}{row.email ? ` (${row.email})` : ''} → {row.match?.name}, {row.match?.email}</li>)}</ul>
        </details>
      )}
      {missed.length > 0 && (
        <details open>
          <summary>{missed.length} not matched</summary>
          <ul>{missed.map((row, index) => <li key={index}>{row.name || 'No name'}{row.email ? ` (${row.email})` : ''}: {row.problem}</li>)}</ul>
        </details>
      )}
      <button type="button" onClick={onDismiss}>Dismiss</button>
    </div>
  );
}
