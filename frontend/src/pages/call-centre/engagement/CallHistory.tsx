import { useEffect, useState } from 'react';
import { api, londonDay, post, useCallCentre } from '../api';
import type { CallRating } from '../api';
import { RatingTag } from './CallReview';
import { PageNumbers } from './MonthlyHistory';
import TranscriptPanel from './TranscriptPanel';
import { duration, human, when } from './model';
import '../styles/monthly-history.css';
import '../styles/call-history.css';

type Result = 'answered' | 'missed' | 'rejected' | 'voicemail' | 'no_answer' | 'cut_off';
type Party = { kind: 'learner' | 'unknown' | 'internal'; name: string; email: string; role: string };
type Recording = { id: number; transcript: string; duration_seconds: number | null; rating: CallRating | null };
type HistoryCall = {
  id: number; started_at: string; ended_at: string | null; direction: 'inbound' | 'outbound'; result: Result; zoom_result: string;
  duration_seconds: number | null; account: string; number: string; line: string; line_label: string;
  agent: { id: number; name: string } | null; in_system: boolean; party: Party; recordings: Recording[];
  voicemail: { id: number; duration_seconds: number | null; transcript_status: string; transcript: string; analysed: boolean } | null;
};
type History = {
  from: string; to: string; page: number; page_size: number; total: number;
  summary: { counts: Record<Result, number>; calls: number; talk_seconds: number };
  calls: HistoryCall[]; agents: { id: number; display_name: string; active: boolean; number: string }[];
  rejected_ready: boolean;
  sync: { account: string; label: string; last_success_at: string | null; covered_through: string | null; error: string }[];
};
type VoicemailReading = {
  caller_kind: string; caller_said_name: string; reason: string; request: string; callback_requested: boolean; callback_number: string;
  urgency: 'high' | 'normal' | 'low'; sentiment: string; summary: string; confidence: number;
};
type VoicemailDetail = {
  id: number; transcript_status: string; transcript: string; ai_enabled: boolean;
  ai: { state: 'ready' | 'error'; result: VoicemailReading | null; error: string; analysed_at: string } | null;
};

const RESULT_LABELS: Record<Result, string> = {
  answered: 'Answered', missed: 'Missed', rejected: 'Rejected', voicemail: 'Voicemail', no_answer: 'Not answered', cut_off: 'Cut off',
};
const RESULT_HELP: Record<Result, string> = {
  answered: 'Someone spoke: an incoming call picked up, or an outgoing call answered for 10 seconds or more.',
  missed: 'An incoming call nobody answered, and no voicemail was left.',
  rejected: 'An incoming call someone it rang declined (from Zoom’s live events).',
  voicemail: 'An incoming call that left a voicemail, or an outgoing call a voicemail picked up.',
  no_answer: 'An outgoing call that was not picked up.',
  cut_off: 'An outgoing call answered for under 10 seconds: usually a voicemail or the learner hanging up at once.',
};
const RESULT_TONES: Record<Result, string> = { answered: 'green', missed: 'red', rejected: 'red', voicemail: 'amber', no_answer: '', cut_off: 'amber' };
const PARTIES: [string, string][] = [['', 'Everyone'], ['learner', 'Saved learners'], ['unknown', 'Not a saved learner'], ['internal', 'The team’s own numbers']];
const CALLER_KINDS: Record<string, string> = {
  learner: 'A learner', line_manager: 'A line manager', enquiry: 'An enquiry', employer: 'An employer', supplier: 'A sales or service call',
  other: 'Someone else', unclear: 'Not clear who',
};
const URGENCY: Record<string, [string, string]> = { high: ['Urgent', 'red'], normal: ['Normal', 'amber'], low: ['No action needed', 'green'] };

function shiftDay(day: string, days: number) {
  const date = new Date(`${day}T12:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

function partyLabel(party: Party) {
  if (party.kind === 'learner') return party.role === 'line_manager' ? 'Line manager' : 'Saved learner';
  return party.kind === 'internal' ? 'The team' : 'Not a saved learner';
}

/** A voicemail: its audio, Zoom's transcript and the AI's reading of it (loaded when opened). */
function VoicemailPanel({ voicemail, who }: { voicemail: NonNullable<HistoryCall['voicemail']>; who: string }) {
  const [data, setData] = useState<VoicemailDetail | null>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    const controller = new AbortController();
    api<VoicemailDetail>(`zoom-history/voicemails/${voicemail.id}/`, { signal: controller.signal })
      .then(setData)
      .catch(failure => { if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : 'The voicemail could not load.'); });
    return () => controller.abort();
  }, [voicemail.id]);
  const reading = data?.ai?.state === 'ready' ? data.ai.result : null;
  return (
    <div className="ch-voicemail">
      <div className="cl-player">
        <small>Voicemail{voicemail.duration_seconds ? ` · ${duration(voicemail.duration_seconds)}` : ''}</small>
        <audio controls preload="none" src={`/api/callcentre/voicemails/${voicemail.id}/audio/`} aria-label={`Voicemail from ${who}`} />
      </div>
      {error && <p className="ec-status danger" role="alert">{error}</p>}
      {!data && !error && <p role="status" className="ec-muted">Loading the voicemail…</p>}
      {data && (reading ? (
        <div className="ec-alert ec-success">
          <p><strong>AI reading of the voicemail</strong> <span className={`ec-tag ${URGENCY[reading.urgency][1]}`}>{URGENCY[reading.urgency][0]}</span>
            {reading.callback_requested && <span className="ec-tag">Asks for a call back</span>}</p>
          <p>{reading.summary}</p>
          <dl className="ch-facts">
            <dt>Who</dt><dd>{CALLER_KINDS[reading.caller_kind] || human(reading.caller_kind)}{reading.caller_said_name ? ` · says they are ${reading.caller_said_name}` : ''}</dd>
            {reading.reason && <><dt>Why they rang</dt><dd>{reading.reason}</dd></>}
            {reading.request && <><dt>What they want</dt><dd>{reading.request}</dd></>}
            {reading.callback_number && <><dt>Number they gave</dt><dd>{reading.callback_number}</dd></>}
          </dl>
          <p className="ec-muted">AI findings are a guide; listen to the voicemail before acting on it.</p>
        </div>
      ) : (
        <p className="ec-muted">AI reading: {data.ai?.state === 'error' ? data.ai.error
          : !data.ai_enabled ? 'AI analysis is switched off on this server.'
            : data.transcript_status === 'ready' ? 'waiting: the worker reads new voicemails every few minutes.' : 'waits for the transcript.'}</p>
      ))}
      {data && (
        <details className="cl-transcript">
          <summary>Voicemail transcript <small>{data.transcript_status === 'ready' ? 'Ready' : human(data.transcript_status)}</small></summary>
          {data.transcript ? <pre>{data.transcript}</pre> : <p className="ec-muted">Zoom has no transcript of this voicemail (yet).</p>}
        </details>
      )}
    </div>
  );
}

function HistoryRow({ call }: { call: HistoryCall }) {
  const [open, setOpen] = useState(false);
  const who = call.party.name || call.number || 'Unknown number';
  const rating = call.recordings.map(item => item.rating).find(Boolean) || null;
  const id = `history-call-${call.id}`;
  const incoming = call.direction === 'inbound';
  return (
    <article className={`cl-call${open ? ' open' : ''}`} aria-label={`${incoming ? 'Call from' : 'Call to'} ${who}`}>
      <div className="cl-head">
        <button type="button" className="cl-toggle" aria-expanded={open} aria-controls={id} onClick={() => setOpen(value => !value)}>
          <span className="cl-chevron" aria-hidden="true">›</span>
          <span className="cl-who">
            <time dateTime={call.started_at}>{when(call.started_at)} · {incoming ? '↙ Incoming' : '↗ Outgoing'}{call.agent ? ` · ${call.agent.name}` : ''}</time>
            <strong>{who}</strong>
            <small>{call.party.name ? `${call.number} · ` : ''}{partyLabel(call.party)} · {incoming ? 'to' : 'from'} {call.line_label || call.line || 'a team line'}</small>
          </span>
          <span className="cl-result">
            <span className={`ec-tag ${RESULT_TONES[call.result]}`} title={RESULT_HELP[call.result]}>
              {RESULT_LABELS[call.result]}{call.result === 'answered' && call.duration_seconds ? ` · ${duration(call.duration_seconds)}` : ''}</span>
            {call.recordings.length > 0 && call.result === 'answered' && <RatingTag rating={rating} />}
            {call.voicemail && call.voicemail.analysed && <span className="ec-tag">Voicemail read by AI</span>}
          </span>
        </button>
        <div className="cl-player">
          {call.recordings.length
            ? <audio controls preload="none" src={`/api/zoom/recordings/${call.recordings[0].id}/audio/`} aria-label={`Recording of the call with ${who}`} />
            : call.voicemail
              ? <audio controls preload="none" src={`/api/callcentre/voicemails/${call.voicemail.id}/audio/`} aria-label={`Voicemail from ${who}`} />
              : <small>{call.result === 'answered' ? 'No recording' : '—'}</small>}
        </div>
      </div>
      {open && (
        <div className="cl-body" id={id}>
          <div className="cl-facts">
            <span>{call.number || 'No number'}</span>
            {call.party.email && <span>{call.party.email}</span>}
            <span>Line {call.line || 'unknown'}{call.line_label ? ` (${call.line_label})` : ''}</span>
            <span>{call.in_system ? 'Started with Call in the Communication Centre' : 'Made or taken in the Zoom app'}</span>
            {call.zoom_result && <span>Zoom: {human(call.zoom_result)}</span>}
            {call.ended_at && <span>Ended {when(call.ended_at)}</span>}
          </div>
          {call.recordings.slice(1).map((item, index) => (
            <div key={item.id} className="cl-player cl-more">
              <small>Recording {index + 2}</small>
              <audio controls preload="none" src={`/api/zoom/recordings/${item.id}/audio/`} aria-label={`Recording ${index + 2} of the call with ${who}`} />
            </div>
          ))}
          {call.recordings.map((item, index) => (
            <TranscriptPanel key={item.id} recordingId={item.id} state={item.transcript}
              label={call.recordings.length > 1 ? `Transcript and AI review · recording ${index + 1}` : 'Transcript and AI review'} />
          ))}
          {call.voicemail && <VoicemailPanel voicemail={call.voicemail} who={who} />}
          {!call.recordings.length && !call.voicemail && (
            <p className="ec-muted">{call.result === 'answered'
              ? 'Zoom kept no recording of this call (automatic recording is off for this number, or Zoom has not sent it yet).'
              : 'Nobody spoke, so there is no recording or transcript.'}</p>
          )}
        </div>
      )}
    </article>
  );
}

/** Director page: every call on the team's Zoom accounts, as in Zoom's own call history (calls made in the Zoom app
 * included), filtered by date, specialist, who the call was with, direction and result. Answered calls carry their
 * recording, transcript and AI review; voicemails their audio, transcript and the AI's reading. */
export default function CallHistory({ csrf, notify }: { csrf: string; notify: (message: string, error?: boolean) => void }) {
  const today = londonDay();
  const [from, setFrom] = useState(today);
  const [to, setTo] = useState(today);
  const [agent, setAgent] = useState('');
  const [party, setParty] = useState('');
  const [direction, setDirection] = useState('');
  const [result, setResult] = useState('');
  const [typed, setTyped] = useState('');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [syncing, setSyncing] = useState(false);
  useEffect(() => {
    const timer = window.setTimeout(() => { setSearch(typed.trim()); setPage(1); }, 400);
    return () => window.clearTimeout(timer);
  }, [typed]);
  const params = new URLSearchParams({ from, to, page: String(page) });
  Object.entries({ agent_id: agent, party, direction, result, q: search }).forEach(([key, value]) => { if (value) params.set(key, value); });
  const { data, error, loading, refresh } = useCallCentre<History>(`zoom-history/?${params}`);
  const change = (set: (value: string) => void) => (value: string) => { set(value); setPage(1); };
  const range = (start: string, end: string) => { setFrom(start); setTo(end); setPage(1); };

  async function fetchFromZoom() {
    setSyncing(true);
    try {
      const answer = await post<{ queued: boolean }>('call-sync/', csrf, {});
      notify(answer.queued ? 'Asked Zoom for the newest calls: they appear here within a minute. Refresh to see them.'
        : 'Zoom was asked for the newest calls a moment ago; refresh in a minute.');
    } catch (failure) {
      notify(failure instanceof Error ? failure.message : 'Zoom could not be asked for new calls.', true);
    } finally {
      setSyncing(false);
    }
  }

  const counts = data?.summary.counts;
  const filters = [agent, party, direction, result, search].filter(Boolean).length;
  return (
    <section className="ed-history ch" aria-label="Zoom call history">
      <section className="ec-card">
        <div className="ec-head">
          <div>
            <h2>Zoom call history</h2>
            <p className="ec-muted">Every call on the team’s Zoom numbers, as Zoom lists them: calls made with Call here and calls made or
              taken straight in the Zoom app. Open a call for its recording, transcript and AI review, or a voicemail’s audio, transcript and AI reading.</p>
          </div>
          <div className="ec-buttons">
            <button type="button" onClick={refresh} disabled={loading}>{loading ? 'Loading…' : 'Refresh'}</button>
            <button type="button" onClick={fetchFromZoom} disabled={syncing}>{syncing ? 'Asking Zoom…' : 'Get new calls from Zoom'}</button>
          </div>
        </div>
        <div className="ch-filters">
          <div className="ch-dates">
            <label>From<input type="date" value={from} max={to} onChange={event => event.target.value && range(event.target.value, to)} /></label>
            <label>To<input type="date" value={to} min={from} max={today} onChange={event => event.target.value && range(from, event.target.value)} /></label>
            <div className="ec-buttons ch-quick" aria-label="Quick periods">
              <button type="button" className={from === today && to === today ? 'primary' : ''} onClick={() => range(today, today)}>Today</button>
              <button type="button" className={from === shiftDay(today, -1) && to === from ? 'primary' : ''}
                onClick={() => range(shiftDay(today, -1), shiftDay(today, -1))}>Yesterday</button>
              <button type="button" className={from === shiftDay(today, -6) && to === today ? 'primary' : ''} onClick={() => range(shiftDay(today, -6), today)}>Last 7 days</button>
              <button type="button" className={from === shiftDay(today, -29) && to === today ? 'primary' : ''} onClick={() => range(shiftDay(today, -29), today)}>Last 30 days</button>
            </div>
          </div>
          <div className="ch-selects">
            <label>Specialist
              <select value={agent} onChange={event => change(setAgent)(event.target.value)}>
                <option value="">Everyone</option>
                {(data?.agents || []).map(item => (
                  <option key={item.id} value={item.id}>{item.display_name}{item.active ? '' : ' (inactive)'}{item.number ? ` · ${item.number}` : ''}</option>
                ))}
              </select>
            </label>
            <label>With
              <select value={party} onChange={event => change(setParty)(event.target.value)}>
                {PARTIES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </label>
            <label>Direction
              <select value={direction} onChange={event => change(setDirection)(event.target.value)}>
                <option value="">Incoming and outgoing</option><option value="inbound">Incoming</option><option value="outbound">Outgoing</option>
              </select>
            </label>
            <label>Search
              <input type="search" value={typed} placeholder="Number, or a learner’s name or email" onChange={event => setTyped(event.target.value)} />
            </label>
            {filters > 0 && (
              <button type="button" className="ch-clear" onClick={() => { setAgent(''); setParty(''); setDirection(''); setResult(''); setTyped(''); setSearch(''); setPage(1); }}>
                Clear filters</button>
            )}
          </div>
          <div className="ch-results" role="group" aria-label="Call result">
            <button type="button" className={result === '' ? 'primary' : ''} aria-pressed={result === ''} onClick={() => change(setResult)('')}>
              All <b>{data?.summary.calls ?? '…'}</b></button>
            {(Object.keys(RESULT_LABELS) as Result[]).map(key => (
              <button key={key} type="button" title={RESULT_HELP[key]} className={result === key ? 'primary' : ''} aria-pressed={result === key}
                onClick={() => change(setResult)(result === key ? '' : key)}>
                {RESULT_LABELS[key]} <b>{counts ? counts[key] : '…'}</b></button>
            ))}
          </div>
        </div>
        {data && !data.rejected_ready && (
          <p className="ec-muted">Rejected calls show as Missed until docs/callcentre-port/call_history.sql has run; from then on Zoom’s live events tell them apart.</p>
        )}
        {data && (
          <p className="ec-muted ch-sync">
            {data.sync.map(item => `${item.label}: read from Zoom ${item.last_success_at ? when(item.last_success_at) : 'never'}${item.error ? ` (${item.error})` : ''}`).join(' · ')}
            {data.summary.talk_seconds > 0 && ` · ${duration(data.summary.talk_seconds)} of answered talk time in this list`}
          </p>
        )}
      </section>
      {error && <div className="ec-alert" role="alert"><p>{error}</p><button type="button" onClick={refresh}>Retry</button></div>}
      {loading && !data && <p role="status">Loading the call history…</p>}
      {data && (
        <section className="ec-card">
          <p className="ec-muted">{data.total} {data.total === 1 ? 'call' : 'calls'}{result ? ` · ${RESULT_LABELS[result as Result].toLowerCase()}` : ''}, newest first.</p>
          <div className="cl-list">
            {data.calls.map(call => <HistoryRow key={call.id} call={call} />)}
            {!data.calls.length && <p>No calls match these filters.</p>}
          </div>
          <PageNumbers page={page} total={Math.max(1, Math.ceil(data.total / data.page_size))} disabled={loading} onPage={setPage} />
        </section>
      )}
    </section>
  );
}
