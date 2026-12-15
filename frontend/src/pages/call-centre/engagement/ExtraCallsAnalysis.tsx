import { useState } from 'react';
import type { CallRating } from '../api';
import { RatingTag } from './CallReview';
import TranscriptPanel from './TranscriptPanel';
import { callResult, duration, human, when } from './model';
import '../styles/call-history.css';

// The shapes request_analysis.py sends with a list's Results (requests/lists/?key=).
export type Question = { id: string; question: string; type: 'yes_no' | 'scale' | 'choice' | 'text'; options: string[] };
type Answer = { id: string; answered: boolean; value: string | number | null; answer: string; quote: string };
type Person = { name: string; role: string; sentiment: Sentiment; score: number | null; praise: string[]; concerns: string[]; quote: string };
type Problem = { theme: string; detail: string; severity: 'low' | 'medium' | 'high'; status: 'resolved' | 'still_open' | 'unclear'; quote: string };
type Sentiment = 'positive' | 'mixed' | 'neutral' | 'negative';
export type Reading = {
  conversation: 'reached' | 'wrong_person' | 'not_reached'; purpose_discussed: 'fully' | 'partly' | 'not_discussed';
  answers: Answer[]; satisfaction: number | null; sentiment: Sentiment; people: Person[]; problems: Problem[]; actions: string[];
  follow_up: boolean; follow_up_reason: string; summary: string; confidence: number;
};
type Cited = { title: string; detail: string; case_ids: number[]; priority?: 'high' | 'medium' | 'low' };
type QuestionFigures = Question & { answered: number; counts?: Record<string, number>; average?: number | null;
  answers: { case_id: number; answer: string; quote: string }[] };
type PersonFigures = { name: string; role: string; learners: number; case_ids: number[]; average: number | null; scored: number;
  sentiments: Record<Sentiment, number>; praise: { case_id: number; point: string }[]; concerns: { case_id: number; point: string }[];
  quotes: { case_id: number; quote: string; sentiment: Sentiment }[] };
type Figures = {
  learners: number; called: number; answered: number; analysed: number; reached: number;
  satisfaction: { average: number | null; count: number; counts: Record<string, number> };
  sentiments: Record<Sentiment, number>; discussed: Record<string, number>; follow_up: number[];
  questions: QuestionFigures[]; people: PersonFigures[];
  problems: { theme: string; label: string; learners: number; open: number; serious: number; items: ({ case_id: number } & Problem)[] }[];
};
export type Analysis = {
  ai_enabled: boolean; state: 'ready' | 'not_set_up'; message?: string; requested: boolean; waiting: number; last_error: string;
  form: { questions: Question[]; made_at: string } | { error: string } | null;
  readings: Record<string, { state: 'ready'; result: Reading; current: boolean; read_at: string } | { state: 'error'; error: string }>;
  figures: Figures | null;
  insight: { id: number; created_at: string; reading_count: number; requested_by: string; out_of_date: boolean; result: {
    headline: string; verdict: string; confidence: number; findings: Cited[]; problems: Cited[];
    people: { name: string; verdict: string; strengths: string[]; concerns: string[] }[]; recommendations: Cited[];
    follow_ups: { case_id: number; reason: string }[] } } | null;
};
export type ListCall = {
  id: number; started_at: string; direction: 'inbound' | 'outbound'; result: string; duration_seconds: number | null; agent: string;
  recordings: { id: number; transcript: string; duration_seconds: number | null; rating: CallRating | null }[];
};

const SENTIMENT: Record<Sentiment, [string, string]> = {
  positive: ['Positive', 'green'], mixed: ['Mixed', 'amber'], neutral: ['Neutral', ''], negative: ['Negative', 'red'],
};
const CONVERSATION: Record<Reading['conversation'], string> = { reached: 'Spoke with the learner', wrong_person: 'Someone else answered', not_reached: 'No real conversation' };
const DISCUSSED: Record<string, string> = { fully: 'Purpose covered', partly: 'Purpose partly covered', not_discussed: 'Purpose not discussed' };
const PROBLEM_STATUS: Record<Problem['status'], [string, string]> = { resolved: ['Fixed now', 'green'], still_open: ['Still a problem', 'red'], unclear: ['Not clear if fixed', 'amber'] };
const ROLE: Record<string, string> = { coach: 'Coach', tutor: 'Tutor', kbc_staff: 'College staff', employer: 'Employer', other: 'Other' };
const PRIORITY: Record<string, string> = { high: 'red', medium: 'amber', low: '' };

const stars = (value: number | null | undefined) => (value == null ? '–' : `${value} / 5`);
const answerText = (question: Question | undefined, answer: Answer) => {
  if (!answer.answered) return 'Not answered on the call';
  if (question?.type === 'yes_no') return `${answer.value === 'yes' ? 'Yes' : 'No'}${answer.answer ? ` · ${answer.answer}` : ''}`;
  if (question?.type === 'scale') return `${answer.value} / 5${answer.answer ? ` · ${answer.answer}` : ''}`;
  if (question?.type === 'choice') return `${answer.value}${answer.answer ? ` · ${answer.answer}` : ''}`;
  return answer.answer;
};

function Quote({ text }: { text: string }) {
  return text ? <small className="xc-quote">“{text}”</small> : null;
}

/** Every call made for one learner on the list: its result, the recording to play and, per recording, the transcript and
 * the AI's review of the call. */
export function LearnerCalls({ calls }: { calls: ListCall[] }) {
  if (!calls.length) return <p className="ec-muted">No call has been made for this learner yet.</p>;
  return (
    <div className="xc-calls">
      {calls.map(call => {
        const rating = call.recordings.map(item => item.rating).find(Boolean) || null;
        return (
          <div key={call.id} className="xc-call">
            <div>
              <strong>{when(call.started_at)}</strong>
              <span>{call.direction === 'inbound' ? 'The learner rang' : 'Called'} · {call.agent}</span>
              <span className={`ec-tag ${call.result === 'answered' ? 'green' : 'amber'}`}>
                {call.result === 'answered' ? `Answered${call.duration_seconds ? ` · ${duration(call.duration_seconds)}` : ''}` : callResult(call.result)}</span>
              {call.recordings.length > 0 && call.result === 'answered' && <RatingTag rating={rating} />}
            </div>
            {call.recordings.length
              ? <audio controls preload="none" src={`/api/zoom/recordings/${call.recordings[0].id}/audio/`} aria-label={`Recording of the call on ${when(call.started_at)}`} />
              : <small className="ec-muted">{call.result === 'answered' ? 'No recording yet' : 'No recording'}</small>}
            {call.recordings.map((item, index) => (
              <TranscriptPanel key={item.id} recordingId={item.id} state={item.transcript}
                label={call.recordings.length > 1 ? `Transcript and AI review · recording ${index + 1}` : 'Transcript and AI review'} />
            ))}
          </div>
        );
      })}
    </div>
  );
}

/** One learner's form, filled in by the AI from their calls: the answers, what they said about each person, the
 * problems they raised and what was agreed. */
export function LearnerReading({ reading, questions, stale }: { reading: Reading; questions: Question[]; stale: boolean }) {
  const byId = Object.fromEntries(questions.map(question => [question.id, question]));
  return (
    <div className="xc-form">
      <h4>AI form from the call{reading.answers.length > 1 || reading.people.length ? 's' : ''}{' '}
        <span className={`ec-tag ${SENTIMENT[reading.sentiment][1]}`}>{SENTIMENT[reading.sentiment][0]}</span>{' '}
        {reading.satisfaction != null && <span className="ec-tag">Satisfaction {stars(reading.satisfaction)}</span>}{' '}
        {reading.follow_up && <span className="ec-tag red">Follow up</span>}{' '}
        {stale && <span className="ec-tag amber">A newer call is waiting to be read</span>}</h4>
      <p>{reading.summary}</p>
      <small className="ec-muted">{CONVERSATION[reading.conversation]} · {DISCUSSED[reading.purpose_discussed]} · AI confidence {Math.round(reading.confidence * 100)}%</small>
      <ol>
        {reading.answers.map(answer => (
          <li key={answer.id}><strong>{byId[answer.id]?.question || answer.id}</strong>
            <span className={answer.answered ? '' : 'ec-muted'}> {answerText(byId[answer.id], answer)}</span>
            <Quote text={answer.quote} /></li>
        ))}
      </ol>
      {reading.people.length > 0 && (
        <div className="xc-people">
          {reading.people.map(person => (
            <article key={person.name} className="xc-person">
              <strong>{person.name}</strong> <small>{ROLE[person.role] || human(person.role)} · {SENTIMENT[person.sentiment][0]}{person.score != null ? ` · ${stars(person.score)}` : ''}</small>
              {person.praise.length > 0 && <ul>{person.praise.map(point => <li key={point}>+ {point}</li>)}</ul>}
              {person.concerns.length > 0 && <ul>{person.concerns.map(point => <li key={point}>− {point}</li>)}</ul>}
              <Quote text={person.quote} />
            </article>
          ))}
        </div>
      )}
      {reading.problems.length > 0 && (
        <>
          <strong>Problems raised</strong>
          <ul>{reading.problems.map(problem => (
            <li key={problem.detail}>{problem.detail} <span className={`ec-tag ${PROBLEM_STATUS[problem.status][1]}`}>{PROBLEM_STATUS[problem.status][0]}</span>
              {problem.severity === 'high' && <span className="ec-tag red">Serious</span>}<Quote text={problem.quote} /></li>
          ))}</ul>
        </>
      )}
      {reading.actions.length > 0 && <><strong>Agreed on the call</strong><ul>{reading.actions.map(action => <li key={action}>{action}</li>)}</ul></>}
      {reading.follow_up_reason && <p><strong>Why follow up:</strong> {reading.follow_up_reason}</p>}
    </div>
  );
}

function Bar({ label, value, total }: { label: string; value: number; total: number }) {
  return (
    <div className="xa-bar">
      <span>{label}</span>
      <span><i style={{ width: `${total ? Math.round((value / total) * 100) : 0}%` }} /></span>
      <b>{value}</b>
    </div>
  );
}

function Cites({ ids, nameOf, onShow }: { ids: number[]; nameOf: (id: number) => string; onShow: (id: number) => void }) {
  return (
    <span className="xa-cites">
      {ids.map(id => <button key={id} type="button" title="Show this learner’s calls and form" onClick={() => onShow(id)}>{nameOf(id)}</button>)}
    </span>
  );
}

function Points({ items, nameOf, onShow, empty }: { items: Cited[]; nameOf: (id: number) => string; onShow: (id: number) => void; empty: string }) {
  if (!items.length) return <p className="ec-muted">{empty}</p>;
  return (
    <ul className="xa-points">
      {items.map(item => (
        <li key={item.title}>
          <strong>{item.title} {item.priority && <span className={`ec-tag ${PRIORITY[item.priority]}`}>{human(item.priority)} priority</span>}</strong>
          {item.detail}
          <Cites ids={item.case_ids} nameOf={nameOf} onShow={onShow} />
        </li>
      ))}
    </ul>
  );
}

type Tab = 'answers' | 'people' | 'problems' | 'findings';

/** The list's analysis, like the Satisfaction dashboard: the figures counted from every learner's AI form (never by the
 * AI), then one of four panels at a time (the form's answers, the people learners talked about, the problems, the
 * AI's findings), each laid out across the page instead of one long column. */
export default function ExtraCallsAnalysis({ analysis, busy, onAnalyse, nameOf, onShow }: {
  analysis: Analysis; busy: boolean; onAnalyse: () => void; nameOf: (id: number) => string; onShow: (id: number) => void;
}) {
  const [tab, setTab] = useState<Tab>('answers');
  if (analysis.state === 'not_set_up') {
    return <div className="ec-alert" role="note"><strong>AI analysis not set up.</strong> {analysis.message}</div>;
  }
  const figures = analysis.figures;
  const insight = analysis.insight?.result;
  const formError = analysis.form && 'error' in analysis.form ? analysis.form.error : '';
  const verdicts = Object.fromEntries((insight?.people || []).map(person => [person.name.toLowerCase(), person]));
  const status = !analysis.ai_enabled ? 'AI analysis is switched off on this server.'
    : analysis.requested ? 'A new analysis was asked for: it starts within a minute.'
      : analysis.waiting ? `${analysis.waiting} learner${analysis.waiting === 1 ? '’s calls are' : 's’ calls are'} waiting to be read (about every 5 minutes).`
        : '';
  const tabs: [Tab, string][] = figures ? [
    ['answers', `The form (${figures.questions.length} questions)`],
    ['people', `People (${figures.people.length})`],
    ['problems', `Problems (${figures.problems.length})`],
    ...(insight ? [['findings', 'Findings and next steps'] as [Tab, string]] : []),
  ] : [];
  const current = tabs.some(([key]) => key === tab) ? tab : 'answers';
  return (
    <section className="xa" aria-label="AI analysis of this list">
      <div className="xa-head">
        <div>
          {insight && analysis.insight ? (
            <div className="xa-verdict">
              <strong>{insight.headline}</strong>
              <p>{insight.verdict}</p>
              <small className="ec-muted">From {analysis.insight.reading_count} learners’ calls, {when(analysis.insight.created_at)}
                {analysis.insight.requested_by ? `, asked by ${analysis.insight.requested_by}` : ''}. AI confidence {Math.round(insight.confidence * 100)}%.
                {analysis.insight.out_of_date ? ' New calls since: it is analysed again within 30 minutes.' : ''}</small>
            </div>
          ) : (
            <p className="ec-muted">The AI reads each answered call’s transcript and fills in the form for that learner from what was actually said.
              The figures below are counted from those forms.</p>
          )}
          {status && <p className="ec-muted" role="status">{status}</p>}
          {(formError || analysis.last_error) && <p className="ec-status danger" role="alert">{formError || analysis.last_error}</p>}
        </div>
        {analysis.ai_enabled && (
          <button type="button" className="primary" disabled={busy || analysis.requested} onClick={onAnalyse}>
            {busy ? 'Asking…' : insight ? 'Analyse again now' : 'Analyse now'}</button>
        )}
      </div>

      {figures && (
        <div className="ed-log-totals xa-figures">
          <article><span>Spoke with</span><strong>{figures.reached}</strong><small>of {figures.learners} learners · {figures.analysed} calls read</small></article>
          <article><span>Satisfaction</span><strong>{figures.satisfaction.average ?? '–'}</strong><small>out of 5 · {figures.satisfaction.count} gave a view</small></article>
          <article><span>Positive</span><strong>{figures.sentiments.positive}</strong><small>{figures.sentiments.mixed} mixed · {figures.sentiments.negative} negative</small></article>
          <article><span>To follow up</span><strong>{figures.follow_up.length}</strong><small>Someone should act or call back</small></article>
        </div>
      )}
      {!figures && analysis.ai_enabled && !formError && (
        <p className="ec-muted">No call on this list has been read yet. The AI reads a call once Zoom’s transcript of it is ready.</p>
      )}

      {figures && (
        <>
          <div className="xa-tabs" role="tablist" aria-label="Parts of the analysis">
            {tabs.map(([key, label]) => (
              <button key={key} type="button" role="tab" aria-selected={current === key} onClick={() => setTab(key)}>{label}</button>
            ))}
          </div>
          <div className="xa-panel" role="tabpanel">
            {current === 'answers' && (
              <div className="xa-cards">
                {figures.questions.map(question => (
                  <article key={question.id} className="xa-card">
                    <header><strong>{question.question}</strong><small>{question.answered} answered
                      {question.type === 'scale' && question.average != null ? `, average ${question.average} / 5` : ''}</small></header>
                    {question.counts && Object.entries(question.counts).map(([label, value]) => (
                      <Bar key={label} label={question.type === 'yes_no' ? (label === 'yes' ? 'Yes' : 'No') : question.type === 'scale' ? `${label} / 5` : label}
                        value={value} total={question.answered} />
                    ))}
                    {question.type === 'text' && (
                      <ul>{question.answers.slice(0, 6).map(item => <li key={item.case_id}>{item.answer} <Cites ids={[item.case_id]} nameOf={nameOf} onShow={onShow} /></li>)}</ul>
                    )}
                  </article>
                ))}
              </div>
            )}

            {current === 'people' && (!figures.people.length ? <p className="ec-muted">No learner gave a view about a particular person.</p> : (
              <div className="xa-cards">
                {figures.people.map(person => {
                  const verdict = verdicts[person.name.toLowerCase()];
                  const strengths = verdict?.strengths.length ? verdict.strengths : person.praise.slice(0, 4).map(item => item.point);
                  const concerns = verdict?.concerns.length ? verdict.concerns : person.concerns.slice(0, 4).map(item => item.point);
                  return (
                    <article key={person.name} className="xa-card">
                      <header><strong>{person.name}</strong>
                        <small>{ROLE[person.role] || human(person.role)}, {person.learners} learner{person.learners === 1 ? '' : 's'}
                          {person.average != null ? `, ${person.average} / 5 (${person.scored} rated)` : ''}</small></header>
                      <div className="xa-split" aria-label="How learners spoke about them">
                        {(['positive', 'mixed', 'negative'] as Sentiment[]).map(key => person.sentiments[key] > 0 && (
                          <span key={key} className={`xa-split-${key}`} style={{ flexGrow: person.sentiments[key] }}>{person.sentiments[key]} {SENTIMENT[key][0].toLowerCase()}</span>
                        ))}
                      </div>
                      {verdict && <p>{verdict.verdict}</p>}
                      {strengths.length > 0 && <ul className="xa-plus">{strengths.map(point => <li key={point}>{point}</li>)}</ul>}
                      {concerns.length > 0 && <ul className="xa-minus">{concerns.map(point => <li key={point}>{point}</li>)}</ul>}
                      {person.quotes.slice(0, 1).map(item => <Quote key={`${item.case_id}-${item.quote}`} text={item.quote} />)}
                      <Cites ids={person.case_ids} nameOf={nameOf} onShow={onShow} />
                    </article>
                  );
                })}
              </div>
            ))}

            {current === 'problems' && (
              <div className="xa-cards">
                {!figures.problems.length && <p className="ec-muted">No learner raised a problem.</p>}
                {figures.problems.map(row => (
                  <article key={row.theme} className="xa-card">
                    <header><strong>{row.label}</strong><small>{row.learners} learner{row.learners === 1 ? '' : 's'}, {row.open} not fixed{row.serious ? `, ${row.serious} serious` : ''}</small></header>
                    <ul>{row.items.slice(0, 5).map(item => (
                      <li key={`${item.case_id}-${item.detail}`}>{item.detail} <span className={`ec-tag ${PROBLEM_STATUS[item.status][1]}`}>{PROBLEM_STATUS[item.status][0]}</span>
                        <Cites ids={[item.case_id]} nameOf={nameOf} onShow={onShow} /></li>
                    ))}</ul>
                  </article>
                ))}
                {insight && insight.problems.length > 0 && (
                  <article className="xa-card xa-card-ai">
                    <header><strong>What the AI says still does not work</strong></header>
                    <Points items={insight.problems} nameOf={nameOf} onShow={onShow} empty="" />
                  </article>
                )}
              </div>
            )}

            {current === 'findings' && insight && (
              <div className="xa-columns">
                <article className="xa-card">
                  <header><strong>Main findings</strong></header>
                  <Points items={insight.findings} nameOf={nameOf} onShow={onShow} empty="No findings." />
                </article>
                <article className="xa-card">
                  <header><strong>Recommendations</strong></header>
                  <Points items={insight.recommendations} nameOf={nameOf} onShow={onShow} empty="No recommendations." />
                </article>
                {insight.follow_ups.length > 0 && (
                  <article className="xa-card">
                    <header><strong>Learners to contact</strong><small>{insight.follow_ups.length}</small></header>
                    <ul className="xa-points">{insight.follow_ups.map(item => (
                      <li key={item.case_id}><Cites ids={[item.case_id]} nameOf={nameOf} onShow={onShow} /> {item.reason}</li>
                    ))}</ul>
                  </article>
                )}
              </div>
            )}
          </div>
        </>
      )}
      <p className="ec-muted xa-foot">AI findings are a guide built from automatic transcripts: listen to the call before acting on one learner’s answer.</p>
    </section>
  );
}
