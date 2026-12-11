import { useCallback, useEffect, useMemo, useState } from 'react';
import { api, post } from '../api';
import Dialog from './Dialog';
import { human, longDate, when } from './model';

type List = {
  key: string; title: string; purpose: string; requested_by: string; created_at: string; due_at: string; form_url: string;
  given_to: string[]; total: number; open: number; done: number; ended: number; called: number;
};
type Result = { kind: string; outcome: string; option: string; note: string; at: string; by: string };
type Row = {
  id: number; learner_name: string; learner_email: string; learner_phone: string; programme: string; coach: string;
  given_to: string; assigned: boolean; state: 'open' | 'done' | 'ended'; status: string; next_followup_at: string | null;
  claimed_by: string; calls: number; last: Result | null; form_saved: boolean; resolved_at: string | null; resolved_by: string;
  ended: { by: string; at: string; note: string } | null;
};
type Props = { csrf: string; onOpenCase: (id: number) => void; onChanged: () => void; notify: (message: string, error?: boolean) => void };

const STATE: Record<Row['state'], [string, string]> = { open: ['Open', 'amber'], done: ['Done', 'green'], ended: ['Ended', ''] };
const OUTCOMES: Record<string, string> = {
  resolve: 'Resolved', reached: 'Reached', no_answer: 'No answer', callback: 'Call back', wrong_number: 'Wrong number',
  refused: 'Refused', not_discussed: 'Not discussed',
};
const outcomeLabel = (result: Result) => OUTCOMES[result.outcome] || human(result.outcome);

/** Director page: each list of extra calls sent with Request a call, with how far its calls have got and what each
 * learner's last call recorded. Ending a list closes its open calls, so they leave the specialists' Extra Calls. */
export default function ExtraCalls({ csrf, onOpenCase, onChanged, notify }: Props) {
  const [lists, setLists] = useState<List[] | null>(null);
  const [error, setError] = useState('');
  const [key, setKey] = useState('');
  const [rows, setRows] = useState<Row[] | null>(null);
  const [filter, setFilter] = useState('');
  const [ending, setEnding] = useState<List | null>(null);
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    api<{ lists: List[] }>('requests/lists/')
      .then(result => { setLists(result.lists); setError(''); })
      .catch(failure => setError(failure instanceof Error ? failure.message : 'The extra calls could not load.'));
  }, []);
  useEffect(load, [load]);

  const loadRows = useCallback((which: string) => {
    setRows(null);
    api<{ cases: Row[] }>(`requests/lists/?key=${encodeURIComponent(which)}`)
      .then(result => { setRows(result.cases); setError(''); })
      .catch(failure => setError(failure instanceof Error ? failure.message : 'The list could not load.'));
  }, []);
  useEffect(() => { if (key) loadRows(key); }, [key, loadRows]);

  const chosen = lists?.find(list => list.key === key) || null;
  const shown = useMemo(() => (rows || []).filter(row => !filter || row.state === filter
    || (filter === 'not_called' && row.state === 'open' && !row.calls)), [rows, filter]);

  async function end() {
    if (!ending) return;
    setBusy(true);
    try {
      const result = await post<{ ended: number }>('requests/lists/', csrf, { action: 'end', key: ending.key, note: note.trim() });
      notify(result.ended
        ? `“${ending.title}” ended: ${result.ended} open ${result.ended === 1 ? 'call was' : 'calls were'} taken off the specialists’ desks.`
        : `“${ending.title}” had no open calls left.`);
      setEnding(null);
      setNote('');
      load();
      if (key === ending.key) loadRows(key);
      onChanged();
    } catch (failure) {
      notify(failure instanceof Error ? failure.message : 'The list could not be ended.', true);
    } finally {
      setBusy(false);
    }
  }

  const refresh = () => { load(); if (key) loadRows(key); };

  return (
    <section className="ec-card" aria-label="Extra calls">
      <div className="ec-head">
        <div>
          <h2>{chosen ? chosen.title : 'Extra calls by manager'}</h2>
          <p className="ec-muted">{chosen
            ? `Sent by ${chosen.requested_by} on ${when(chosen.created_at)}, due ${longDate(chosen.due_at)}. Given to ${chosen.given_to.join(', ')}.`
            : 'Each list of learners sent with Request a call, and how its calls are going. Open a list to see every learner’s result; end it to take its open calls off the specialists’ desks.'}</p>
          {chosen && <p>{chosen.purpose}</p>}
          {chosen?.form_url && <p className="ec-muted">Form: <a href={chosen.form_url} target="_blank" rel="noreferrer">{chosen.form_url}</a></p>}
        </div>
        <div className="ec-buttons">
          {chosen && <button type="button" onClick={() => { setKey(''); setRows(null); setFilter(''); }}>← All lists</button>}
          {chosen && chosen.open > 0 && <button type="button" className="danger" onClick={() => setEnding(chosen)}>End this list</button>}
          <button type="button" onClick={refresh}>Refresh</button>
        </div>
      </div>
      {error && <p className="ec-alert" role="alert">{error}</p>}
      {!lists && !error && <p role="status">Loading extra calls…</p>}

      {lists && !chosen && (
        <div className="ec-table-wrap">
          <table>
            <thead><tr><th>List</th><th>Sent</th><th>Given to</th><th>Learners</th><th>Called</th><th>Done</th><th>Open</th><th>Ended</th><th /></tr></thead>
            <tbody>
              {lists.map(list => (
                <tr key={list.key}>
                  <td><strong>{list.title}</strong><small>Due {longDate(list.due_at)}{list.form_url ? ' · with a form' : ''}</small></td>
                  <td>{when(list.created_at)}<small>{list.requested_by}</small></td>
                  <td>{list.given_to.join(', ')}</td>
                  <td>{list.total}</td>
                  <td>{list.called}</td>
                  <td>{list.done}</td>
                  <td>{list.open ? <span className="ec-tag amber">{list.open}</span> : 0}</td>
                  <td>{list.ended || ''}</td>
                  <td>
                    <div className="ec-buttons">
                      <button type="button" onClick={() => setKey(list.key)}>Results</button>
                      {list.open > 0 && <button type="button" className="danger" onClick={() => setEnding(list)}>End</button>}
                    </div>
                  </td>
                </tr>
              ))}
              {!lists.length && <tr><td colSpan={9}>No extra calls have been requested yet.</td></tr>}
            </tbody>
          </table>
        </div>
      )}

      {chosen && (
        <>
          <div className="ed-log-totals">
            <article><span>Learners</span><strong>{chosen.total}</strong><small>On the list</small></article>
            <article><span>Called</span><strong>{chosen.called}</strong><small>At least one call recorded</small></article>
            <article><span>Done</span><strong>{chosen.done}</strong><small>Resolved</small></article>
            <article><span>Open</span><strong>{chosen.open}</strong><small>Still on a desk</small></article>
            {chosen.ended > 0 && <article><span>Ended</span><strong>{chosen.ended}</strong><small>Taken off by ending the list</small></article>}
          </div>
          <div className="ec-tools">
            <label>Show
              <select value={filter} onChange={event => setFilter(event.target.value)}>
                <option value="">Everyone</option><option value="open">Open</option><option value="not_called">Open, not called yet</option>
                <option value="done">Done</option><option value="ended">Ended</option>
              </select>
            </label>
          </div>
          {!rows && !error && <p role="status">Loading the list…</p>}
          {rows && (
            <div className="ec-table-wrap">
              <table>
                <thead><tr><th>Learner</th><th>Given to</th><th>Where it stands</th><th>Calls</th><th>Last result</th><th /></tr></thead>
                <tbody>
                  {shown.map(row => (
                    <tr key={row.id}>
                      <td>{row.learner_name || row.learner_email}<small>{row.learner_email}{row.learner_phone ? ` · ${row.learner_phone}` : ''}</small></td>
                      <td>{row.given_to}{row.claimed_by && <small>On a call with {row.claimed_by}</small>}</td>
                      <td>
                        <span className={`ec-tag ${STATE[row.state][1]}`}>{STATE[row.state][0]}</span>
                        {row.state === 'open' && row.next_followup_at && <small>Next try {when(row.next_followup_at)}</small>}
                        {row.state === 'done' && <small>{row.resolved_by ? `By ${row.resolved_by}, ` : ''}{when(row.resolved_at)}</small>}
                        {row.ended && <small>By {row.ended.by}, {when(row.ended.at)}</small>}
                        {chosen.form_url && row.form_saved && <small>Form saved</small>}
                      </td>
                      <td>{row.calls}</td>
                      <td>{row.last
                        ? <><strong>{outcomeLabel(row.last)}</strong>{row.last.option && row.last.option !== 'other' ? ` · ${human(row.last.option)}` : ''}
                          <small>{row.last.by}, {when(row.last.at)}</small>{row.last.note && <small>{row.last.note}</small>}</>
                        : <span className="ec-muted">Not called yet</span>}</td>
                      <td><button type="button" onClick={() => onOpenCase(row.id)}>Open case</button></td>
                    </tr>
                  ))}
                  {!shown.length && <tr><td colSpan={6}>No learner here.</td></tr>}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      <Dialog open={!!ending} onClose={() => { if (!busy) { setEnding(null); setNote(''); } }} title="End list">
        {ending && (
          <>
            <h2>End “{ending.title}”?</h2>
            <p>{ending.open} open {ending.open === 1 ? 'call' : 'calls'} will be closed and taken off the specialists’ Extra Calls by
              Manager. Calls already done keep their result, and every case keeps its history.</p>
            <label className="ec-form">Reason (optional)
              <textarea maxLength={1000} value={note} placeholder="The campaign is over." onChange={event => setNote(event.target.value)} />
            </label>
            <div className="ec-buttons">
              <button type="button" className="danger" disabled={busy} onClick={end}>{busy ? 'Ending…' : `End and remove ${ending.open}`}</button>
              <button type="button" disabled={busy} onClick={() => { setEnding(null); setNote(''); }}>Cancel</button>
            </div>
          </>
        )}
      </Dialog>
    </section>
  );
}
