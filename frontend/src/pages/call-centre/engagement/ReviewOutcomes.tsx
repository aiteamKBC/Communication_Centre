import DateInput from '../../../components/feature/DateInput';
import LoadingBars from '../../../components/feature/LoadingBars';
import { useEffect, useMemo, useState } from 'react';
import { ClipboardCheck } from 'lucide-react';
import { post, useCallCentre } from '../api';
import Dialog from './Dialog';
import { csvText, downloadBlob, when } from './model';

type Outcome = 'held' | 'probably_held' | 'short' | 'learner_absent' | 'didnt_happen' | 'cancelled' | 'not_teams' | 'unknown' | 'pending';
type Item = {
  id: number; review_type: 'pr' | 'mcm'; subject: string; start_at: string; end_at: string | null;
  learner_name: string; learner_email: string; coach_email: string; organizer_email: string; learner_response: string;
  cancelled_how: string; cancel_reason: string; outcome: Outcome; outcome_label: string; rebooked_at: string | null;
  follow_up: boolean; learner_minutes: number | null; recorded_minutes: number | null; guest_joined: boolean;
  coach_joined: boolean | null; checked_at: string | null; detail: string;
  decision: string; decision_label: string; note: string; reviewed_by: string; reviewed_at: string | null;
};
type Listing = {
  items: Item[]; from: string; to: string; decisions: Record<string, string>;
  counts: Record<Outcome | 'total' | 'follow_up' | 'rebooked' | 'reviewed', number>;
  sync: { configured: boolean; last_success_at: string | null; error: string };
};

const TYPES = { pr: 'Progress review', mcm: 'Monthly coaching' };
const TONES: Record<Outcome, string> = {
  held: 'green', probably_held: 'amber', short: 'amber', learner_absent: 'red', didnt_happen: 'red', cancelled: 'red',
  not_teams: '', unknown: '', pending: '',
};
// The filter row: [key, label, count].
const FILTERS: [string, string, (c: Listing['counts']) => number][] = [
  ['follow_up', 'To review', c => c.follow_up], ['all', 'All', c => c.total], ['held', 'Held', c => c.held],
  ['probably_held', 'Probably held', c => c.probably_held], ['short', 'Short', c => c.short],
  ['learner_absent', 'Learner absent', c => c.learner_absent], ['didnt_happen', "Didn't happen", c => c.didnt_happen],
  ['cancelled', 'Cancelled', c => c.cancelled], ['rebooked', 'Rebooked', c => c.rebooked],
  ['other', 'Not checked / not Teams', c => c.pending + c.unknown + c.not_teams], ['reviewed', 'Reviewed', c => c.reviewed],
];
const PAGE_SIZE = 25;
const london = (iso: string) => new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', weekday: 'short', day: 'numeric', month: 'short' }).format(new Date(iso));
const clock = (iso: string) => new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', hour: '2-digit', minute: '2-digit' }).format(new Date(iso));
const addDays = (day: string, days: number) => new Date(Date.parse(`${day}T12:00:00Z`) + days * 864e5).toISOString().slice(0, 10);

function matches(item: Item, filter: string) {
  if (filter === 'all') return true;
  if (filter === 'follow_up') return item.follow_up && !item.decision;
  if (filter === 'rebooked') return Boolean(item.rebooked_at) && item.outcome !== 'held';
  if (filter === 'reviewed') return Boolean(item.decision);
  if (filter === 'other') return ['pending', 'unknown', 'not_teams'].includes(item.outcome);
  return item.outcome === filter;
}

/** What Teams shows for one meeting, in words. */
function evidence(item: Item) {
  if (item.outcome === 'cancelled') return [item.cancelled_how === 'removed' ? 'Removed from Outlook' : item.cancelled_how === 'engagement_centre'
    ? 'Cancelled from the Engagement Centre' : 'Cancelled in Outlook', item.cancel_reason].filter(Boolean).join(' · ');
  if (item.outcome === 'pending') return 'Teams is read about two hours after the meeting ends.';
  if (item.outcome === 'unknown') return item.detail || 'Teams could not be read.';
  if (item.outcome === 'not_teams') return 'The Outlook meeting has no Teams link.';
  if (item.outcome === 'didnt_happen') return 'Nobody joined the Teams meeting.';
  const parts = [item.learner_minutes ? `Learner ${item.learner_minutes} min` : 'Learner not in the attendance report'];
  if (item.coach_joined === false) parts.push('coach not in the report');
  if (item.guest_joined) parts.push('an unnamed guest joined');
  return parts.join(' · ');
}

function Review({ item, decisions, csrf, onSaved }: { item: Item; decisions: Record<string, string>; csrf: string; onSaved: (item: Item) => void }) {
  const [decision, setDecision] = useState(item.decision || 'agree');
  const [note, setNote] = useState(item.note);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  async function save(value: string) {
    setSaving(true);
    setError('');
    try {
      const result = await post<{ item: Item }>('review-outcomes/', csrf, { id: item.id, decision: value, note: value ? note : '' });
      onSaved(result.item);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'The decision could not be saved.');
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <p><strong>{TYPES[item.review_type]}</strong> · {london(item.start_at)} {clock(item.start_at)} · {item.learner_name} · {item.coach_email}</p>
      <p className="ec-muted">{item.subject}</p>
      <dl className="ec-dl">
        <div><dt>Outcome</dt><dd><span className={`ec-tag ${TONES[item.outcome]}`}>{item.outcome_label}</span></dd></div>
        <div><dt>Teams</dt><dd>{evidence(item)}</dd></div>
        <div><dt>Recording</dt><dd>{item.recorded_minutes === null ? 'Not read' : item.recorded_minutes ? `${item.recorded_minutes} min` : 'None'}</dd></div>
        <div><dt>Rebooked</dt><dd>{item.rebooked_at ? `Yes, ${london(item.rebooked_at)} ${clock(item.rebooked_at)}` : 'No later meeting in Outlook'}</dd></div>
        <div><dt>Learner's Outlook reply</dt><dd>{item.learner_response || 'Not known'}</dd></div>
        <div><dt>Checked</dt><dd>{item.checked_at ? when(item.checked_at) : 'Not yet'}</dd></div>
      </dl>
      <label>Your decision
        <select value={decision} onChange={event => setDecision(event.target.value)}>
          {Object.entries(decisions).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>
      </label>
      <label>Note
        <textarea rows={3} maxLength={2000} value={note} placeholder="What you found and what should happen next…"
          onChange={event => setNote(event.target.value)} />
      </label>
      {error && <p className="ec-alert" role="alert">{error}</p>}
      {item.reviewed_at && <p className="ec-muted">Last reviewed by {item.reviewed_by}, {when(item.reviewed_at)}.</p>}
      <div className="ec-buttons">
        <button type="button" className="primary" disabled={saving} onClick={() => save(decision)}>{saving ? 'Saving…' : 'Save decision'}</button>
        {item.decision && <button type="button" disabled={saving} onClick={() => save('')}>Clear decision</button>}
      </div>
    </>
  );
}

/** What happened at each past progress review and monthly coaching meeting: Outlook (booked, cancelled, rebooked) joined
 * with Teams (did the learner join, for how long, was it recorded), for a manager to review and decide on. */
export default function ReviewOutcomes({ today, csrf }: { today: string; csrf: string }) {
  const [from, setFrom] = useState(addDays(today, -14));
  const [to, setTo] = useState(today);
  const [filter, setFilter] = useState('follow_up');
  const [query, setQuery] = useState('');
  const [openId, setOpenId] = useState<number | null>(null);
  const [saved, setSaved] = useState<Record<number, Item>>({});
  const { data, error, loading, refresh } = useCallCentre<Listing>(`review-outcomes/?from=${from}&to=${to}`);
  const items = useMemo(() => (data?.items || []).map(item => saved[item.id] || item), [data, saved]);
  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return items.filter(item => matches(item, filter)
      && (!q || [item.learner_name, item.learner_email, item.coach_email, item.subject].join(' ').toLowerCase().includes(q)));
  }, [items, filter, query]);
  const [page, setPage] = useState(1);
  const pageCount = Math.max(1, Math.ceil(shown.length / PAGE_SIZE));
  const currentPage = Math.min(page, pageCount);
  const visible = shown.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE);
  useEffect(() => setPage(1), [from, to, filter, query]);
  useEffect(() => setSaved({}), [data]);
  const open = items.find(item => item.id === openId);

  function download() {
    const rows = shown.map(item => ({
      date: london(item.start_at), time: clock(item.start_at), type: TYPES[item.review_type], learner: item.learner_name,
      learner_email: item.learner_email, coach: item.coach_email, outcome: item.outcome_label, teams: evidence(item),
      recording_minutes: item.recorded_minutes ?? '', rebooked: item.rebooked_at ? `${london(item.rebooked_at)} ${clock(item.rebooked_at)}` : '',
      decision: item.decision_label, note: item.note, reviewed_by: item.reviewed_by, subject: item.subject,
    }));
    downloadBlob(new Blob([csvText(Object.keys(rows[0] || { date: '' }), rows)], { type: 'text/csv' }), `KBC-Review-Outcomes-${from}-to-${to}.csv`);
  }

  return (
    <div className="dd">
      <section className="dd-section" aria-labelledby="ro-title">
        <header className="dd-section-head">
          <div>
            <p className="dd-eyebrow">From Outlook and Teams</p>
            <h2 id="ro-title">Review outcomes</h2>
            <p className="dd-muted">
              What happened at each progress review and monthly coaching meeting: booked or cancelled in Outlook, rebooked or
              not, and whether the learner joined the Teams meeting. Nothing here changes a case or the LMS; record your
              decision on each one.
              {data?.sync.last_success_at ? ` Teams last read ${when(data.sync.last_success_at)}.` : ''}
            </p>
          </div>
          <div className="ec-buttons review-outcomes-controls">
            <label className="dd-month">From<DateInput  value={from} max={to} onChange={event => event.target.value && setFrom(event.target.value)} /></label>
            <label className="dd-month">To<DateInput  value={to} min={from} max={today} onChange={event => event.target.value && setTo(event.target.value)} /></label>
            <button type="button" onClick={refresh}>Refresh</button>
            <button type="button" disabled={!shown.length} onClick={download}>Download CSV</button>
          </div>
        </header>
        {data && !data.sync.configured && <p className="ec-alert" role="alert">Teams attendance is not set up on the server (CALLCENTRE_TEAMS_*), so only Outlook cancellations show.</p>}
        {data?.sync.error && <p className="ec-alert" role="alert">{data.sync.error}</p>}
        {error && <p className="ec-alert" role="alert">{error}</p>}
        {data && (
          <div className="rm-filters" role="tablist" aria-label="Which meetings">
            {FILTERS.map(([key, label, count]) => (
              <button key={key} type="button" role="tab" aria-selected={filter === key} onClick={() => setFilter(key)}>
                {label}<b>{count(data.counts)}</b>
              </button>
            ))}
          </div>
        )}
        <input type="search" className="rm-search review-outcomes-search" aria-label="Find a meeting" placeholder="Find a learner, coach or title…"
          value={query} onChange={event => setQuery(event.target.value)} />
        {loading && !data && <p role="status"><LoadingBars inline /></p>}
        {data && (
          <div className="ec-table-wrap dd-panel dd-flush">
            <table className="rm-table rm-outcomes-table">
              <thead><tr><th>When</th><th>Meeting</th><th>Learner</th><th>Coach</th><th>Outcome</th><th>Rebooked</th><th>Decision</th><th /></tr></thead>
              <tbody>
                {visible.map(item => (
                  <tr key={item.id}>
                    <td className="rm-when"><strong>{london(item.start_at)}</strong><small>{clock(item.start_at)}</small></td>
                    <td>{TYPES[item.review_type]}<small className="rm-subject" title={item.subject}>{item.subject}</small></td>
                    <td>{item.learner_name || item.learner_email}<small>{item.learner_email}</small></td>
                    <td>{item.coach_email}</td>
                    <td><span className={`ec-tag ${TONES[item.outcome]}`}>{item.outcome_label}</span><small>{evidence(item)}</small>
                      {item.recorded_minutes ? <small>Recorded {item.recorded_minutes} min</small> : null}</td>
                    <td>{item.rebooked_at ? <><span className="ec-tag green">Rebooked</span><small>{london(item.rebooked_at)} {clock(item.rebooked_at)}</small></>
                      : item.outcome === 'held' ? '' : <small>No</small>}</td>
                    <td>{item.decision ? <>{item.decision_label}<small>{item.reviewed_by}</small></> : <small>Not reviewed</small>}</td>
                    <td><button type="button" className="rm-history-button" onClick={() => setOpenId(item.id)}
                      aria-label={`Review ${item.learner_name || item.subject}`} title="Review outcome"><ClipboardCheck size={18} aria-hidden="true" /></button></td>
                  </tr>
                ))}
                {!shown.length && <tr><td colSpan={8}>No meetings match.</td></tr>}
              </tbody>
            </table>
            {pageCount > 1 && (
              <nav className="ed-pagination rm-pages" aria-label="Meeting pages">
                <button type="button" disabled={currentPage === 1} onClick={() => setPage(currentPage - 1)}>Previous page</button>
                <label>Page
                  <select aria-label="Meeting page" value={currentPage} onChange={event => setPage(Number(event.target.value))}>
                    {Array.from({ length: pageCount }, (_, index) => <option key={index + 1} value={index + 1}>{index + 1}</option>)}
                  </select>
                  of {pageCount}
                </label>
                <button type="button" disabled={currentPage === pageCount} onClick={() => setPage(currentPage + 1)}>Next page</button>
                <span>{shown.length} meetings · {PAGE_SIZE} per page</span>
              </nav>
            )}
          </div>
        )}
      </section>
      <Dialog open={Boolean(open)} onClose={() => setOpenId(null)} title="Review the outcome">
        {open && data && (
          <Review key={open.id} item={open} decisions={data.decisions} csrf={csrf}
            onSaved={item => { setSaved(previous => ({ ...previous, [item.id]: item })); setOpenId(null); }} />
        )}
      </Dialog>
    </div>
  );
}
