import { useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { post, useCallCentre } from '../api';
import Dialog from './Dialog';
import { csvText, downloadBlob, when } from './model';
import '../styles/satisfaction.css';

type About = 'coach' | 'college' | 'employer' | 'learner';
type TextField = 'feedback' | 'issue' | 'action';
/** One praise or concern the AI read in a review; `at` is where its words are in the review (absent: not found word for word). */
type Point = { theme: string; point: string; severity?: 'low' | 'medium' | 'high'; about?: About;
  at?: { field: TextField; start: number; end: number } | null };
type Sentiment = 'positive' | 'mixed' | 'neutral' | 'negative';
/** What the AI heard on the call the review was given on, next to the typed feedback: always shown as the AI's. */
type CallPoint = { theme: string; point: string; about: About; person: string; quote: string; severity?: 'low' | 'medium' | 'high' };
type AreaKey = 'tutor' | 'coach' | 'curriculum' | 'lms';
type AreaState = Sentiment | 'not_discussed';
type CallReading = {
  areas: Record<AreaKey, { state: AreaState; point: string; quote: string }>;
  asked: boolean; score_said: number | null; score_heard: number | null; sentiment: Sentiment; summary: string; confidence: number;
  praise: CallPoint[]; concerns: CallPoint[]; missed: { point: string; quote: string }[];
  people: { name: string; role: string; sentiment: Sentiment; praise: string[]; concerns: string[]; quote: string }[];
  mismatches: { field: string; detail: string }[]; actions: string[]; follow_up: boolean; follow_up_reason: string;
};
type Review = {
  id: number; case_id: number; learner_name: string; learner_email: string; programme: string; coach: string; organisation: string;
  score: number; feedback: string; issue: string; action: string; completed_at: string;
  /** The learner's form since it asks about each area: null for a review on the older form (issue, action). */
  parts?: { note: string; tutor: string; coach: string; curriculum: string; tutor_rating: number | null; coach_rating: number | null;
    curriculum_rating?: number | null } | null;
  issue_raised: boolean; action_agreed: boolean; without_call: boolean; call_flagged: boolean;
  ai: { sentiment: Sentiment; summary: string; follow_up: boolean; praise: Point[]; concerns: Point[] } | null;
  call: CallReading | null;
};
type Figures = {
  reviews: number; learners: number; average: number | null; median: number | null; margin: number | null;
  distribution: Record<string, number>; satisfied: number; neutral: number; dissatisfied: number;
  satisfied_pct: number | null; dissatisfied_pct: number | null; issues_raised: number; issues_pct: number | null; actions_agreed: number;
};
type Group = { name: string; reviews: number; average: number; dissatisfied: number; issues_raised: number; enough: boolean };
type Theme = { theme: string; label: string; praise: number; concerns: number; serious: number };
type Finding = { title: string; detail: string; review_ids: number[]; count: number; priority?: 'high' | 'medium' | 'low' };
type CoachJudgement = {
  state: 'ready' | 'error' | 'too_few'; reviews: number; verdict?: string; confidence?: number; dropped?: number;
  strengths?: Finding[]; weaknesses?: Finding[]; not_the_coach?: Finding[];
};
/** Figures from what learners said about one subject (call_feedback.summary): their 1-5 ratings, and with the AI's
 * reading of what they said where they gave none. */
type SubjectSummary = {
  count: number; rated: number; ai_scored: number; rating: number | null; score: number | null;
  distribution: Record<string, number>; declined: number;
};
type FeedbackSubject = 'tutor' | 'coach' | 'lms';
/** One thing a learner said about their tutor, coach or the LMS: a case's question on a call, or their review's. */
type FeedbackItem = {
  key: string; source: 'case' | 'review'; subject: FeedbackSubject; rating: number | null; text: string; declined: boolean;
  at: string; by: string; learner_name: string; learner_email: string; coach: string; programme: string;
  cases: { id: number; kind: string; module: string }[]; review_id?: number;
  ai?: { state: Sentiment; point: string; rating_said?: number | null; missed?: string[]; mismatch?: string; asked?: boolean } | null; score: number | null; scored_by: 'rated' | 'ai' | null;
};
type CoachProfile = {
  name: string; reviews: number; learners: number; average: number | null; margin: number | null; median: number | null;
  distribution: Record<string, number>; satisfied_pct: number; dissatisfied: number; issues_raised: number;
  coach_praise: number; coach_concerns: number; themes: Theme[]; review_ids: number[]; ai: CoachJudgement | null | undefined;
  /** From feedback about the coach only: never the learners' score for their whole course. */
  about_coach: SubjectSummary | null;
};
/** Which points of a review to show and highlight: praise or concerns, of one theme, about the coach or not. */
type Pick = { kind: 'praise' | 'concerns'; theme?: string; about?: 'coach' | 'not_coach' };
/** The reviews behind a number or an AI point, opened in a window. */
type Lens = { title: string; note?: string; ids: number[]; pick?: Pick };
type Insight = {
  id: number; state: 'ready' | 'error'; created_at: string; model: string; review_count: number; requested_by: string; error: string;
  up_to_date: boolean; headline?: string; verdict?: string; confidence?: number; dropped?: number;
  common_issues?: Finding[]; strengths?: Finding[]; weaknesses?: Finding[]; recommendations?: Finding[];
  watch_list?: { review_id: number; reason: string; case_id: number; learner_name: string; score: number }[];
  coaches?: Record<string, CoachJudgement>;
};
type Dashboard = {
  period: string; generated_at: string; first_review_at: string | null;
  figures: Figures; all_time: Figures;
  months: { month: string; reviews: number; average: number; satisfied_pct: number; dissatisfied: number; issues_raised: number }[];
  programmes: Group[]; coaches: Group[]; coach_profiles: CoachProfile[]; coach_min: number;
  call_feedback?: { subjects: Record<FeedbackSubject, SubjectSummary>; items: FeedbackItem[] };
  coverage: {
    done_this_quarter: number; closed_this_quarter: number; remaining: number; overdue: number; first_review: number;
    not_eligible: number; coverage_pct: number | null; closed_reasons: { reason: string; label: string; count: number }[];
  };
  sentiments: Record<Sentiment, number>; themes: Theme[]; concern_themes: Theme[];
  /** Per area asked about on the calls, from the AI's reading of them: how many learners spoke of it, and how. */
  areas?: Record<AreaKey, Record<AreaState, number>>;
  quality: { without_call: number; call_flagged: number; enriched?: number; not_asked?: number; mismatched?: number; call_follow_up?: number };
  themes_known: Record<string, string>;
  ai: { enabled: boolean; set_up: boolean; read?: number; failed?: number; calls?: { set_up: boolean; read: number; failed: number }; total?: number; running?: boolean; requested?: boolean;
    insight?: Insight | null; failure?: Insight | null };
  reviews: Review[];
};
type Filters = { query: string; score: string; sentiment: string; theme: string; only: string };

const TABS: [string, string][] = [['overview', 'Overview'], ['ai', 'AI analysis'], ['coaches', 'Coaches'], ['feedback', 'Tutor, coach & LMS'], ['reviews', 'Reviews'],
  ['groups', 'Programmes'], ['coverage', 'Coverage']];
const FIELD_LABEL: Record<TextField, string> = { feedback: 'Feedback', issue: 'Issue raised', action: 'Agreed action' };
const ABOUT_LABEL: Record<About, string> = { coach: 'about the coach', college: 'about the college', employer: 'about the employer', learner: 'about their own situation' };
const PERIODS: [string, string][] = [['all', 'All time'], ['365', '12 months'], ['90', '3 months'], ['30', '30 days']];
const DAYS: Record<string, number | null> = { all: null, 365: 365, 90: 90, 30: 30 };
// A diverging scale (validated): dissatisfied red, a grey midpoint at 3, satisfied teal.
const SCORE_COLOUR = ['', '#8f3341', '#c4707a', '#aaa3b5', '#5aa29c', '#1b6869'];
const SENTIMENTS: [Sentiment, string, string][] = [['positive', 'Positive', '#1b6869'], ['mixed', 'Mixed', '#c4707a'],
  ['neutral', 'Neutral', '#aaa3b5'], ['negative', 'Negative', '#8f3341']];
const SENTIMENT_LABEL = Object.fromEntries(SENTIMENTS.map(([key, label]) => [key, label])) as Record<Sentiment, string>;
const NO_FILTERS: Filters = { query: '', score: '', sentiment: '', theme: '', only: '' };
const ONLY: [string, string][] = [['low', 'Scored 3 or lower'], ['issue', 'Issue raised'], ['action', 'Action agreed'],
  ['follow', 'AI says follow up'], ['check', 'Call to check'], ['heard', 'AI added from the call'],
  ['not_asked', 'Satisfaction not asked'], ['mismatch', 'Form disagrees with the call']];
const INK = '#66677b';
const GRID = '#ece9f2';
const axis = { stroke: INK, fontSize: 12, tickLine: false, axisLine: { stroke: GRID } };
const tooltip = {
  contentStyle: { borderRadius: 8, border: '1px solid #e4e3ec', boxShadow: '0 6px 18px rgba(41,22,61,.12)', fontSize: 13 },
  labelStyle: { fontWeight: 600, color: '#202139' }, cursor: { fill: 'rgba(96,53,154,.06)' },
};

const monthLabel = (month: string) => new Date(`${month}-15T12:00:00`).toLocaleDateString('en-GB', { month: 'short', year: 'numeric' });
const day = (iso: string) => new Date(iso).toLocaleDateString('en-GB', { timeZone: 'Europe/London', day: 'numeric', month: 'short', year: 'numeric' });
const fixed = (value: number | null | undefined, digits = 2) => (value === null || value === undefined ? '—' : value.toFixed(digits));
const pct = (value: number | null | undefined) => (value === null || value === undefined ? '—' : `${value}%`);
const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? '' : 's'}`;

function inPeriod(review: Review, data: Dashboard, period: string) {
  const days = DAYS[period];
  return !days || Date.parse(review.completed_at) >= Date.parse(data.generated_at) - days * 864e5;
}

function matches(review: Review, filters: Filters) {
  const q = filters.query.trim().toLowerCase();
  const { ai } = review;
  return (!q || [review.learner_name, review.learner_email, review.programme, review.coach, review.organisation, review.feedback,
    review.issue, review.action].join(' ').toLowerCase().includes(q))
    && (!filters.score || review.score === Number(filters.score))
    && (!filters.sentiment || ai?.sentiment === filters.sentiment)
    && (!filters.theme || !!ai?.concerns.some(c => c.theme === filters.theme) || !!ai?.praise.some(p => p.theme === filters.theme))
    && (!filters.only || (filters.only === 'low' ? review.score <= 3 : filters.only === 'issue' ? review.issue_raised
      : filters.only === 'action' ? review.action_agreed : filters.only === 'follow' ? !!ai?.follow_up || !!review.call?.follow_up
        : filters.only === 'heard' ? !!review.call : filters.only === 'not_asked' ? !!review.call && !review.call.asked
          : filters.only === 'mismatch' ? !!review.call?.mismatches.length
            : review.without_call || review.call_flagged));
}

function Score({ score }: { score: number }) {
  return <span className="sat-score" style={{ background: SCORE_COLOUR[score] }} aria-label={`${score} out of 5`}>{score}</span>;
}

function Sentiment({ value }: { value: Sentiment }) {
  const colour = SENTIMENTS.find(([key]) => key === value)?.[2];
  return <span className="sat-sentiment-tag"><i style={{ background: colour }} aria-hidden="true" />{SENTIMENT_LABEL[value]}</span>;
}

function Panel({ title, note, action, children, className = '' }: {
  title: string; note?: string; action?: ReactNode; children: ReactNode; className?: string;
}) {
  return (
    <article className={`sat-panel ${className}`}>
      <header>
        <div><h3>{title}</h3>{note && <p>{note}</p>}</div>
        {action}
      </header>
      {children}
    </article>
  );
}

/** Part of a whole as one tall bar, each segment labelled when it is wide enough; the legend always names every part. */
function Segmented({ parts, label }: { parts: { key: string; label: string; value: number; colour: string }[]; label: string }) {
  const total = parts.reduce((sum, part) => sum + part.value, 0);
  if (!total) return <p className="sat-empty">Nothing in this period.</p>;
  return (
    <div className="sat-segmented">
      <div className="sat-segmented-bar" role="img" aria-label={`${label}: ${parts.map(p => `${p.label} ${p.value}`).join(', ')}`}>
        {parts.filter(part => part.value > 0).map(part => {
          const share = (part.value / total) * 100;
          return (
            <span key={part.key} style={{ flexGrow: part.value, background: part.colour }} title={`${part.label}: ${part.value} (${share.toFixed(1)}%)`}>
              {share >= 9 && <><b>{part.value}</b><small>{Math.round(share)}%</small></>}
            </span>
          );
        })}
      </div>
      <ul className="sat-legend">
        {parts.map(part => (
          <li key={part.key}><i style={{ background: part.colour }} aria-hidden="true" />{part.label}
            <b>{part.value}</b><small>{total ? `${((part.value / total) * 100).toFixed(1)}%` : ''}</small></li>
        ))}
      </ul>
    </div>
  );
}

function Tile({ label, value, note, tone, onClick }: { label: string; value: ReactNode; note?: string; tone?: 'good' | 'bad'; onClick?: () => void }) {
  const body = <><span>{label}</span><strong>{value}</strong>{note && <small>{note}</small>}</>;
  return onClick
    ? <button type="button" className={`sat-tile ${tone || ''}`} onClick={onClick}>{body}</button>
    : <div className={`sat-tile ${tone || ''}`}>{body}</div>;
}

function MonthCharts({ months }: { months: Dashboard['months'] }) {
  const [table, setTable] = useState(false);
  const rows = months.map(row => ({ ...row, label: monthLabel(row.month) }));
  const toggle = <button type="button" className="sat-link" onClick={() => setTable(!table)}>{table ? 'Show charts' : 'Show as table'}</button>;
  if (!rows.length) return <Panel title="Month by month"><p className="sat-empty">No reviews in this period.</p></Panel>;
  if (table) {
    return (
      <Panel title="Month by month" action={toggle} className="sat-span-2">
        <table className="sat-table">
          <thead><tr><th>Month</th><th className="num">Reviews</th><th className="num">Average</th><th className="num">Satisfied</th><th className="num">Scored 1–2</th><th className="num">Issues</th></tr></thead>
          <tbody>{rows.map(row => (
            <tr key={row.month}><td>{row.label}</td><td className="num">{row.reviews}</td><td className="num">{fixed(row.average)}</td>
              <td className="num">{pct(row.satisfied_pct)}</td><td className="num">{row.dissatisfied}</td><td className="num">{row.issues_raised}</td></tr>
          ))}</tbody>
        </table>
      </Panel>
    );
  }
  return (
    <>
      <Panel title="Average score by month" note="On the 1 to 5 scale." action={toggle}>
        <div className="sat-chart" role="img" aria-label={`Average score by month: ${rows.map(r => `${r.label} ${fixed(r.average)}`).join(', ')}`}>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={rows} margin={{ top: 18, right: 18, left: 0, bottom: 4 }}>
              <CartesianGrid vertical={false} stroke={GRID} />
              <XAxis dataKey="label" {...axis} padding={{ left: 24, right: 24 }} />
              <YAxis {...axis} domain={[1, 5]} ticks={[1, 2, 3, 4, 5]} width={40} />
              <Tooltip {...tooltip} formatter={value => [Number(value).toFixed(2), 'Average score']} />
              <Line dataKey="average" stroke="#60359a" strokeWidth={2} isAnimationActive={false}
                dot={{ r: 5, fill: '#60359a', stroke: '#fff', strokeWidth: 2 }} activeDot={{ r: 7 }}
                label={{ position: 'top', fontSize: 12, fill: INK, formatter: (value: unknown) => Number(value).toFixed(2) }} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </Panel>
      <Panel title="Reviews completed by month">
        <div className="sat-chart" role="img" aria-label={`Reviews by month: ${rows.map(r => `${r.label} ${r.reviews}`).join(', ')}`}>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={rows} margin={{ top: 18, right: 8, left: 0, bottom: 4 }} barCategoryGap="30%">
              <CartesianGrid vertical={false} stroke={GRID} />
              <XAxis dataKey="label" {...axis} />
              <YAxis {...axis} allowDecimals={false} width={40} />
              <Tooltip {...tooltip} formatter={value => [value, 'Reviews']} />
              <Bar dataKey="reviews" fill="#60359a" radius={[4, 4, 0, 0]} maxBarSize={56} isAnimationActive={false}
                label={{ position: 'top', fontSize: 12, fill: INK }} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Panel>
    </>
  );
}

function LowList({ reviews, onOpen, limit }: { reviews: Review[]; onOpen: (id: number) => void; limit: number }) {
  const lowest = reviews.filter(r => r.score <= 3).sort((a, b) => a.score - b.score || Date.parse(b.completed_at) - Date.parse(a.completed_at));
  if (!lowest.length) return <p className="sat-empty">No review scored 3 or lower in this period.</p>;
  return (
    <ul className="sat-list">
      {lowest.slice(0, limit).map(r => (
        <li key={r.id}>
          <button type="button" onClick={() => onOpen(r.id)}>
            <Score score={r.score} />
            <span className="sat-list-text"><strong>{r.learner_name}</strong><small>{r.issue_raised ? r.issue : r.feedback}</small></span>
            <time>{day(r.completed_at)}</time>
          </button>
        </li>
      ))}
    </ul>
  );
}

function Overview({ data, period, onTab, onOpen, onFilter }: {
  data: Dashboard; period: string; onTab: (tab: string) => void; onOpen: (id: number) => void; onFilter: (filters: Partial<Filters>) => void;
}) {
  const f = data.figures;
  const c = data.coverage;
  const insight = data.ai.insight;
  const shown = data.reviews.filter(r => inPeriod(r, data, period));
  const current = c.done_this_quarter + c.closed_this_quarter + c.remaining;
  return (
    <div className="sat-grid">
      <section className="sat-hero sat-span-2" aria-label="Average rating">
        <div className="sat-hero-number">
          <strong>{fixed(f.average)}</strong><span>out of 5</span>
        </div>
        <p className="sat-hero-note">
          {f.reviews ? <>Average of {plural(f.reviews, 'review')} from {plural(f.learners, 'learner')}.
            {f.margin !== null && <> With this many reviews the true average is within ±{fixed(f.margin)} (95% confidence).</>}
            {f.median !== null && <> Median {f.median}.</>}</> : 'No reviews in this period.'}
        </p>
        <Segmented label="Reviews per score" parts={[5, 4, 3, 2, 1].map(score => ({
          key: String(score), label: `Scored ${score}`, value: f.distribution[String(score)] || 0, colour: SCORE_COLOUR[score],
        }))} />
        {insight?.headline && (
          <button type="button" className="sat-headline" onClick={() => onTab('ai')}>
            <span>The AI’s reading of all {insight.review_count} reviews</span>
            {insight.headline}
          </button>
        )}
      </section>
      <section className="sat-tiles" aria-label="Key figures">
        <Tile label="Satisfied" value={pct(f.satisfied_pct)} note={`${f.satisfied} scored 4 or 5`} tone={f.satisfied_pct !== null && f.satisfied_pct >= 80 ? 'good' : undefined} />
        <Tile label="Dissatisfied" value={f.dissatisfied} note={`Scored 1 or 2 (${pct(f.dissatisfied_pct)})`} tone={f.dissatisfied ? 'bad' : undefined}
          onClick={f.dissatisfied ? () => onFilter({ only: 'low' }) : undefined} />
        <Tile label="Issues raised" value={f.issues_raised} note={`${pct(f.issues_pct)} of reviews, ${f.actions_agreed} actions agreed`}
          tone={f.issues_raised ? 'bad' : undefined} onClick={f.issues_raised ? () => onFilter({ only: 'issue' }) : undefined} />
        <Tile label="Reviewed this quarter" value={pct(c.coverage_pct)} note={`${c.done_this_quarter} of ${current} current learners`} onClick={() => onTab('coverage')} />
        <Tile label="Still to review" value={c.remaining} note={`${c.overdue} past their call date`} tone={c.overdue ? 'bad' : undefined} onClick={() => onTab('coverage')} />
        <Tile label="Learners reviewed" value={data.all_time.learners} note={`${data.all_time.reviews} reviews since ${data.first_review_at ? day(data.first_review_at) : 'the start'}`} />
      </section>
      <MonthCharts months={data.months} />
      <Panel title="Lowest scores" note="3 or lower, the lowest first." action={shown.some(r => r.score <= 3)
        ? <button type="button" className="sat-link" onClick={() => onFilter({ only: 'low' })}>See all</button> : undefined}>
        <LowList reviews={shown} onOpen={onOpen} limit={5} />
      </Panel>
      <Panel title="Most common issues" note="From the AI analysis of every review." className="sat-span-3"
        action={<button type="button" className="sat-link" onClick={() => onTab('ai')}>Full analysis</button>}>
        {!insight?.common_issues?.length ? <p className="sat-empty">{insight ? 'No common issue stands out.' : 'The AI analysis is not ready yet.'}</p> : (
          <ul className="sat-ranked">
            {insight.common_issues.slice(0, 4).map(item => {
              const most = Math.max(...(insight.common_issues || []).map(i => i.count));
              return (
                <li key={item.title}>
                  <span className="sat-ranked-title">{item.title}</span>
                  <span className="sat-ranked-track"><i style={{ width: `${(item.count / most) * 100}%` }} /></span>
                  <b>{plural(item.count, 'review')}</b>
                </li>
              );
            })}
          </ul>
        )}
      </Panel>
      {data.areas && <AreasHeard areas={data.areas} onFilter={onFilter} />}
    </div>
  );
}

/** The points of a review a lens is about: praise or concerns, of one theme, about the coach or about anyone else. */
function pointsFor(review: Review, pick: Pick | undefined): Point[] {
  if (!pick || !review.ai) return [];
  const ofTheme = review.ai[pick.kind].filter(p => !pick.theme || p.theme === pick.theme);
  const ofWhom = ofTheme.filter(p => !pick.about || (pick.about === 'coach' ? p.about === 'coach' : p.about !== 'coach'));
  // The coach judgement can cite a review whose points were tagged otherwise: then show all its points of this kind.
  return ofWhom.length ? ofWhom : ofTheme;
}

/** A review's own words with the parts the AI based its points on highlighted. */
function Marked({ text, points, kind }: { text: string; points: Point[]; kind: Pick['kind'] }) {
  const spans = points.flatMap(p => (p.at ? [p.at] : [])).sort((a, b) => a.start - b.start);
  const parts: ReactNode[] = [];
  let cursor = 0;
  spans.forEach((at, index) => {
    if (at.start < cursor || at.end > text.length) return;   // overlapping, or no longer matching the text: left plain
    parts.push(text.slice(cursor, at.start), <mark key={index} className={kind}>{text.slice(at.start, at.end)}</mark>);
    cursor = at.end;
  });
  parts.push(text.slice(cursor));
  return <>{parts}</>;
}

/** Every review behind a number or an AI point, ten at a time, with the learner's words behind each point highlighted. */
function EvidenceWindow({ lens, byId, onClose, onLearner, onOpenCase }: {
  lens: Lens | null; byId: Map<number, Review>; onClose: () => void; onLearner: (id: number) => void; onOpenCase: (id: number) => void;
}) {
  const [page, setPage] = useState(1);
  useEffect(() => setPage(1), [lens]);
  const praise = lens?.pick?.kind === 'praise';
  const list = (lens?.ids || []).flatMap(id => (byId.has(id) ? [byId.get(id) as Review] : []))
    .sort((a, b) => (praise ? b.score - a.score : a.score - b.score) || Date.parse(b.completed_at) - Date.parse(a.completed_at));
  const size = 10;
  const pages = Math.max(1, Math.ceil(list.length / size));
  const current = Math.min(page, pages);
  return (
    <Dialog open={!!lens} onClose={onClose} title={lens?.title || 'Reviews'} className="sat-dialog">
      {lens && (
        <>
          {lens.note && <p className="sat-lens-note">{lens.note}</p>}
          <p className="sat-muted">{plural(list.length, 'review')}, {praise ? 'highest' : 'lowest'} score first.
            {lens.pick && <> The learner’s own words behind each point are <mark className={lens.pick.kind}>highlighted</mark>.</>}</p>
          <ol className="sat-evidence">
            {list.slice((current - 1) * size, current * size).map(review => {
              const points = pointsFor(review, lens.pick);
              return (
                <li key={review.id}>
                  <header>
                    <Score score={review.score} />
                    <strong>{review.learner_name}</strong>
                    <span className="sat-muted">{day(review.completed_at)}</span>
                    <span className="sat-muted">{[review.programme, review.coach && `Coach: ${review.coach}`].filter(Boolean).join(', ')}</span>
                  </header>
                  {points.length > 0 && (
                    <ul className={`sat-found ${lens.pick?.kind}`}>
                      {points.map((p, index) => (
                        <li key={index}>{p.point}{p.about && <small>{ABOUT_LABEL[p.about]}</small>}
                          {!p.at && <small>exact words not found in the review</small>}</li>
                      ))}
                    </ul>
                  )}
                  <dl>
                    {(Object.keys(FIELD_LABEL) as TextField[]).filter(field => review[field].trim()).map(field => (
                      <div key={field}>
                        <dt>{FIELD_LABEL[field]}</dt>
                        <dd><Marked text={review[field]} points={points.filter(p => p.at?.field === field)} kind={lens.pick?.kind || 'concerns'} /></dd>
                      </div>
                    ))}
                  </dl>
                  <footer>
                    <button type="button" className="sat-link" onClick={() => onLearner(review.id)}>All reviews of this learner</button>
                    <button type="button" className="sat-link" onClick={() => onOpenCase(review.case_id)}>Open case</button>
                  </footer>
                </li>
              );
            })}
            {!list.length && <li className="sat-empty">None of these reviews is listed any more.</li>}
          </ol>
          {pages > 1 && <Pages page={current} pages={pages} size={size} total={list.length} onPage={setPage} />}
        </>
      )}
    </Dialog>
  );
}

function Finding({ item, onLens }: { item: Finding; onLens: (item: Finding) => void }) {
  const [open, setOpen] = useState(false);
  return (
    <li>
      <div className="sat-finding-head">
        <strong>{item.title}</strong>
        <span className="sat-pill">{plural(item.count, 'review')}</span>
      </div>
      {item.priority && <span className={`sat-priority ${item.priority}`}>{item.priority} priority</span>}
      {open && <p>{item.detail}</p>}
      <div className="sat-finding-actions">
        <button type="button" className="sat-link" onClick={() => onLens(item)}>See all {plural(item.count, 'review')}</button>
        <button type="button" className="sat-link sat-quiet" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Hide why' : 'Why'}</button>
      </div>
    </li>
  );
}

function Findings({ title, note, items, empty, tone, pick, onLens, className = '' }: {
  title: string; note?: string; items: Finding[] | undefined; empty: string; tone: string; pick: Pick; onLens: (lens: Lens) => void; className?: string;
}) {
  const open = (item: Finding) => onLens({ title: item.title, note: item.detail, ids: item.review_ids, pick });
  return (
    <Panel title={title} note={note} className={`sat-findings ${tone} ${className}`}>
      {!items?.length ? <p className="sat-empty">{empty}</p> : <ul>{items.map(item => <Finding key={item.title} item={item} onLens={open} />)}</ul>}
    </Panel>
  );
}

/** Each theme: reviews that praise it (left, teal) against reviews with a concern (right; dark red for medium or high).
 * Each count opens those reviews with the words highlighted. */
function ThemeBalance({ themes, reviews, onLens, about }: { themes: Theme[]; reviews: Review[]; onLens: (lens: Lens) => void; about?: string }) {
  if (!themes.length) return <p className="sat-empty">The AI has not read any reviews in this period yet.</p>;
  const rows = [...themes].sort((a, b) => (b.praise + b.concerns) - (a.praise + a.concerns));
  const most = Math.max(1, ...rows.map(row => Math.max(row.praise, row.concerns)));
  const open = (row: Theme, kind: Pick['kind']) => onLens({
    title: `${kind === 'praise' ? 'Praised' : 'Concern'}: ${row.label}`, note: about,
    ids: reviews.filter(r => r.ai?.[kind].some(p => p.theme === row.theme)).map(r => r.id), pick: { kind, theme: row.theme },
  });
  return (
    <>
      <ul className="sat-legend">
        <li><i style={{ background: '#1b6869' }} aria-hidden="true" />Praised</li>
        <li><i style={{ background: '#8f3341' }} aria-hidden="true" />Serious concern (medium or high)</li>
        <li><i style={{ background: '#c4707a' }} aria-hidden="true" />Minor concern</li>
        <li className="sat-muted">Click a number to read those reviews.</li>
      </ul>
      <table className="sat-balance">
        <thead><tr><th className="num">Praised in</th><th>Theme</th><th>Concern in</th></tr></thead>
        <tbody>
          {rows.map(row => (
            <tr key={row.theme}>
              <td><span className="sat-balance-side pro">
                {row.praise > 0 && <button type="button" onClick={() => open(row, 'praise')} aria-label={`${row.praise} reviews praise ${row.label}`}>{row.praise}</button>}
                <i style={{ width: `${(row.praise / most) * 100}%` }} /></span></td>
              <th scope="row">{row.label}</th>
              <td><span className="sat-balance-side con">
                <i className="serious" style={{ width: `${(row.serious / most) * 100}%` }} title={`${row.serious} serious concerns`} />
                <i className="minor" style={{ width: `${((row.concerns - row.serious) / most) * 100}%` }} title={`${row.concerns - row.serious} minor concerns`} />
                {row.concerns > 0 && <button type="button" onClick={() => open(row, 'concerns')} aria-label={`${row.concerns} reviews raise a concern about ${row.label}`}>{row.concerns}</button>}
              </span></td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

const STATE_NOTE: Record<string, string> = {
  error: 'The AI could not judge this coach last time; it tries again at the next analysis.',
};

/** One coach at a time: their learners' scores, what learners say about the coach personally, and the AI's fair
 * judgement (the coach is never blamed for the college's systems, the employer or the learner's circumstances). */
const SUBJECT_NAMES: Record<FeedbackSubject, string> = { tutor: 'Tutor', coach: 'Coach', lms: 'LMS' };

/** A score out of 5 from feedback about one subject, saying what it rests on. */
function scoreNote(summary: SubjectSummary | null | undefined) {
  if (!summary?.count) return 'No feedback about them yet';
  const parts = [summary.rated && `${summary.rated} rated by the learner`, summary.ai_scored && `${summary.ai_scored} from the AI’s reading`].filter(Boolean);
  return `${plural(summary.count, 'learner comment')}: ${parts.join(', ')}`;
}

/** What learners said about a tutor, a coach or the LMS, newest first: their rating, or the AI's reading. */
function FeedbackList({ items, onOpenCase, showCoach = false }: { items: FeedbackItem[]; onOpenCase: (id: number) => void; showCoach?: boolean }) {
  if (!items.length) return <p className="sat-empty">Nothing yet.</p>;
  return (
    <ol className="sat-feedback-list">
      {items.map(item => (
        <li key={item.key}>
          <header>
            {item.rating ? <Score score={item.rating} /> : item.ai ? <span className="sat-ai-added" title="No rating given: scored from the AI’s reading of what they said">✦ AI: {item.ai.state}</span>
              : <span className="sat-muted">{item.declined ? 'Would not give feedback' : 'Not rated'}</span>}
            <strong>{item.learner_name}</strong>
            <small>{day(item.at)} · {item.cases.map(c => [c.kind, c.module].filter(Boolean).join(': ')).join(', ')}{showCoach && item.coach ? ` · Coach ${item.coach}` : ''}</small>
            <button type="button" onClick={() => onOpenCase(item.cases[0].id)}>Open case</button>
          </header>
          {item.text && <p>{item.text}</p>}
          {item.ai?.point && <p className="sat-muted">✦ AI reading: {item.ai.point}</p>}
          {!!item.ai?.missed?.length && <p className="sat-ai-added">✦ Added by AI from the call: {item.ai.missed.join('; ')}</p>}
          {item.ai?.mismatch && <p className="sat-ai-added">✦ Check: {item.ai.mismatch}{item.ai.rating_said ? ` (the learner said ${item.ai.rating_said}/5)` : ''}</p>}
          {item.ai?.asked === false && <p className="sat-muted">✦ The AI did not hear this asked on the call.</p>}
        </li>
      ))}
    </ol>
  );
}

/** Each coach, judged on what learners say about the coach personally: their 1-5 rating of the coach on a call, else
 * the AI's reading of what they said about them. The learners' score for their whole course with that coach is a
 * separate view: it is not a rating of the coach. */
function Coaches({ data, reviews, selected, onSelect, onLens, onOpenCase }: {
  data: Dashboard; reviews: Review[]; selected: string | null; onSelect: (name: string) => void; onLens: (lens: Lens) => void;
  onOpenCase: (id: number) => void;
}) {
  const [overall, setOverall] = useState(false);
  const profiles = overall
    ? [...data.coach_profiles].filter(p => p.reviews).sort((a, b) => (a.reviews < data.coach_min ? 1 : 0) - (b.reviews < data.coach_min ? 1 : 0) || (a.average || 0) - (b.average || 0))
    : data.coach_profiles;
  if (!profiles.length) return <p className="sat-empty">No feedback in this period names a coach.</p>;
  const coach = profiles.find(p => p.name === selected) || profiles[0];
  const mine = reviews.filter(r => coach.review_ids.includes(r.id));
  const said = (data.call_feedback?.items || []).filter(item => item.subject === 'coach' && item.coach === coach.name);
  const about = coach.about_coach;
  const judged = coach.ai;
  const lens = (title: string, kind: Pick['kind'], about: 'coach' | 'not_coach') => onLens({
    title: `${coach.name}: ${title}`, pick: { kind, about },
    ids: mine.filter(r => r.ai?.[kind].some(p => (about === 'coach' ? p.about === 'coach' : p.about !== 'coach'))).map(r => r.id),
  });
  return (
    <div className="sat-coaches">
      <nav className="sat-coach-list" aria-label="Coaches">
        <div className="sat-coach-mode" role="group" aria-label="What to rate coaches by">
          <button type="button" aria-pressed={!overall} onClick={() => setOverall(false)}>About the coach</button>
          <button type="button" aria-pressed={overall} onClick={() => setOverall(true)}>Learners’ course score</button>
        </div>
        <p className="sat-muted">{overall
          ? 'The learners’ score for their whole course, grouped by their coach. This is not a rating of the coach.'
          : 'Rated on what learners say about the coach personally: their rating of the coach, else the AI’s reading. Weakest first.'}</p>
        {profiles.map(p => (
          <button key={p.name} type="button" aria-current={p.name === coach.name ? 'true' : undefined} onClick={() => onSelect(p.name)}>
            <span className="sat-list-text"><strong>{p.name}</strong><small>{overall
              ? `${plural(p.reviews, 'review')}${p.reviews < data.coach_min ? ', too few to judge' : ''}`
              : p.about_coach?.count ? plural(p.about_coach.count, 'comment') : 'No feedback about them yet'}</small></span>
            {overall
              ? <span className="sat-coach-avg" style={{ color: (p.average || 5) < 3.5 ? '#8f3341' : undefined }}>{fixed(p.average)}</span>
              : <span className="sat-coach-avg" style={{ color: (p.about_coach?.score ?? 5) < 3.5 ? '#8f3341' : undefined }}>{fixed(p.about_coach?.score)}</span>}
          </button>
        ))}
      </nav>
      <div className="sat-grid sat-coach-detail">
        <header className="sat-coach-head sat-span-3">
          <div>
            <h2>{coach.name}</h2>
            <p className="sat-muted">{overall ? `${plural(coach.reviews, 'review')} from ${plural(coach.learners, 'learner')} in this period.` : scoreNote(about)}</p>
          </div>
          {mine.length > 0 && <button type="button" onClick={() => onLens({ title: `${coach.name}: all reviews`, ids: mine.map(r => r.id) })}>Read all their learners’ reviews</button>}
        </header>
        {overall ? <>
          <p className="sat-note sat-span-3">The learners’ score for their whole course (1–5), from reviews of learners this coach looks after. It covers the course, the tutors, the LMS and more: it is not a rating of the coach.</p>
          <section className="sat-tiles wide sat-span-3" aria-label="Figures">
            <Tile label="Learners’ course score" value={`${fixed(coach.average)} / 5`} note={coach.margin !== null ? `±${fixed(coach.margin)} (95% confidence)` : 'Too few reviews for a margin'}
              tone={(coach.average || 5) < 3.5 ? 'bad' : undefined} />
            <Tile label="Satisfied with the course" value={pct(coach.satisfied_pct)} note="Scored 4 or 5" />
            <Tile label="Scored 1 or 2" value={coach.dissatisfied} tone={coach.dissatisfied ? 'bad' : undefined} />
          </section>
          <Panel title="How their learners scored their course" className="sat-span-3">
            <Segmented label="Reviews per score" parts={[5, 4, 3, 2, 1].map(score => ({
              key: String(score), label: `Scored ${score}`, value: coach.distribution[String(score)] || 0, colour: SCORE_COLOUR[score],
            }))} />
          </Panel>
          <Panel title="Themes in their learners’ reviews" note="Praise and concerns of any kind in these reviews, in the chosen period." className="sat-span-3">
            <ThemeBalance themes={coach.themes} reviews={mine} onLens={onLens} about={`From reviews of ${coach.name}’s learners.`} />
          </Panel>
        </> : <>
          <section className="sat-tiles wide sat-span-3" aria-label="Figures">
            <Tile label="Coach rating" value={about?.score !== null && about?.score !== undefined ? `${fixed(about.score)} / 5` : '—'}
              note="From feedback about the coach only" tone={(about?.score ?? 5) < 3.5 ? 'bad' : undefined} />
            <Tile label="Rated by learners" value={about?.rating !== null && about?.rating !== undefined ? `${fixed(about.rating)} / 5` : '—'}
              note={`${about?.rated || 0} learners rated the coach on a call`} />
            <Tile label="From the AI’s reading" value={about?.ai_scored || 0} note="What they said about the coach, where they gave no rating" />
            <Tile label="Praise the coach" value={coach.coach_praise} note="Reviews with something good about them" tone="good"
              onClick={coach.coach_praise ? () => lens('praise about the coach', 'praise', 'coach') : undefined} />
            <Tile label="Concerns about the coach" value={coach.coach_concerns} note="About the coach personally" tone={coach.coach_concerns ? 'bad' : undefined}
              onClick={coach.coach_concerns ? () => lens('concerns about the coach', 'concerns', 'coach') : undefined} />
          </section>
          {judged?.state === 'ready' && (
            <>
              <section className="sat-verdict sat-span-3" aria-label="AI judgement">
                <p className="sat-muted">The AI’s judgement of what learners say about this coach in all {plural(judged.reviews, 'review')} (all time), confidence {Math.round((judged.confidence || 0) * 100)}%.</p>
                <p>{judged.verdict}</p>
              </section>
              <Findings title="What learners value" note="About the coach personally." tone="pro" items={judged.strengths} empty="Nothing stands out yet."
                pick={{ kind: 'praise', about: 'coach' }} onLens={onLens} />
              <Findings title="To improve" note="About the coach personally." tone="con" items={judged.weaknesses} empty="Learners raise nothing about the coach personally."
                pick={{ kind: 'concerns', about: 'coach' }} onLens={onLens} />
              <Findings title="Not the coach’s doing" note="The college’s systems, the employer, or the learner’s circumstances." tone="issue"
                items={judged.not_the_coach} empty="Nothing else raised." pick={{ kind: 'concerns', about: 'not_coach' }} onLens={onLens} />
            </>
          )}
          {judged && judged.state !== 'ready' && judged.state !== 'too_few' && <p className="ec-alert sat-span-3">{STATE_NOTE[judged.state]}</p>}
          <Panel title="What learners said about the coach" className="sat-span-3"
            note="Their rating of the coach and their words, from the case questions on calls and from satisfaction reviews. Where they gave no rating, the AI’s reading is marked ✦.">
            <FeedbackList items={said} onOpenCase={onOpenCase} />
          </Panel>
        </>}
      </div>
    </div>
  );
}

/** What learners said about their tutor, their coach and the LMS: each case's question on a call (a missed lecture:
 * the tutor; a review, coaching meeting or EPA: the coach; a technical issue: the LMS) and their reviews'. */
function TutorCoachLms({ data, onOpenCase }: { data: Dashboard; onOpenCase: (id: number) => void }) {
  const [subject, setSubject] = useState<FeedbackSubject | ''>('');
  const feedback = data.call_feedback;
  if (!feedback) return <p className="sat-empty">Not available yet.</p>;
  const shown = feedback.items.filter(item => !subject || item.subject === subject);
  return (
    <div className="sat-grid">
      <section className="sat-tiles wide sat-span-3" aria-label="Ratings">
        {(['tutor', 'coach', 'lms'] as FeedbackSubject[]).map(key => {
          const item = feedback.subjects[key];
          return <Tile key={key} label={`${SUBJECT_NAMES[key]} rating`} value={item.rating !== null ? `${fixed(item.rating)} / 5` : '—'}
            note={item.count ? `${item.rated} rated by learners · ${plural(item.count, 'comment')}` : 'Nothing asked yet'}
            tone={(item.rating ?? 5) < 3.5 ? 'bad' : undefined} onClick={item.count ? () => setSubject(key) : undefined} />;
        })}
      </section>
      <Panel title="What learners said" className="sat-span-3"
        note="Asked once per call for every case about the same thing (three missed lectures: the tutor once), and from satisfaction reviews. Ratings are the learner’s, out of 5."
        action={<select aria-label="Show" value={subject} onChange={event => setSubject(event.target.value as FeedbackSubject | '')}>
          <option value="">Tutor, coach and LMS</option>
          {(['tutor', 'coach', 'lms'] as FeedbackSubject[]).map(key => <option key={key} value={key}>{SUBJECT_NAMES[key]} only</option>)}
        </select>}>
        <FeedbackList items={shown} onOpenCase={onOpenCase} showCoach />
      </Panel>
    </div>
  );
}

function Analysis({ data, reviews, csrf, onAsked, onOpen, onLens }: {
  data: Dashboard; reviews: Review[]; csrf: string; onAsked: () => void; onOpen: (id: number) => void; onLens: (lens: Lens) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const { ai } = data;
  const insight = ai.insight;

  async function analyse() {
    setBusy(true);
    setMessage('');
    try {
      const result = await post<{ asked: boolean }>('satisfaction-dashboard/', csrf, { action: 'analyse' });
      setMessage(result.asked ? 'The AI is reading every review again. This page updates when it is done.' : 'Already asked in the last minute.');
      onAsked();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Could not ask for a new analysis.');
    } finally {
      setBusy(false);
    }
  }

  if (!ai.set_up) {
    return <p className="ec-alert" role="alert">The AI analysis is not set up: run <code>docs/callcentre-port/satisfaction_insights.sql</code> on the call-centre database.</p>;
  }
  const read = ai.read || 0;
  const total = ai.total || 0;
  return (
    <div className="sat-grid">
      <section className="sat-ai-strip sat-span-3" aria-label="AI analysis status">
        <div>
          <span>Reviews read</span>
          <strong>{read} of {total}</strong>
          <span className="sat-progress" aria-hidden="true"><i style={{ width: `${total ? (read / total) * 100 : 0}%` }} /></span>
          {(ai.failed || 0) > 0 && <small className="bad">{ai.failed} could not be read. Analyse again to retry them.</small>}
          {ai.calls?.set_up ? <small>{ai.calls.read} also read from their call{ai.calls.failed ? `, ${ai.calls.failed} could not be` : ''}</small>
            : ai.calls && <small className="bad">Reading the calls is not set up: run docs/callcentre-port/satisfaction_call_ai.sql.</small>}
        </div>
        <div>
          <span>Last analysed</span>
          <strong>{insight ? when(insight.created_at) : 'Not yet'}</strong>
          {insight && <small className={insight.up_to_date ? 'good' : 'bad'}>{insight.up_to_date
            ? `Includes all ${insight.review_count} reviews` : 'New reviews since then. They are included within the hour.'}</small>}
        </div>
        <div>
          <span>AI confidence</span>
          <strong>{insight?.confidence !== undefined ? `${Math.round(insight.confidence * 100)}%` : '—'}</strong>
          <small>How well the reviews support the conclusions</small>
        </div>
        <div className="sat-ai-action">
          <button type="button" className="primary" disabled={!ai.enabled || busy || ai.running || ai.requested} onClick={analyse}>
            {ai.running ? 'Analysing…' : ai.requested ? 'Starting…' : 'Analyse all reviews again'}
          </button>
          {message && <small role="status">{message}</small>}
          {!ai.enabled && <small className="bad">AI analysis is switched off on the server.</small>}
        </div>
      </section>
      {ai.failure && <p className="ec-alert sat-span-3">{ai.failure.error} ({when(ai.failure.created_at)})</p>}
      {!insight ? (
        <p className="sat-empty sat-span-3">The first analysis runs in the next worker cycle, or ask for it now.</p>
      ) : (
        <>
          <section className="sat-verdict sat-span-3" aria-label="Verdict">
            <h2>{insight.headline}</h2>
            <p>{insight.verdict}</p>
          </section>
          <Findings title="Most common issues" tone="issue" items={insight.common_issues} empty="No common issue stands out." pick={{ kind: 'concerns' }} onLens={onLens} />
          <Findings title="Biggest pros" tone="pro" items={insight.strengths} empty="No strength stands out." pick={{ kind: 'praise' }} onLens={onLens} />
          <Findings title="Biggest cons" tone="con" items={insight.weaknesses} empty="No weakness stands out." pick={{ kind: 'concerns' }} onLens={onLens} />
          <Findings title="Recommended actions" tone="action" items={insight.recommendations} empty="No action recommended." pick={{ kind: 'concerns' }} onLens={onLens} className="sat-span-2" />
          <Panel title="Learners to follow up" note="Picked by the AI from their reviews.">
            {!insight.watch_list?.length ? <p className="sat-empty">Nobody needs a follow-up.</p> : (
              <ul className="sat-list">
                {insight.watch_list.map(item => (
                  <li key={item.review_id}>
                    <button type="button" onClick={() => onOpen(item.review_id)}>
                      <Score score={item.score} /><span className="sat-list-text"><strong>{item.learner_name}</strong><small>{item.reason}</small></span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
          <Panel title="Pros and cons by theme" note="How many reviews praise each theme, and how many raise a concern about it. Counted from the AI’s reading of each review in the chosen period."
            className="sat-span-3">
            <ThemeBalance themes={data.themes} reviews={reviews} onLens={onLens} />
          </Panel>
          {(insight.dropped || 0) > 0 && <p className="sat-note sat-span-3">{insight.dropped} AI point(s) were left out because they cited no real review.</p>}
        </>
      )}
    </div>
  );
}

function Pages({ page, pages, size, total, onPage, onSize }: {
  page: number; pages: number; size: number; total: number; onPage: (page: number) => void; onSize?: (size: number) => void;
}) {
  const numbers = Array.from({ length: pages }, (_, index) => index + 1)
    .filter(n => n === 1 || n === pages || Math.abs(n - page) <= 1);
  const first = (page - 1) * size + 1;
  return (
    <nav className="sat-pages" aria-label="Pages">
      <span>{total ? `${first}–${Math.min(total, page * size)} of ${total}` : 'None'}</span>
      <div>
        <button type="button" disabled={page === 1} onClick={() => onPage(page - 1)} aria-label="Previous page">‹</button>
        {numbers.map((n, index) => (
          <span key={n}>
            {index > 0 && n - numbers[index - 1] > 1 && <em>…</em>}
            <button type="button" aria-current={n === page ? 'page' : undefined} onClick={() => onPage(n)}>{n}</button>
          </span>
        ))}
        <button type="button" disabled={page === pages} onClick={() => onPage(page + 1)} aria-label="Next page">›</button>
      </div>
      {onSize ? (
        <label>Rows
          <select value={size} onChange={event => onSize(Number(event.target.value))}>
            {[15, 25, 50, 100].map(value => <option key={value} value={value}>{value}</option>)}
          </select>
        </label>
      ) : <span />}
    </nav>
  );
}

type SortKey = 'date' | 'learner' | 'score' | 'programme';

function Reviews({ data, period, filters, onFilters, onOpen }: {
  data: Dashboard; period: string; filters: Filters; onFilters: (filters: Filters) => void; onOpen: (id: number) => void;
}) {
  const [sort, setSort] = useState<{ key: SortKey; up: boolean }>({ key: 'date', up: false });
  const [page, setPage] = useState(1);
  const [size, setSize] = useState(15);
  const base = useMemo(() => data.reviews.filter(r => inPeriod(r, data, period)), [data, period]);
  const shown = useMemo(() => {
    const list = base.filter(r => matches(r, filters));
    const value = (r: Review) => (sort.key === 'date' ? r.completed_at : sort.key === 'score' ? r.score
      : sort.key === 'learner' ? r.learner_name.toLowerCase() : r.programme.toLowerCase());
    return list.sort((a, b) => {
      const order = value(a) < value(b) ? -1 : value(a) > value(b) ? 1 : 0;
      return (sort.up ? order : -order) || b.id - a.id;
    });
  }, [base, filters, sort]);
  useEffect(() => setPage(1), [period, filters, sort, size]);
  const pages = Math.max(1, Math.ceil(shown.length / size));
  const current = Math.min(page, pages);
  const visible = shown.slice((current - 1) * size, current * size);
  const set = (change: Partial<Filters>) => onFilters({ ...filters, ...change });
  const active = Object.values(filters).some(Boolean);

  function header(key: SortKey, label: string, className = '') {
    const on = sort.key === key;
    return (
      <th className={className} aria-sort={on ? (sort.up ? 'ascending' : 'descending') : 'none'}>
        <button type="button" className="sat-sort" onClick={() => setSort({ key, up: on ? !sort.up : key === 'learner' || key === 'programme' })}>
          {label}<span aria-hidden="true">{on ? (sort.up ? '▲' : '▼') : '↕'}</span>
        </button>
      </th>
    );
  }

  function download() {
    const rows = shown.map(r => ({
      date: day(r.completed_at), learner: r.learner_name, email: r.learner_email, programme: r.programme, coach: r.coach,
      organisation: r.organisation, score: r.score, feedback: r.feedback, issue: r.issue, agreed_action: r.action,
      ai_sentiment: r.ai?.sentiment || '', ai_summary: r.ai?.summary || '', ai_follow_up: r.ai ? (r.ai.follow_up ? 'yes' : 'no') : '',
      ai_praise: r.ai?.praise.map(p => p.point).join('; ') || '', ai_concerns: r.ai?.concerns.map(c => `${c.point} (${c.severity})`).join('; ') || '',
      no_call_attached: r.without_call ? 'yes' : '', call_not_answered: r.call_flagged ? 'yes' : '',
    }));
    downloadBlob(new Blob([csvText(Object.keys(rows[0] || { date: '' }), rows)], { type: 'text/csv' }),
      `KBC-Learner-Satisfaction-${data.generated_at.slice(0, 10)}.csv`);
  }

  return (
    <article className="sat-panel sat-reviews-panel">
      <div className="sat-filters">
        <input type="search" aria-label="Search reviews" placeholder="Search learner, programme, coach or words" value={filters.query}
          onChange={event => set({ query: event.target.value })} />
        <select aria-label="Score" value={filters.score} onChange={event => set({ score: event.target.value })}>
          <option value="">Any score</option>{[5, 4, 3, 2, 1].map(value => <option key={value} value={value}>Scored {value}</option>)}
        </select>
        <select aria-label="Sentiment" value={filters.sentiment} onChange={event => set({ sentiment: event.target.value })}>
          <option value="">Any sentiment</option>{SENTIMENTS.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>
        <select aria-label="Theme" value={filters.theme} onChange={event => set({ theme: event.target.value })}>
          <option value="">Any theme</option>{Object.entries(data.themes_known).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>
        <button type="button" onClick={download} disabled={!shown.length}>Download CSV</button>
      </div>
      <div className="sat-chips" role="group" aria-label="Show only">
        {ONLY.map(([key, label]) => {
          const count = base.filter(r => matches(r, { ...NO_FILTERS, only: key })).length;
          return (
            <button key={key} type="button" aria-pressed={filters.only === key} onClick={() => set({ only: filters.only === key ? '' : key })}>
              {label}<b>{count}</b>
            </button>
          );
        })}
        {active && <button type="button" className="sat-link" onClick={() => onFilters(NO_FILTERS)}>Clear filters</button>}
      </div>
      <div className="sat-table-wrap">
        <table className="sat-table sat-review-table">
          <thead>
            <tr>
              {header('date', 'Date')}{header('learner', 'Learner')}{header('programme', 'Programme')}{header('score', 'Score', 'num')}
              <th>Feedback</th><th>Issue raised</th><th>AI</th>
            </tr>
          </thead>
          <tbody>
            {visible.map(r => (
              <tr key={r.id} onClick={() => onOpen(r.id)} className="sat-row">
                <td className="nowrap">{day(r.completed_at)}</td>
                <td><button type="button" className="sat-name" onClick={event => { event.stopPropagation(); onOpen(r.id); }}>{r.learner_name}</button>
                  <small>{r.coach ? `Coach: ${r.coach}` : ''}</small></td>
                <td className="sat-clip">{r.programme || '—'}</td>
                <td className="num"><Score score={r.score} /></td>
                <td><span className="sat-clamp">{r.feedback}</span></td>
                <td>{r.issue_raised ? <span className="sat-clamp bad">{r.issue}</span> : <span className="sat-muted">None</span>}</td>
                <td className="nowrap">{r.ai ? <Sentiment value={r.ai.sentiment} /> : <span className="sat-muted">Not read</span>}
                  {(r.ai?.follow_up || r.call?.follow_up) && <small className="bad">Follow up</small>}
                  {r.call && <small className="sat-ai-added">{r.call.mismatches.length ? 'AI: form disagrees with call' : r.call.asked ? 'AI added from the call' : 'AI: not asked on the call'}</small>}</td>
              </tr>
            ))}
            {!shown.length && <tr><td colSpan={7} className="sat-empty">No reviews match. Clear a filter to see more.</td></tr>}
          </tbody>
        </table>
      </div>
      <Pages page={current} pages={pages} size={size} total={shown.length} onPage={setPage} onSize={setSize} />
    </article>
  );
}

type GroupSort = 'name' | 'reviews' | 'average' | 'dissatisfied' | 'issues_raised';

function GroupTable({ title, label, rows }: { title: string; label: string; rows: Group[] }) {
  const [sort, setSort] = useState<{ key: GroupSort; up: boolean }>({ key: 'average', up: true });
  const [few, setFew] = useState(false);
  const shown = rows.filter(row => few || row.enough).sort((a, b) => {
    const order = a[sort.key] < b[sort.key] ? -1 : a[sort.key] > b[sort.key] ? 1 : 0;
    return (sort.up ? order : -order) || a.name.localeCompare(b.name);
  });
  const hidden = rows.length - rows.filter(row => row.enough).length;
  function header(key: GroupSort, text: string, className = '') {
    const on = sort.key === key;
    return (
      <th className={className} aria-sort={on ? (sort.up ? 'ascending' : 'descending') : 'none'}>
        <button type="button" className="sat-sort" onClick={() => setSort({ key, up: on ? !sort.up : key === 'name' || key === 'average' })}>
          {text}<span aria-hidden="true">{on ? (sort.up ? '▲' : '▼') : '↕'}</span>
        </button>
      </th>
    );
  }
  return (
    <Panel title={title} note="Weakest average first. Click a column to sort."
      action={hidden > 0 ? <label className="sat-check"><input type="checkbox" checked={few} onChange={event => setFew(event.target.checked)} />
        Show {hidden} with fewer than 3 reviews</label> : undefined}>
      <div className="sat-table-wrap">
        <table className="sat-table">
          <thead><tr>{header('name', label)}{header('reviews', 'Reviews', 'num')}{header('average', 'Average')}
            {header('dissatisfied', 'Scored 1–2', 'num')}{header('issues_raised', 'Issues', 'num')}</tr></thead>
          <tbody>
            {shown.map(row => (
              <tr key={row.name}>
                <td>{row.name}{!row.enough && <small>Too few reviews to judge</small>}</td>
                <td className="num">{row.reviews}</td>
                <td><span className="sat-avg"><b className={row.enough && row.average < 3.5 ? 'bad' : undefined}>{fixed(row.average)}</b>
                  <span className="sat-avg-track" aria-hidden="true"><i style={{ width: `${((row.average - 1) / 4) * 100}%` }} /></span></span></td>
                <td className={`num ${row.dissatisfied ? 'bad' : ''}`}>{row.dissatisfied}</td>
                <td className="num">{row.issues_raised}</td>
              </tr>
            ))}
            {!shown.length && <tr><td colSpan={5} className="sat-empty">No group has 3 or more reviews in this period.</td></tr>}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}

function Coverage({ data, onFilter }: { data: Dashboard; onFilter: (filters: Partial<Filters>) => void }) {
  const c = data.coverage;
  const q = data.quality;
  const reasons = c.closed_reasons.filter(r => r.count);
  return (
    <div className="sat-grid">
      <Panel title="This quarter" note="Every current learner gets one satisfaction call every three months. Learners on a break or who have left are not counted."
        className="sat-span-3">
        <Segmented label="This quarter's reviews" parts={[
          { key: 'done', label: 'Reviewed', value: c.done_this_quarter, colour: '#1b6869' },
          { key: 'closed', label: 'Closed without feedback', value: c.closed_this_quarter, colour: '#aaa3b5' },
          { key: 'left', label: 'Still to review', value: c.remaining, colour: '#c4707a' },
        ]} />
      </Panel>
      <section className="sat-tiles sat-span-3 wide" aria-label="Coverage figures">
        <Tile label="Reviewed this quarter" value={pct(c.coverage_pct)} note={`${c.done_this_quarter} learners`} />
        <Tile label="Still to review" value={c.remaining} note={`${c.first_review} have never been reviewed`} />
        <Tile label="Past their call date" value={c.overdue} tone={c.overdue ? 'bad' : undefined} note="Due and not yet called" />
        <Tile label="Closed without feedback" value={c.closed_this_quarter}
          note={reasons.length ? reasons.map(r => `${r.count} ${r.label.toLowerCase()}`).join(', ') : 'None this quarter'} />
        <Tile label="Not current" value={c.not_eligible} note="On a break or left" />
      </section>
      <Panel title="Data checks" note="Reviews whose call needs checking before the feedback is relied on." className="sat-span-3">
        <ul className="sat-checks">
          <li>
            <strong className={q.without_call ? 'bad' : undefined}>{q.without_call}</strong>
            <span>Feedback saved with no call attached: Zoom has not reported the call it was given on.</span>
            {q.without_call > 0 && <button type="button" onClick={() => onFilter({ only: 'check' })}>Show these reviews</button>}
          </li>
          <li>
            <strong className={q.call_flagged ? 'bad' : undefined}>{q.call_flagged}</strong>
            <span>Feedback saved on a call that Zoom reports as not answered.</span>
            {q.call_flagged > 0 && <button type="button" onClick={() => onFilter({ only: 'check' })}>Show these reviews</button>}
          </li>
          <li>
            <strong className={q.not_asked ? 'bad' : undefined}>{q.not_asked || 0}</strong>
            <span>The AI read the call and satisfaction was not asked on it ({q.enriched || 0} reviews read from their call).</span>
            {(q.not_asked || 0) > 0 && <button type="button" onClick={() => onFilter({ only: 'not_asked' })}>Show these reviews</button>}
          </li>
          <li>
            <strong className={q.mismatched ? 'bad' : undefined}>{q.mismatched || 0}</strong>
            <span>The typed feedback disagrees with what the learner said on the call (score, issue or action).</span>
            {(q.mismatched || 0) > 0 && <button type="button" onClick={() => onFilter({ only: 'mismatch' })}>Show these reviews</button>}
          </li>
        </ul>
      </Panel>
    </div>
  );
}

const AREA_NAMES: Record<AreaKey, string> = { tutor: 'Tutor and sessions', coach: 'Coach', curriculum: 'Curriculum', lms: 'LMS' };

/** The tutor, the coach, the curriculum and the LMS as learners spoke of them on their calls (the AI's reading). */
function AreasHeard({ areas, onFilter }: { areas: Record<AreaKey, Record<AreaState, number>>; onFilter: (filters: Partial<Filters>) => void }) {
  const heard = (Object.keys(AREA_NAMES) as AreaKey[]).filter(area => SENTIMENTS.some(([key]) => areas[area][key]));
  return (
    <Panel title="Tutor, coach, curriculum and LMS, as heard on the calls" className="sat-span-3"
      note="From the AI’s reading of each review’s call: what learners said about each area, when they spoke of it. Reviews before this started are not read."
      action={heard.length ? <button type="button" onClick={() => onFilter({ only: 'heard' })}>Show these reviews</button> : undefined}>
      {!heard.length ? <p className="sat-empty">No call read yet: new feedback is read from its call within a few minutes of the transcript.</p> : (
        <div className="sat-areas">{heard.map(area => (
          <div key={area}>
            <strong>{AREA_NAMES[area]}</strong>
            <Segmented label={AREA_NAMES[area]} parts={SENTIMENTS.map(([key, label, colour]) => ({ key, label, value: areas[area][key], colour }))} />
          </div>
        ))}</div>
      )}
    </Panel>
  );
}

/** What the AI heard on the review's call that the typed feedback may leave out: marked as added by the AI, with the
 * learner's own words where they were said word for word. */
function HeardOnCall({ call, typed }: { call: CallReading; typed: number }) {
  const said = call.score_said ?? call.score_heard;
  return (
    <section className="sat-heard" aria-label="Added by AI from the call">
      <header>
        <strong>✦ Added by AI from the call</strong>
        <Sentiment value={call.sentiment} />
        {said !== null && said !== typed && <span className="ec-tag amber">{call.score_said !== null ? 'Said' : 'Sounded'} {said}/5, typed {typed}/5</span>}
        {!call.asked && <span className="ec-tag red">Satisfaction not asked on the call</span>}
        <small>Confidence {Math.round(call.confidence * 100)}%</small>
      </header>
      <p>{call.summary}</p>
      {call.areas && (
        <dl className="sat-heard-areas">{(Object.keys(AREA_NAMES) as AreaKey[]).filter(area => call.areas[area].state !== 'not_discussed').map(area => (
          <div key={area}><dt>{AREA_NAMES[area]}</dt>
            <dd><Sentiment value={call.areas[area].state as Sentiment} /> {call.areas[area].point}{call.areas[area].quote && <q>{call.areas[area].quote}</q>}</dd></div>
        ))}</dl>
      )}
      {call.mismatches.length > 0 && (
        <div className="sat-heard-check"><strong>The typed form disagrees with the call</strong>
          <ul>{call.mismatches.map((m, i) => <li key={i}><b>{FIELD_NAMES[m.field] || m.field}:</b> {m.detail}</li>)}</ul></div>
      )}
      {call.missed.length > 0 && (
        <><h4>Said on the call, not in the typed feedback</h4>
          <ul className="sat-points">{call.missed.map((m, i) => <li key={i}>{m.point}{m.quote && <q>{m.quote}</q>}</li>)}</ul></>
      )}
      {call.people.length > 0 && (
        <><h4>About each person</h4>
          <ul className="sat-heard-people">{call.people.map(person => (
            <li key={person.name}><strong>{person.name}</strong> <small>{person.role}</small> <Sentiment value={person.sentiment} />
              {person.praise.length > 0 && <ul className="sat-points pro">{person.praise.map((p, i) => <li key={i}>{p}</li>)}</ul>}
              {person.concerns.length > 0 && <ul className="sat-points con">{person.concerns.map((c, i) => <li key={i}>{c}</li>)}</ul>}
              {person.quote && <q>{person.quote}</q>}
            </li>
          ))}</ul></>
      )}
      {(call.praise.length > 0 || call.concerns.length > 0) && (
        <><h4>What they said</h4>
          {call.praise.length > 0 && <ul className="sat-points pro">{call.praise.map((p, i) => <li key={i}>{p.point}{p.person && ` (${p.person})`}{p.quote && <q>{p.quote}</q>}</li>)}</ul>}
          {call.concerns.length > 0 && <ul className="sat-points con">{call.concerns.map((c, i) => <li key={i}>{c.point}{c.person && ` (${c.person})`} ({c.severity}){c.quote && <q>{c.quote}</q>}</li>)}</ul>}</>
      )}
      {call.actions.length > 0 && <><h4>Agreed on the call</h4><ul>{call.actions.map((a, i) => <li key={i}>{a}</li>)}</ul></>}
      {call.follow_up && <p className="bad"><b>Follow up:</b> {call.follow_up_reason}</p>}
    </section>
  );
}
const FIELD_NAMES: Record<string, string> = { score: 'Score', tutor: 'Tutor', coach: 'Coach', curriculum: 'Curriculum', overall: 'Overall' };

/** Every review of one learner, across the quarters. */
function LearnerReviews({ review, all, onOpenCase }: { review: Review; all: Review[]; onOpenCase: (id: number) => void }) {
  const history = all.filter(item => item.learner_email === review.learner_email);
  return (
    <>
      <p className="sat-muted">{[review.learner_email, review.programme, review.coach && `Coach: ${review.coach}`, review.organisation].filter(Boolean).join(', ')}</p>
      <ol className="sat-history">
        {history.map(item => (
          <li key={item.id} className={item.id === review.id ? 'current' : undefined}>
            <header>
              <Score score={item.score} />
              <strong>{day(item.completed_at)}</strong>
              {item.ai && <Sentiment value={item.ai.sentiment} />}
              {(item.ai?.follow_up || item.call?.follow_up) && <span className="ec-tag red">Follow up</span>}
              {item.without_call && <span className="ec-tag amber">No call attached</span>}
              {item.call_flagged && <span className="ec-tag red">Call not answered in Zoom</span>}
              <button type="button" onClick={() => onOpenCase(item.case_id)}>Open case</button>
            </header>
            <dl>
              {item.parts ? <>
                <dt>Tutor{item.parts.tutor_rating ? ` (${item.parts.tutor_rating}/5)` : ''}</dt><dd>{item.parts.tutor || '—'}</dd>
                <dt>Coach{item.parts.coach_rating ? ` (${item.parts.coach_rating}/5)` : ''}</dt><dd>{item.parts.coach || '—'}</dd>
                <dt>Curriculum{item.parts.curriculum_rating ? ` (${item.parts.curriculum_rating}/5)` : ''}</dt><dd>{item.parts.curriculum || '—'}</dd>
                <dt>Overall ({item.score}/5)</dt><dd>{item.parts.note || '—'}</dd>
              </> : <>
                <dt>Feedback</dt><dd>{item.feedback || '—'}</dd>
                <dt>Issue raised</dt><dd>{item.issue || '—'}</dd>
                <dt>Agreed action</dt><dd>{item.action || '—'}</dd>
              </>}
              {item.ai && (
                <>
                  <dt>AI reading</dt>
                  <dd>
                    {item.ai.summary}
                    {item.ai.praise.length > 0 && <ul className="sat-points pro">{item.ai.praise.map((p, i) => <li key={i}>{p.point}</li>)}</ul>}
                    {item.ai.concerns.length > 0 && <ul className="sat-points con">{item.ai.concerns.map((c, i) => <li key={i}>{c.point} ({c.severity})</li>)}</ul>}
                  </dd>
                </>
              )}
            </dl>
            {item.call && <HeardOnCall call={item.call} typed={item.score} />}
          </li>
        ))}
      </ol>
    </>
  );
}

/** The director's satisfaction dashboard: every learner satisfaction review, in figures and read by the AI. */
export default function Satisfaction({ csrf, onOpenCase }: { csrf: string; onOpenCase: (id: number) => void }) {
  const [params, setParams] = useSearchParams();
  const tab = TABS.some(([key]) => key === params.get('tab')) ? params.get('tab') as string : 'overview';
  const period = PERIODS.some(([key]) => key === params.get('period')) ? params.get('period') as string : 'all';
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  const [openId, setOpenId] = useState<number | null>(null);
  const [lens, setLens] = useState<Lens | null>(null);
  const { data, error, loading, refresh } = useCallCentre<Dashboard>(`satisfaction-dashboard/?period=${period}`);
  const working = !!(data?.ai.running || data?.ai.requested);
  useEffect(() => {
    if (!working) return undefined;
    const timer = window.setInterval(refresh, 10000);
    return () => window.clearInterval(timer);
  }, [working, refresh]);
  const byId = useMemo(() => new Map((data?.reviews || []).map(r => [r.id, r])), [data]);
  const opened = openId !== null ? byId.get(openId) : undefined;

  const go = (changes: Record<string, string>) => setParams(current => {
    const next = new URLSearchParams(current);
    Object.entries(changes).forEach(([key, value]) => next.set(key, value));
    return next;
  });
  const filterReviews = (change: Partial<Filters>) => {
    setFilters({ ...NO_FILTERS, ...change });
    go({ tab: 'reviews' });
  };

  const periodReviews = useMemo(() => (data ? data.reviews.filter(r => inPeriod(r, data, period)) : []), [data, period]);
  const count = periodReviews.length;
  return (
    <div className="sat">
      <div className="sat-bar">
        <div className="sat-bar-top">
          <div className="sat-periods" role="radiogroup" aria-label="Period">
            {PERIODS.map(([key, label]) => (
              <button key={key} type="button" role="radio" aria-checked={period === key} onClick={() => go({ period: key })}>{label}</button>
            ))}
          </div>
          <span className="sat-muted">{data ? `Updated ${when(data.generated_at)}` : ''}</span>
          <button type="button" onClick={refresh} disabled={loading}>{loading ? 'Refreshing…' : 'Refresh'}</button>
        </div>
        <nav className="sat-tabs" role="tablist" aria-label="Satisfaction views">
          {TABS.map(([key, label]) => (
            <button key={key} type="button" role="tab" aria-selected={tab === key} onClick={() => go({ tab: key })}>
              {label}{key === 'reviews' && data && <b>{count}</b>}
              {key === 'ai' && working && <b className="sat-working">working</b>}
            </button>
          ))}
        </nav>
      </div>
      {error && <p className="ec-alert" role="alert">{data ? `Could not refresh: ${error} Showing the last loaded figures.` : error}</p>}
      {!data ? <p className="sat-empty" role="status">{loading ? 'Loading the satisfaction reviews…' : ''}</p> : (
        <div className={`sat-body${loading ? ' sat-stale' : ''}`} role="tabpanel">
          {tab === 'overview' && <Overview data={data} period={period} onTab={key => go({ tab: key })} onOpen={setOpenId} onFilter={filterReviews} />}
          {tab === 'ai' && <Analysis data={data} reviews={periodReviews} csrf={csrf} onAsked={refresh} onOpen={setOpenId} onLens={setLens} />}
          {tab === 'coaches' && <Coaches data={data} reviews={periodReviews} selected={params.get('coach')} onSelect={name => go({ coach: name })} onLens={setLens} onOpenCase={onOpenCase} />}
          {tab === 'feedback' && <TutorCoachLms data={data} onOpenCase={onOpenCase} />}
          {tab === 'reviews' && <Reviews data={data} period={period} filters={filters} onFilters={setFilters} onOpen={setOpenId} />}
          {tab === 'groups' && (
            <div className="sat-grid sat-halves">
              <GroupTable title="By programme" label="Programme" rows={data.programmes} />
            </div>
          )}
          {tab === 'coverage' && <Coverage data={data} onFilter={filterReviews} />}
        </div>
      )}
      <EvidenceWindow lens={lens} byId={byId} onClose={() => setLens(null)} onLearner={id => { setLens(null); setOpenId(id); }}
        onOpenCase={id => { setLens(null); onOpenCase(id); }} />
      <Dialog open={!!opened} onClose={() => setOpenId(null)} title={opened ? `${opened.learner_name}: satisfaction reviews` : 'Reviews'} className="sat-dialog">
        {opened && data && <LearnerReviews review={opened} all={data.reviews} onOpenCase={id => { setOpenId(null); onOpenCase(id); }} />}
      </Dialog>
    </div>
  );
}
