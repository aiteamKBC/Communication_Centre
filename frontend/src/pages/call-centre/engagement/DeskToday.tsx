import { useEffect, useState } from 'react';
import { useCallCentre } from '../api';
import type { AgentStats, Overview } from '../api';
import type { Session } from './actions';
import { eventPath, eventsLink } from './events';
import type { EventCalls, EventNumbers } from './events';
import { ROLES, waited } from './inbound';
import type { InboundItem, InboundListing } from './inbound';
import type { Live } from './live';
import { liveSeconds } from './live';
import { FAILED_RESULTS, TASK, duration, listCount, listLabel, listProgress, points, ratedCalls, taskKey, taskLabel, when } from './model';
import type { DeskWork } from './model';
import NextCall from './NextCall';
import { Line } from './Switchboard';

type Props = {
  overview: Overview; agent: AgentStats | undefined; session: Session; live: Live | null; now: number;
  rang: InboundListing | null; lists: string[]; onSection: (key: string) => void; onOpen: (id: number) => void;
  onRefresh: () => void; notify: (message: string, error?: boolean) => void;
};

// Enough call-backs to act on from the home page; the rest wait in Missed calls.
const RANG_SHOWN = 4;

/** The specialist's own line, live from Zoom: what they are doing now, calls and talk time against target. */
function MyLine({ agent, overview, live, now, agentId }: { agent: AgentStats; overview: Overview; live: Live | null; now: number; agentId: number | null }) {
  const today = { ...agent.today, seconds: agent.today.seconds + liveSeconds(live?.calls, agentId, now) };
  const reviews = overview.call_reviews?.agents[agent.id];
  return (
    <section className="dd-board dk-line" aria-label="Your line">
      <ol className="dd-lines"><Line agent={agent} live={live} now={now} /></ol>
      <p className="dk-line-foot">
        <span>Points today <b>{points(today, agent.target_seconds)}</b> of 300</span>
        <span>Call quality this month {reviews && ratedCalls(reviews)
          ? <><b>{reviews.excellent}</b> excellent · <b>{reviews.good}</b> good · <b>{reviews.bad}</b> bad</>
          : <b>not scored yet</b>}</span>
        {live && !live.enabled && <span>Live status needs the Zoom webhook: ask a manager.</span>}
      </p>
    </section>
  );
}

/** One person who rang and was missed: who, how long they have waited, what their voicemail said, and their case. */
function RangCard({ item, onOpen, onAll }: { item: InboundItem; onOpen: (id: number) => void; onAll: () => void }) {
  const [playing, setPlaying] = useState(false);
  const transcript = item.voicemail?.transcript;
  return (
    <article className={`dk-rang-card${item.waited_minutes > 240 ? ' long' : ''}`}>
      <header>
        <strong>{item.caller_name || item.caller_number}</strong>
        <span title={when(item.received_at)}>{ROLES[item.caller_role] || 'Caller'} · rang {waited(item.waited_minutes)} ago</span>
      </header>
      {item.voicemail && item.voicemail_id ? (
        <div className="dk-rang-voicemail">
          {transcript ? <blockquote title={transcript}><q>{transcript}</q></blockquote>
            : <p>{item.voicemail.transcript_status === 'pending' ? 'Voicemail left · transcript on its way' : 'Voicemail left · no transcript'}</p>}
          {playing
            ? <audio controls autoPlay src={`/api/callcentre/voicemails/${item.voicemail_id}/audio/`} aria-label={`Voicemail from ${item.caller_name || item.caller_number}`} />
            : <button type="button" className="dk-play" onClick={() => setPlaying(true)}>▶ Play{item.voicemail.duration_seconds ? ` (${item.voicemail.duration_seconds} s)` : ''}</button>}
        </div>
      ) : <p className="dk-rang-none">No voicemail</p>}
      {item.case_id
        ? <button type="button" className="primary" onClick={() => onOpen(item.case_id!)}>Open case to call back</button>
        : <button type="button" onClick={onAll}>See in Missed calls</button>}
    </article>
  );
}

const eventTime = (value: string) => new Date(value).toLocaleString('en-GB', {
  weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/London',
});

/** Event calls from the Events hub, the first task of the day: confirmations for the events allocated to this
 * specialist that start within two days, then optional feedback calls after an event. Hidden when there are none. */
const worked = (figures?: EventNumbers) => !!figures && figures.dialled + figures.contacted + figures.feedback > 0;

/** This specialist's own event calls: today, this week and last week. */
function EventNumbersStrip({ numbers }: { numbers: NonNullable<EventCalls['numbers']> }) {
  const periods: [string, EventNumbers][] = [['Today', numbers.today], ['This week', numbers.this_week], ['Last week', numbers.last_week]];
  return (
    <dl className="dk-events-numbers" aria-label="Your event calls">
      {periods.map(([label, figures]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd><b>{figures.dialled}</b> {figures.dialled === 1 ? 'call' : 'calls'} · {figures.answered} answered · {duration(figures.talk_seconds)}</dd>
          <dd>{figures.confirmed} confirmed of {figures.contacted} · {figures.feedback} feedback{figures.average_rating !== null ? ` (${figures.average_rating.toFixed(1)}★)` : ''}</dd>
        </div>
      ))}
    </dl>
  );
}

/** The event calls section. `agentId`: a director's view of that specialist's (their page, or their desk in preview),
 * which shows what the specialist sees; `everyEvent` also puts each feedback event on its own card. */
export function EventCallsSection({ agentId = null, everyEvent = false, name = '' }: { agentId?: number | null; everyEvent?: boolean; name?: string }) {
  const { data } = useCallCentre<EventCalls>(`events/my-calls/${agentId ? `?agent_id=${agentId}` : ''}`);
  if (!data?.enabled) return null;
  const confirmations = data.tasks.filter(task => task.phase === 'confirmation');
  const feedback = data.tasks.filter(task => task.phase === 'feedback' && (everyEvent || task.feedback_open));
  const numbers = data.numbers;
  const hasNumbers = !!numbers && (worked(numbers.today) || worked(numbers.this_week) || worked(numbers.last_week));
  if (!confirmations.length && !feedback.length && !data.error && !hasNumbers) return null;
  const toCall = confirmations.reduce((sum, task) => sum + task.to_call, 0);
  const whose = name ? `${name}’s` : 'Your';
  return (
    <section className="dk-section" aria-labelledby={`dk-events${agentId ? `-${agentId}` : ''}`}>
      <header className="dk-section-head">
        <div>
          <p className="dd-eyebrow">Events hub{toCall ? ` · ${toCall} to call` : ''}</p>
          <h2 id={`dk-events${agentId ? `-${agentId}` : ''}`}>
            {everyEvent ? `${whose} events` : confirmations.length ? 'Event calls first' : feedback.length ? 'Event feedback calls' : `${whose} event calls`}
          </h2>
        </div>
        {data.can_open && <a className="ec-button" href={eventsLink('/my-calls')} target="_blank" rel="noopener">All event calls</a>}
      </header>
      {data.error && <p className="dk-events-error">{data.error}</p>}
      {hasNumbers && numbers && <EventNumbersStrip numbers={numbers} />}
      {confirmations.length > 0 && (
        <div className="dk-events">
          {confirmations.map(task => (
            <article key={task.event_id} className={`dk-event-card${task.to_call ? '' : ' done'}`}>
              <header><strong>{task.event_name}</strong><span>{eventTime(task.start_at)}</span></header>
              <p>{task.to_call ? <><b>{task.to_call}</b> of {task.booked} still to call</> : <>All {task.booked} called</>} · {task.confirmed} confirmed</p>
              {data.can_open && <a className={`ec-button${task.to_call ? ' primary' : ''}`} href={eventsLink(eventPath(task.event_id))} target="_blank" rel="noopener">Open event calls</a>}
            </article>
          ))}
        </div>
      )}
      {everyEvent && feedback.length > 0 && (
        <div className="dk-events">
          {feedback.map(task => (
            <article key={task.event_id} className="dk-event-card done">
              <header><strong>{task.event_name}</strong><span>{eventTime(task.start_at)}</span></header>
              <p>Feedback calls{task.feedback_open ? '' : ' (closed)'}: <b>{task.feedback_recorded}</b> of {task.booked} recorded · {task.attended} attended</p>
              {data.can_open && <a className="ec-button" href={eventsLink(eventPath(task.event_id))} target="_blank" rel="noopener">Open event</a>}
            </article>
          ))}
        </div>
      )}
      {!everyEvent && feedback.length > 0 && (
        <ul className="dk-events-feedback">
          {feedback.map(task => (
            <li key={task.event_id}>
              <span>Optional · feedback for <strong>{task.event_name}</strong>: {task.feedback_recorded} of {task.booked} recorded</span>
              {data.can_open && <a className="ec-button" href={eventsLink(eventPath(task.event_id))} target="_blank" rel="noopener">Feedback calls</a>}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/** The desk's home page: event calls, your line, who rang and is waiting for you, the next person to call, and your lists. */
export default function DeskToday({ overview, agent, session, live, now, rang, lists, onSection, onOpen, onRefresh, notify }: Props) {
  const waiting = (rang?.items || []).filter(item => item.status === 'open');
  const open = rang?.summary?.open ?? waiting.length;
  // Tasks the director gave this desk that it has not opened yet.
  const fresh = (overview.tasks || []).filter(task => task.to_agent_id === session.agentId && !task.seen_at);
  const placed = (after: string) => (after ? `after your ${listLabel(after, overview.tasks)}` : 'first on your list');
  // Today's results on each list (desk_progress), refreshed with the overview, so the cards move as calls are saved.
  const progress = useCallCentre<{ day: string; worked: DeskWork[] }>(session.agentId ? 'desk-progress/' : null);
  const refreshProgress = progress.refresh;
  useEffect(() => { refreshProgress(); }, [overview.generated_at, refreshProgress]);
  const byList = new Map(session.agentId ? listProgress(overview, session.agentId, progress.data?.worked || []).lists.map(list => [list.key, list]) : []);
  return (
    <div className="dk">
      {fresh.length > 0 && (
        <section className="dk-new-tasks" aria-label="New tasks from the director">
          {fresh.map(task => (
            <p key={task.id}>
              <strong>New task from the director:</strong> {listCount(overview, taskKey(task), session.agentId)} of {taskLabel(task)}
              {task.catch_new ? ' (and its new learners)' : ''}, {placed(task.after_topic)}.
              <button type="button" className="primary" onClick={() => onSection(taskKey(task))}>Open</button>
            </p>
          ))}
        </section>
      )}
      <EventCallsSection agentId={session.preview ? session.agentId : null} />
      {agent && <MyLine agent={agent} overview={overview} live={live} now={now} agentId={session.agentId} />}

      {rang && (
        <section className="dk-section" aria-labelledby="dk-rang">
          <header className="dk-section-head">
            <div><p className="dd-eyebrow">Rang you{open ? ` · ${open} waiting` : ''}</p><h2 id="dk-rang">{open ? 'Call them back first' : 'Nobody is waiting for a call back'}</h2></div>
            {open > 0 && <button type="button" onClick={() => onSection('rang')}>All missed calls</button>}
          </header>
          {waiting.length > 0 && (
            <div className="dk-rang">
              {waiting.slice(0, RANG_SHOWN).map(item => <RangCard key={item.id} item={item} onOpen={onOpen} onAll={() => onSection('rang')} />)}
            </div>
          )}
        </section>
      )}

      <section className="dk-section" aria-labelledby="dk-next">
        <header className="dk-section-head">
          <div><p className="dd-eyebrow">One conversation at a time</p><h2 id="dk-next">Call next</h2></div>
        </header>
        {/* List by list, in the order of the lists below: the director sees which list each specialist is on. */}
        <NextCall overview={overview} session={session} onRefresh={onRefresh} notify={notify} onOpen={onOpen} topics={lists} />
      </section>

      <section className="dk-section" aria-labelledby="dk-lists">
        <header className="dk-section-head">
          <div><p className="dd-eyebrow">Everyone to call, by reason</p><h2 id="dk-lists">Your lists</h2></div>
        </header>
        <div className="dk-tiles">
          {lists.map(key => {
            const label = listLabel(key, overview.tasks);
            const list = byList.get(key);
            const noAnswer = list ? list.done.filter(row => !row.resolved && FAILED_RESULTS.has(row.outcome)).length : 0;
            const called = list ? list.done.length - noAnswer : 0;
            const toGo = list ? list.remaining.length : 0;
            const later = list ? list.waiting : 0;
            const total = called + noAnswer + toGo + later;
            const share = (part: number) => `${total ? (part / total) * 100 : 0}%`;
            return (
              <button key={key} type="button" className={`dk-tile${total ? '' : ' empty'}${key.startsWith(TASK) ? ' task' : ''}${total && !toGo ? ' clear' : ''}`}
                onClick={() => onSection(key)}
                aria-label={`${label}: ${total} in all; ${called} called and ${noAnswer} no answer today, ${toGo} still to call${later ? `, ${later} not due yet` : ''}`}>
                <span className="dk-tile-head"><span>{label}</span>{key.startsWith(TASK) && <small>Covering</small>}</span>
                <span className="dk-tile-total"><b>{total}</b><small>in all</small></span>
                <span className="dk-tile-bar" aria-hidden="true">
                  <i className="called" style={{ width: share(called) }} /><i className="missed" style={{ width: share(noAnswer) }} />
                  <i className="togo" style={{ width: share(toGo) }} />
                </span>
                <span className="dk-tile-counts">
                  <span className="called"><b>{called}</b> called</span>
                  <span className="missed"><b>{noAnswer}</b> no answer</span>
                  <span className="togo"><b>{toGo}</b> to go</span>
                </span>
                {later > 0 && <small className="dk-tile-later">{later} not due yet</small>}
              </button>
            );
          })}
        </div>
      </section>
    </div>
  );
}
