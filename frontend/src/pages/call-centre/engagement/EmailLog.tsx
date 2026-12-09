import { useCallback, useEffect, useState } from 'react';
import { api } from '../api';
import Dialog from './Dialog';
import { longDate, when } from './model';

type Email = {
  id: string; at: string; group: string; what: string; recipient: string; subject: string; status: string; error: string;
  learner: string; case_id: number | null; by: string; preview: string | null;
};
type Listing = { starts: string; groups: Record<string, string>; statuses: Record<string, string>; totals: Record<string, number>; emails: Email[] };
type Preview = { subject: string; recipient: string; html: string; rebuilt: boolean };

const TONE: Record<string, string> = { sent: 'green', failed: 'red', uncertain: 'amber', dry_run: 'amber', sending: '', skipped: 'amber' };

/** Director page: every booking, catch-up and cancellation email the Communication Centre sent, and the ones it did
 * not, with the reason. */
export default function EmailLog({ onOpenCase }: { onOpenCase: (id: number) => void }) {
  const [data, setData] = useState<Listing | null>(null);
  const [error, setError] = useState('');
  const [days, setDays] = useState(30);
  const [group, setGroup] = useState('');
  const [status, setStatus] = useState('');
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState('');
  const [preview, setPreview] = useState<Preview | null>(null);

  const load = useCallback(() => {
    const params = new URLSearchParams({ days: String(days) });
    if (group) params.set('group', group);
    if (status) params.set('status', status);
    if (query) params.set('q', query);
    api<Listing>(`email-log/?${params}`)
      .then(result => { setData(result); setError(''); })
      .catch(failure => setError(failure instanceof Error ? failure.message : 'The emails could not load.'));
  }, [days, group, status, query]);
  useEffect(load, [load]);

  function open(email: Email) {
    if (!email.preview) return;
    api<Preview>(`email-log/${email.preview}/`)
      .then(setPreview)
      .catch(failure => setError(failure instanceof Error ? failure.message : 'The email could not be shown.'));
  }

  const totals = data?.totals || {};
  const all = Object.values(totals).reduce((a, b) => a + b, 0);
  const notSent = (totals.failed || 0) + (totals.uncertain || 0) + (totals.dry_run || 0) + (totals.skipped || 0);
  return (
    <section className="ec-card" aria-label="Emails">
      <div className="ec-head">
        <div>
          <h2>Emails</h2>
          <p className="ec-muted">Booking, catch-up and cancellation emails from the Engagement Centre: to learners when a
            session is booked or a booking link is sent, to coaches when a session is booked for them or a review meeting
            is cancelled or moved. Each shows whether it was sent, and why not when it was not. When a review meeting is
            cancelled or moved, the learner is told by Outlook (the meeting’s update from the organiser’s calendar), so that
            message is not listed here.</p>
          {data && <p className="ec-muted">Listed from {longDate(data.starts)}; earlier emails are in each case’s history.</p>}
        </div>
        <div className="ec-buttons">
          <label>Type
            <select value={group} onChange={event => setGroup(event.target.value)}>
              <option value="">All</option>
              {Object.entries(data?.groups || {}).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label>Result
            <select value={status} onChange={event => setStatus(event.target.value)}>
              <option value="">All</option>
              {Object.entries(data?.statuses || {}).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label>Period
            <select value={days} onChange={event => setDays(Number(event.target.value))}>
              <option value={7}>Last 7 days</option><option value={30}>Last 30 days</option>
              <option value={90}>Last 90 days</option><option value={365}>Last year</option>
            </select>
          </label>
          <button type="button" onClick={load}>Refresh</button>
        </div>
      </div>
      <form className="ec-tools" onSubmit={event => { event.preventDefault(); setQuery(search.trim()); }}>
        <input type="search" placeholder="Search learner, email address or subject" value={search}
          onChange={event => setSearch(event.target.value)} aria-label="Search emails" />
        <button type="submit">Search</button>
        {query && <button type="button" onClick={() => { setSearch(''); setQuery(''); }}>Clear</button>}
      </form>
      {error && <p className="ec-alert" role="alert">{error}</p>}
      {data && (
        <div className="ed-log-totals">
          <article><span>Emails</span><strong>{all}</strong><small>In the period</small></article>
          <article><span>Sent</span><strong>{totals.sent || 0}</strong><small>Accepted by Microsoft 365</small></article>
          <article><span>Not sent</span><strong>{notSent}</strong><small>Failed, not confirmed or dry run</small></article>
          <article><span>Sending</span><strong>{totals.sending || 0}</strong><small>Waiting for the result</small></article>
        </div>
      )}
      {!data && !error && <p role="status">Loading emails…</p>}
      {data && (
        <div className="ec-table-wrap">
          <table>
            <thead><tr><th>When</th><th>Type</th><th>To</th><th>Email</th><th>Result</th><th /></tr></thead>
            <tbody>
              {data.emails.map(email => (
                <tr key={email.id}>
                  <td>{when(email.at)}{email.by && <small>{email.by}</small>}</td>
                  <td><strong>{data.groups[email.group]}</strong><small>{email.what}</small></td>
                  <td>{email.recipient}{email.learner && <small>Learner: {email.learner}</small>}</td>
                  <td>{email.subject}</td>
                  <td><span className={`ec-tag ${TONE[email.status] || ''}`}>{data.statuses[email.status] || email.status}</span>
                    {email.error && <small className="danger">{email.error}</small>}</td>
                  <td>
                    <div className="ec-buttons">
                      {email.preview && <button type="button" onClick={() => open(email)}>View</button>}
                      {email.case_id && <button type="button" onClick={() => onOpenCase(email.case_id as number)}>Open case</button>}
                    </div>
                  </td>
                </tr>
              ))}
              {!data.emails.length && <tr><td colSpan={6}>No emails in this period.</td></tr>}
            </tbody>
          </table>
        </div>
      )}
      <Dialog open={!!preview} onClose={() => setPreview(null)} title="Email">
        {preview && (
          <>
            <h2>{preview.subject}</h2>
            <p className="ec-muted">To {preview.recipient}</p>
            {preview.rebuilt && <p className="ec-muted">This note was sent before the page kept a copy: it is written again from the change it reported.</p>}
            <iframe className="ed-email-preview" title="Email preview" sandbox="allow-popups allow-popups-to-escape-sandbox"
              srcDoc={preview.html} />
            <div className="ec-buttons"><button type="button" onClick={() => setPreview(null)}>Close</button></div>
          </>
        )}
      </Dialog>
    </section>
  );
}
