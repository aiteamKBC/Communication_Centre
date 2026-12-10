import { useEffect, useId, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { ExternalLink } from 'lucide-react';
import { useCallCentre } from '../api';
import type { Overview } from '../api';
import { CallsByDay, QualityStrip, TalkByDay } from './charts';
import { caseload, monthTotals, ranked, rate, sharedQueueLearners } from './dashboard';
import { eventDay, eventPath, eventsLink } from './events';
import type { EventsPanelData } from './events';
import type { Live } from './live';
import { liveSeconds } from './live';
import { duration, failingSources, longDate } from './model';
import Switchboard from './Switchboard';

export type Go = (view: string, extra?: Record<string, string>) => void;

const monthName = (month: string) => new Date(`${month}-15T12:00:00`).toLocaleDateString('en-GB', { month: 'long', year: 'numeric' });

function MonthPicker({ value, max, onChange }: { value: string; max: string; onChange: (value: string) => void }) {
  const [open, setOpen] = useState(false);
  const [year, setYear] = useState(Number(value.slice(0, 4)));
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const menuId = useId();
  const maxYear = Number(max.slice(0, 4));

  useEffect(() => {
    if (!open) return;
    const dismiss = (event: MouseEvent) => { if (!root.current?.contains(event.target as Node)) setOpen(false); };
    const escape = (event: KeyboardEvent) => { if (event.key === 'Escape') { setOpen(false); trigger.current?.focus(); } };
    document.addEventListener('mousedown', dismiss);
    document.addEventListener('keydown', escape);
    return () => { document.removeEventListener('mousedown', dismiss); document.removeEventListener('keydown', escape); };
  }, [open]);

  return <div className="dd-month dd-month-picker" ref={root}>
    <span>Month</span>
    <button ref={trigger} type="button" className="dd-month-trigger" aria-label={`Month: ${monthName(value)}`}
      aria-expanded={open} aria-controls={menuId} onClick={() => { if (!open) setYear(Number(value.slice(0, 4))); setOpen(!open); }}>
      {monthName(value)}
      <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v4M17 3v4M3 10h18"/></svg>
    </button>
    {open && <div className="dd-month-menu" id={menuId} role="group" aria-label="Choose month">
      <div className="dd-month-year">
        <button type="button" aria-label="Previous year" disabled={year <= 1} onClick={() => setYear(year - 1)}>‹</button>
        <strong>{year}</strong>
        <button type="button" aria-label="Next year" disabled={year >= maxYear} onClick={() => setYear(year + 1)}>›</button>
      </div>
      <div className="dd-month-grid">{Array.from({ length: 12 }, (_, index) => {
        const month = `${String(year).padStart(4, '0')}-${String(index + 1).padStart(2, '0')}`;
        return <button type="button" key={month} disabled={month > max} aria-pressed={month === value}
          onClick={() => { onChange(month); setOpen(false); trigger.current?.focus(); }}>
          {new Date(2000, index, 1).toLocaleDateString('en-GB', { month: 'short' })}
        </button>;
      })}</div>
      <button type="button" className="dd-month-current" onClick={() => { onChange(max); setOpen(false); trigger.current?.focus(); }}>This month</button>
    </div>}
  </div>;
}

/** A figure for the month: the number large, what it counts beneath. */
export function Figure({ label, value, hint, tone }: { label: string; value: string | number; hint?: string; tone?: 'bad' | 'good' }) {
  return (
    <div className={`dd-figure${tone ? ` ${tone}` : ''}`}>
      <span>{label}</span>
      <strong>{value}</strong>
      {hint && <small>{hint}</small>}
    </div>
  );
}

/** What needs the director now: each item opens the page where it is dealt with. Hidden when nothing does. */
function NeedsYou({ overview, go }: { overview: Overview; go: Go }) {
  const menu = useRef<HTMLDetailsElement>(null);
  const callbacks = useCallCentre<{ summary: { open: number } }>('inbound/?kind=callback&status=open&days=7');
  const changes = useCallCentre<{ changes: { serious: boolean }[] }>('zoom-changes/?days=7');
  const recordings = useCallCentre<{ calls: unknown[] }>('missing-recordings/?days=7');
  const load = caseload(overview.cases);
  const items: [number, string, string, Record<string, string>?][] = [
    [load.ai, 'AI suggestions to approve or reject', 'calls'],
    [callbacks.data?.summary.open || 0, 'learners waiting for a call back', 'missed'],
    [load.late, 'cases past their call date', 'operator'],
    [(overview.call_reviews?.flags || []).length, 'calls rated bad this month', 'calls'],
    [sharedQueueLearners(overview), 'learners in the shared queue', 'allocations'],
    [(changes.data?.changes || []).filter(change => change.serious).length, 'Zoom changes that stop matching or recording', 'phone'],
    [recordings.data?.calls.length || 0, 'answered calls Zoom did not record (7 days)', 'phone'],
    [failingSources(overview).length, 'data sources not reading', 'settings'],
  ];
  const shown = items.filter(([count]) => count > 0);
  return (
    <details ref={menu} className="dd-priorities" onBlur={event => {
      if (!event.currentTarget.contains(event.relatedTarget as Node | null)) event.currentTarget.open = false;
    }} onKeyDown={event => {
      if (event.key === 'Escape') { event.currentTarget.open = false; event.currentTarget.querySelector('summary')?.focus(); }
    }}>
      <summary className="dd-banner-icon" aria-label={`Needs you, ${shown.length} ${shown.length === 1 ? 'item' : 'items'}`} title="Needs you">
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9"/><path d="M10 21h4"/></svg>
        {shown.length > 0 && <span className="dd-priorities-count" aria-hidden="true">{shown.length}</span>}
      </summary>
    <section className="dd-needs" aria-label="Needs you">
      <div className="dd-needs-heading"><div><p className="dd-eyebrow">Your priorities</p><h2>Needs you</h2></div><span>{shown.length} {shown.length === 1 ? 'item' : 'items'}</span></div>
      <p className="dd-needs-intro">Actions that need your attention.</p>
      {shown.length ? (
        <ul>
          {shown.map(([count, label, view, extra]) => (
            <li key={label}><button type="button" onClick={() => { if (menu.current) menu.current.open = false; go(view, extra); }}><b>{count}</b>{label}<span aria-hidden="true">→</span></button></li>
          ))}
        </ul>
      ) : <p>Nothing is waiting for you right now.</p>}
    </section>
    </details>
  );
}

/** The Events hub at a glance: the next week's bookings and how far the calls have got, events nobody is allocated
 * to, the last event's show-up and recent feedback. The full picture is on the Events dashboard. */
function EventsPanel() {
  const { data } = useCallCentre<EventsPanelData>('events/summary/');
  if (!data?.enabled) return null;
  const summary = data.summary;
  const next = summary?.upcoming_7_days;
  const last = summary?.last_event;
  const feedback = summary?.feedback_30_days;
  const calls = summary?.calls_7_days;
  return (
    <section className="dd-section dd-event-section" aria-labelledby="dd-events">
      <header className="dd-section-head">
        <div><p className="dd-eyebrow">Events hub · the next 7 days</p><h2 id="dd-events">Event calls</h2></div>
        {data.can_open && <a className="ec-button dd-external-link" href={eventsLink('/dashboard')} target="_blank" rel="noopener noreferrer">Open Events dashboard <ExternalLink size={16} aria-hidden="true" /><span className="dd-sr-only"> (opens in a new tab)</span></a>}
      </header>
      {data.error && <p className="dd-muted">{data.error}</p>}
      {summary && next && feedback && (
        <>
          <div className="dd-figures">
            <Figure label="Upcoming events" value={next.events} hint={`${next.booked} booked`} />
            <Figure label="Contacted" value={`${next.contacted_rate}%`} hint="Of the bookings, by phone" />
            <Figure label="Confirmed" value={`${next.confirmed_rate}%`} hint="Said they will attend" />
            <Figure label="Last event show-up" value={last ? `${last.show_up_rate}%` : '—'}
              hint={last ? `${last.event_name} · ${last.attended} of ${last.booked} attended` : 'No event has finished yet'} />
            <Figure label="Feedback, 30 days" value={feedback.average_rating ?? '—'} hint={`Average of 5 · ${feedback.answered} answered`} />
            {calls && (
              <Figure label="Event calls, 7 days" value={calls.dialled}
                hint={`${calls.answered} answered (${calls.answer_rate}%) · ${duration(calls.talk_seconds)} talk`} />
            )}
          </div>
          {calls && calls.by_agent.length > 0 && (
            <div className="dd-panel dd-flush">
              <div className="ec-table-wrap">
                <table className="dd-table">
                  <thead><tr><th>Specialist</th><th>Event calls</th><th>Answered</th><th>Answer rate</th><th>Talk time</th></tr></thead>
                  <tbody>
                    {calls.by_agent.map(row => (
                      <tr key={row.name}>
                        <td>{row.name}</td><td>{row.dialled}</td><td>{row.answered}</td>
                        <td>{row.answer_rate}%</td><td>{duration(row.talk_seconds)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
          {(summary.unallocated_events.length > 0 || summary.calls_open_now.length > 0) && (
            <ul className="dd-events">
              {summary.unallocated_events.map(event => (
                <li key={`a-${event.event_id}`} className="bad">
                  <span><strong>{event.event_name}</strong> · {eventDay(event.start_at)} · calls are open but no agent is allocated</span>
                </li>
              ))}
              {summary.calls_open_now.map(event => (
                <li key={`c-${event.event_id}`}>
                  <span><strong>{event.event_name}</strong> · {eventDay(event.start_at)} · {event.to_call} of {event.booked} still to call</span>
                  {data.can_open && <a className="ec-button dd-external-link" href={eventsLink(eventPath(event.event_id))} target="_blank" rel="noopener noreferrer">Open <ExternalLink size={16} aria-hidden="true" /><span className="dd-sr-only"> (opens in a new tab)</span></a>}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </section>
  );
}

/** The director's overview: the board live, what needs attention, events, the month in figures and graphs, and the team ranked. */
export default function DirectorHome({ overview, live, now, go, onMonth, onRequestCall, onRefresh, status }: {
  overview: Overview; live: Live | null; now: number; go: Go; onMonth: (month: string) => void;
  onRequestCall: () => void; onRefresh: () => void; status?: ReactNode;
}) {
  const agents = overview.agents;
  const totals = monthTotals(agents);
  const reviews = overview.call_reviews?.agents || {};
  const openSpecialist = (id: number) => go('specialist', { agent: String(id) });
  const current = overview.month === overview.today.slice(0, 7);

  return (
    <div className="dd dd-home">
      <section className="dd-welcome" aria-labelledby="dd-welcome-title">
        <div>
          <p className="dd-welcome-path">Kent Business College · Engagement · Director</p>
          <h1 id="dd-welcome-title">Overview</h1>
          <p className="dd-welcome-meta">{longDate(overview.today)} · {overview.access.display_name}</p>
          <p>See your team’s live call activity, the actions that need attention, and performance across calls and events.</p>
        </div>
        <div className="dd-welcome-actions">
          <button type="button" className="primary" onClick={onRequestCall}>+ Request a call</button>
          <NeedsYou overview={overview} go={go} />
          <button type="button" className="dd-banner-icon" onClick={onRefresh} aria-label="Refresh" title="Refresh">
            <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M20 7v5h-5"/><path d="M4 17v-5h5"/><path d="M5.7 9a7 7 0 0 1 11.5-2L20 12M4 12l2.8 5a7 7 0 0 0 11.5-2"/></svg>
          </button>
        </div>
      </section>
      {status}
      <div className="dd-home-top">
        <Switchboard agents={agents} live={live} now={now} onOpen={openSpecialist} />
      </div>
      <section className="dd-section dd-month-section" aria-labelledby="dd-month">
        <header className="dd-section-head">
          <div>
            <p className="dd-eyebrow">The month in calls{current ? ' so far' : ''}</p>
            <h2 id="dd-month">{monthName(overview.month)}</h2>
          </div>
          <MonthPicker value={overview.month} max={overview.today.slice(0, 7)} onChange={onMonth} />
        </header>
        <div className="dd-figures">
          <Figure label="Calls made" value={totals.attempts} hint={`${totals.connected} answered`} />
          <Figure label="Answer rate" value={totals.answerRate === null ? '—' : `${totals.answerRate}%`} hint="Answered of calls made" />
          <Figure label="Talk time" value={duration(totals.seconds)} hint="Confirmed by Zoom" />
          <Figure label="Learners reached" value={totals.learners} hint="Added up per specialist" />
          <Figure label="Cases resolved" value={totals.resolved} hint={`${overview.resolutions.ai} by AI review · ${overview.resolutions.system} by evidence`} />
          <Figure label="Cases gone late" value={totals.breaches} hint="Passed their call date this month" tone={totals.breaches ? 'bad' : undefined} />
        </div>
        <div className="dd-pair">
          <article className="dd-panel">
            <h3>Talk time per day</h3>
            <p className="dd-muted">Each colour is a specialist; the gold line is the team’s daily target.</p>
            <TalkByDay agents={agents} />
          </article>
          <article className="dd-panel">
            <h3>Calls per day</h3>
            <p className="dd-muted">Answered, and not answered (voicemail, no answer, busy).</p>
            <CallsByDay agents={agents} />
          </article>
        </div>
      </section>

      <EventsPanel />

      <section className="dd-section" aria-labelledby="dd-team">
        <header className="dd-section-head">
          <div><p className="dd-eyebrow">Ranked by talk time this month</p><h2 id="dd-team">The team</h2></div>
          <button type="button" onClick={() => go('scorecards')}>Weekly scorecards</button>
        </header>
        <div className="dd-panel dd-flush">
          <div className="ec-table-wrap">
            <table className="dd-table">
              <thead><tr><th>Specialist</th><th>Today</th><th>Calls</th><th>Answer rate</th><th>Talk time</th><th>Resolved</th><th>Call quality</th><th>Their open cases</th></tr></thead>
              <tbody>
                {ranked(agents).map((agent, index) => {
                  const mine = caseload(overview.cases.filter(c => c.allocated_agent_id === agent.id));
                  const today = agent.today.seconds + liveSeconds(live?.calls, agent.id, now);
                  return (
                    <tr key={agent.id}>
                      <td><button type="button" className="dd-name" onClick={() => openSpecialist(agent.id)}><i>{index + 1}</i>{agent.display_name}</button></td>
                      <td>{duration(today)}<small>of {duration(agent.target_seconds)}</small>
                        {agent.today.event_seconds > 0 && <small>incl. {duration(agent.today.event_seconds)} event calls</small>}</td>
                      <td>{agent.month.attempts}<small>{agent.month.connected} answered</small></td>
                      <td>{rate(agent.month.connected, agent.month.attempts) ?? '—'}{agent.month.attempts ? '%' : ''}</td>
                      <td>{duration(agent.month.seconds)}{agent.month.event_seconds > 0 && <small>incl. {duration(agent.month.event_seconds)} event calls</small>}</td>
                      <td>{agent.month.resolved}</td>
                      <td><QualityStrip counts={reviews[agent.id]} /></td>
                      <td>{mine.open}<small className={mine.late ? 'dd-bad' : undefined}>{mine.late} past their date</small></td>
                    </tr>
                  );
                })}
                {!agents.length && <tr><td colSpan={8}>No active specialists.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </div>
  );
}
