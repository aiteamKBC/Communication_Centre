import { useCallback, useEffect, useMemo, useState } from 'react';
import { api, post } from '../api';
import Dialog from './Dialog';
import ExtraCallsAnalysis, { LearnerCalls, LearnerReading } from './ExtraCallsAnalysis';
import type { Analysis, ListCall, Question } from './ExtraCallsAnalysis';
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
  /** Every call made for this learner on the list, with its recordings. */
  call_list: ListCall[];
};
type Props = {
  csrf: string; onOpenCase?: (id: number) => void; onChanged: () => void; notify: (message: string, error?: boolean) => void;
  /** A specialist's own Extra call report: only the lists and learners on their desk, nothing to end. */
  mine?: boolean;
  /** A director previewing a specialist's desk: that specialist's report. */
  agentId?: number;
};

const STATE: Record<Row['state'], [string, string]> = { open: ['Open', 'amber'], done: ['Done', 'green'], ended: ['Ended', ''] };
const OUTCOMES: Record<string, string> = {
  resolve: 'Resolved', reached: 'Reached', no_answer: 'No answer', callback: 'Call back', wrong_number: 'Wrong number',
  refused: 'Refused', not_discussed: 'Not discussed',
};
const outcomeLabel = (result: Result) => OUTCOMES[result.outcome] || human(result.outcome);

/** Director page: each list of extra calls sent with Request a call, with how far its calls have got and what each
 * learner's last call recorded. Ending a list closes its open calls, so they leave the specialists' Extra Calls. */
export default function ExtraCalls({ csrf, onOpenCase, onChanged, notify, mine = false, agentId }: Props) {
  const base = mine ? 'requests/mine/' : 'requests/lists/';
  const desk = mine && agentId ? `agent_id=${agentId}` : '';
  const [lists, setLists] = useState<List[] | null>(null);
  const [error, setError] = useState('');
  const [key, setKey] = useState('');
  const [rows, setRows] = useState<Row[] | null>(null);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [view, setView] = useState<'learners' | 'analysis'>('analysis');
  const [picked, setPicked] = useState<number | null>(null);
  const [search, setSearch] = useState('');
  const [asking, setAsking] = useState(false);
  const [filter, setFilter] = useState('');
  const [ending, setEnding] = useState<List | null>(null);
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    api<{ lists: List[] }>(desk ? `${base}?${desk}` : base)
      .then(result => { setLists(result.lists); setError(''); })
      .catch(failure => setError(failure instanceof Error ? failure.message : 'The extra calls could not load.'));
  }, [base, desk]);
  useEffect(load, [load]);

  const loadRows = useCallback((which: string) => {
    setRows(null);
    setAnalysis(null);
    api<{ cases: Row[]; analysis: Analysis }>(`${base}?key=${encodeURIComponent(which)}${desk ? `&${desk}` : ''}`)
      .then(result => { setRows(result.cases); setAnalysis(result.analysis); setError(''); })
      .catch(failure => setError(failure instanceof Error ? failure.message : 'The list could not load.'));
  }, [base, desk]);
  useEffect(() => { if (key) loadRows(key); }, [key, loadRows]);

  const chosen = lists?.find(list => list.key === key) || null;
  const shown = useMemo(() => {
    const words = search.trim().toLowerCase();
    return (rows || []).filter(row => (!filter || row.state === filter || (filter === 'not_called' && row.state === 'open' && !row.calls))
      && (!words || `${row.learner_name} ${row.learner_email} ${row.learner_phone}`.toLowerCase().includes(words)));
  }, [rows, filter, search]);
  const current = shown.find(row => row.id === picked) || shown[0] || null;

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

  async function analyse() {
    if (!key) return;
    setAsking(true);
    try {
      await post(desk ? `${base}?${desk}` : base, csrf, { action: 'analyse', key });
      notify('The AI analysis of this list starts within a minute. Refresh in a few minutes to see it.');
      loadRows(key);
    } catch (failure) {
      notify(failure instanceof Error ? failure.message : 'The analysis could not be asked for.', true);
    } finally {
      setAsking(false);
    }
  }

  const names = useMemo(() => Object.fromEntries((rows || []).map(row => [row.id, row.learner_name || row.learner_email])), [rows]);
  // A learner named in the analysis: open the Learners view on them.
  const show = (id: number) => {
    setFilter('');
    setSearch('');
    setView('learners');
    setPicked(id);
    window.setTimeout(() => document.getElementById(`xc-row-${id}`)?.scrollIntoView({ block: 'nearest' }), 50);
  };
  const close = () => { setKey(''); setRows(null); setAnalysis(null); setPicked(null); setFilter(''); setSearch(''); };
  const open = (which: string) => { setKey(which); setView('analysis'); setPicked(null); };
  const questions: Question[] = analysis?.form && 'questions' in analysis.form ? analysis.form.questions : [];

  return (
    <section className="ec-card xc-page" aria-label="Extra calls">
      <div className="ec-head">
        <div>
          <h2>{chosen ? chosen.title : mine ? 'Extra call report' : 'Extra calls by manager'}</h2>
          <p className="ec-muted">{chosen
            ? `Sent by ${chosen.requested_by} on ${when(chosen.created_at)}, due ${longDate(chosen.due_at)}. Given to ${chosen.given_to.join(', ')}.`
            : mine ? 'Each extra call task the director gave you: your learners on it, your calls with their recordings and transcripts, and the AI’s analysis of what learners said. Open a task and press Analyse now for a fresh analysis.'
              : 'Each list of learners sent with Request a call, and how its calls are going. Open a list to see every learner’s result; end it to take its open calls off the specialists’ desks.'}</p>
          {chosen && <p>{chosen.purpose}</p>}
          {chosen?.form_url && <p className="ec-muted">Form: <a href={chosen.form_url} target="_blank" rel="noreferrer">{chosen.form_url}</a></p>}
        </div>
        <div className="ec-buttons">
          {chosen && <button type="button" onClick={close}>All lists</button>}
          {!mine && chosen && chosen.open > 0 && <button type="button" className="danger" onClick={() => setEnding(chosen)}>End this list</button>}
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
                      <button type="button" onClick={() => open(list.key)}>Results</button>
                      {!mine && list.open > 0 && <button type="button" className="danger" onClick={() => setEnding(list)}>End</button>}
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
          <div className="xc-switch" role="tablist" aria-label="Results of this list">
            <button type="button" role="tab" aria-selected={view === 'analysis'} onClick={() => setView('analysis')}>
              <strong>AI analysis</strong><span>{analysis?.insight?.result.headline || 'What learners said, across the list'}</span>
            </button>
            <button type="button" role="tab" aria-selected={view === 'learners'} onClick={() => setView('learners')}>
              <strong>Learners</strong>
              <span>{chosen.total} on the list · {chosen.called} called · {chosen.done} done · {chosen.open} open{chosen.ended ? ` · ${chosen.ended} ended` : ''}</span>
            </button>
          </div>
          {!rows && !error && <p role="status">Loading the list…</p>}

          {rows && view === 'analysis' && analysis && (
            <ExtraCallsAnalysis analysis={analysis} busy={asking} onAnalyse={analyse} nameOf={id => names[id] || `Case ${id}`} onShow={show} />
          )}

          {rows && view === 'learners' && (
            <div className="xc-split">
              <div className="xc-roster">
                <div className="xc-roster-tools">
                  <input type="search" placeholder="Find a learner" aria-label="Find a learner" value={search} onChange={event => setSearch(event.target.value)} />
                  <select aria-label="Show" value={filter} onChange={event => setFilter(event.target.value)}>
                    <option value="">Everyone ({rows.length})</option><option value="open">Open</option><option value="not_called">Not called yet</option>
                    <option value="done">Done</option><option value="ended">Ended</option>
                  </select>
                </div>
                <ul aria-label="Learners on this list">
                  {shown.map(row => {
                    const reading = analysis?.readings[String(row.id)];
                    const mood = reading?.state === 'ready' ? reading.result.sentiment : '';
                    return (
                      <li key={row.id} id={`xc-row-${row.id}`}>
                        <button type="button" aria-current={current?.id === row.id ? 'true' : undefined} onClick={() => setPicked(row.id)}>
                          <span className="xc-who"><strong>{row.learner_name || row.learner_email}</strong>
                            <small>{row.last ? `${outcomeLabel(row.last)}, ${when(row.last.at)}` : 'Not called yet'}</small></span>
                          <span className="xc-marks">
                            {mood && <i className={`xc-mood xc-mood-${mood}`} title={`AI: ${human(mood)}`} />}
                            {reading?.state === 'ready' && reading.result.follow_up && <span className="ec-tag red">Follow up</span>}
                            <span className={`ec-tag ${STATE[row.state][1]}`}>{STATE[row.state][0]}</span>
                          </span>
                        </button>
                      </li>
                    );
                  })}
                  {!shown.length && <li className="ec-muted xc-empty">No learner matches.</li>}
                </ul>
              </div>

              <div className="xc-detail" aria-live="polite">
                {!current ? <p className="ec-muted">Choose a learner to see their calls.</p> : (() => {
                  const reading = analysis?.readings[String(current.id)];
                  return (
                    <>
                      <header className="xc-detail-head">
                        <div>
                          <h3>{current.learner_name || current.learner_email}</h3>
                          <p className="ec-muted">{[current.learner_email, current.learner_phone, current.programme, current.coach && `Coach ${current.coach}`].filter(Boolean).join(' · ')}</p>
                        </div>
                        {onOpenCase && <button type="button" onClick={() => onOpenCase(current.id)}>Open case</button>}
                      </header>
                      <dl className="xc-facts">
                        <div><dt>Given to</dt><dd>{current.given_to}{current.claimed_by ? ` (on a call with ${current.claimed_by})` : ''}</dd></div>
                        <div><dt>Where it stands</dt><dd><span className={`ec-tag ${STATE[current.state][1]}`}>{STATE[current.state][0]}</span>{' '}
                          {current.state === 'open' && current.next_followup_at && `Next try ${when(current.next_followup_at)}`}
                          {current.state === 'done' && `${current.resolved_by ? `By ${current.resolved_by}, ` : ''}${when(current.resolved_at)}`}
                          {current.ended && `By ${current.ended.by}, ${when(current.ended.at)}`}
                          {chosen.form_url && current.form_saved ? ' · Form saved' : ''}</dd></div>
                        <div><dt>Last result</dt><dd>{current.last
                          ? <>{outcomeLabel(current.last)}{current.last.option && current.last.option !== 'other' ? `, ${human(current.last.option)}` : ''}. {current.last.by}, {when(current.last.at)}.
                            {current.last.note && <span className="xc-note">{current.last.note}</span>}</>
                          : 'Not called yet'}</dd></div>
                      </dl>
                      {reading?.state === 'ready' && <LearnerReading reading={reading.result} questions={questions} stale={!reading.current} />}
                      {reading?.state === 'error' && <p className="ec-status danger">{reading.error}</p>}
                      {!reading && current.call_list.some(call => call.result === 'answered') && <p className="ec-muted">The AI form appears once the call’s transcript is ready and read.</p>}
                      <h4 className="xc-calls-title">Calls ({current.call_list.length})</h4>
                      <LearnerCalls calls={current.call_list} />
                    </>
                  );
                })()}
              </div>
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
