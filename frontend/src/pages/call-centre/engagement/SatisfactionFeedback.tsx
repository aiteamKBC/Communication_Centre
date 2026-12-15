import { useState } from 'react';
import type { FormEvent, ReactNode } from 'react';
import type { HeldFeedback } from '../api';
import { caseAction } from './actions';
import type { Session } from './actions';
import { when } from './model';
import { DECLINE_REASONS, EMPTY_FEEDBACK, RATINGS, SCORES, SUBJECT_LABELS, callSubjects, feedbackPayload, feedbackProblem, names, reviewQuestions, subjectQuestion } from './feedbackForm';
import type { FeedbackForm, Subject, SubjectAnswer } from './feedbackForm';

/** The reminder that the learner's satisfaction review (or the employer's feedback) is due: ask for it on this call. */
export function AskForFeedback({ name, employer = false }: { name: string; employer?: boolean }) {
  return (
    <div className="ed-ask-feedback" role="note">
      <strong>★ {employer ? 'Employer feedback' : 'Satisfaction review'} due: ask {name} for their feedback on this call</strong>
    </div>
  );
}

type QuestionCase = Parameters<typeof callSubjects>[0][number];

/** The questions to ask on this call: each case's subject once (three missed lectures: the tutor once), then the
 * satisfaction review's own questions when it is due. Nothing when the call asks nothing. */
export function CallQuestions({ name, cases, coach = '', review = null, tutors = [] }: {
  name: string; cases: QuestionCase[]; coach?: string; review?: 'learner' | 'employer' | null;
  /** The learner's tutors (their review's), to ask about them by name. */
  tutors?: string[];
}) {
  const subjects = callSubjects(cases);
  if (!subjects.length && !review) return null;
  const asked = subjects.map(item => item.subject);
  return (
    <div className="ed-ask-feedback" role="note">
      {review && <strong>★ {review === 'employer' ? 'Employer feedback' : 'Satisfaction review'} due: ask {name} for their feedback on this call</strong>}
      {subjects.length > 0 && <>
        <strong>{review ? 'Also ask' : `Ask ${name}`}, once for this call:</strong>
        <ol>{subjects.map(item => (
          <li key={item.subject}><span className="ed-ask-area">{SUBJECT_LABELS[item.subject]}</span> {subjectQuestion(item.subject, item.cases, coach)}</li>
        ))}</ol>
      </>}
      {review === 'learner' && <>
        {subjects.length > 0 && <strong>Satisfaction review:</strong>}
        <ol>{reviewQuestions(coach, asked, tutors).map(([area, text]) => (
          <li key={area}><span className="ed-ask-area">{area}</span> {text}</li>
        ))}</ol>
      </>}
      <small>If they answer, these are required to save the call. The AI also reads the call and adds what they said.</small>
    </div>
  );
}

/** One subject's question: a rating out of 5 and what they said; or, ticked, that they would not give feedback now and
 * why ("will call us back" keeps it owed: it is asked again when they ring). */
export function SubjectFields({ subject, answer, onChange, rated, why, idPrefix, decline = true }: {
  subject: Subject; answer: SubjectAnswer; onChange: (answer: SubjectAnswer) => void; rated: boolean; why: string; idPrefix: string;
  /** Offers "they would not give feedback now" (with why). */
  decline?: boolean;
}) {
  return (
    <fieldset className="ed-subject">
      <legend>{SUBJECT_LABELS[subject]}{why && <small> · {why}</small>}</legend>
      {answer.declined ? (
        <label htmlFor={`${idPrefix}-reason`}>Why not now
          <select id={`${idPrefix}-reason`} value={answer.reason} onChange={event => onChange({ ...answer, reason: event.target.value })}>
            <option value="">Choose why</option>
            {DECLINE_REASONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
          {answer.reason === 'call_back' && <small>It stays open: when they ring back, this question appears in their case to fill in.</small>}
        </label>
      ) : <>
        <label htmlFor={`${idPrefix}-rating`}>Rating{rated ? '' : ' (optional)'}
          <select id={`${idPrefix}-rating`} value={answer.rating} onChange={event => onChange({ ...answer, rating: event.target.value })}>
            <option value="">Choose a rating</option>
            {RATINGS.map(([value, label]) => <option key={value} value={value}>{value} — {label}</option>)}
          </select>
        </label>
        <label className="wide">What they said
          <textarea rows={2} maxLength={3500} value={answer.text} onChange={event => onChange({ ...answer, text: event.target.value })}
            placeholder={subject === 'lms' ? 'In their words: what works, what is still hard' : `In their words: about the ${subject}`} />
        </label>
      </>}
      {decline && (
        <label className="ed-subject-declined">
          <input type="checkbox" checked={answer.declined} onChange={event => onChange({ ...answer, declined: event.target.checked, reason: '' })} />
          {' '}They would not give feedback now
        </label>
      )}
    </fieldset>
  );
}

/** The form's fields, for the review's own form and for the call form. On the call form (`shared`) the learner's
 * tutor and coach feedback are the call's questions about them, asked once above. */
export function FeedbackFields({ form, onChange, employer = false, shared = false, idPrefix, tutors = [], coach = '' }: {
  form: FeedbackForm; onChange: (form: FeedbackForm) => void; employer?: boolean; shared?: boolean; idPrefix: string;
  /** Who the learner's tutor and coach feedback is about, by name (from the LMS); the plain words when unknown. */
  tutors?: string[]; coach?: string;
}) {
  const set = (key: keyof FeedbackForm) => (event: { target: { value: string } }) => onChange({ ...form, [key]: event.target.value });
  const text = (key: keyof FeedbackForm, label: string, placeholder = '', rows = 2) => (
    <label className="wide">{label}
      <textarea required maxLength={3500} rows={rows} value={form[key]} onChange={set(key)} placeholder={placeholder} />
    </label>
  );
  const score = (key: keyof FeedbackForm, label: string, choices = RATINGS) => (
    <label className="wide" htmlFor={`${idPrefix}-${key}`}>{label}
      <select id={`${idPrefix}-${key}`} required value={form[key]} onChange={set(key)}>
        <option value="">Choose a rating</option>
        {choices.map(([value, name]) => <option key={value} value={value}>{value} — {name}</option>)}
      </select>
    </label>
  );
  // A learner's review: each of the tutor, coach, curriculum and the course overall rated out of 5, with what they said.
  const section = (title: string, rating: ReactNode, words: ReactNode) => (
    <fieldset className="ed-subject ed-review-part"><legend>{title}</legend>{rating}{words}</fieldset>
  );
  const tutorName = tutors.length ? names(tutors) : 'their tutor';
  const coachName = coach.trim() || 'their coach';
  if (!employer) return <>
    {!shared && section('Tutor', score('tutorRating', `Rating of ${tutorName}`),
      text('tutor', tutors.length ? `What they said about ${tutorName} and their sessions` : 'What they said about their tutor and sessions'))}
    {!shared && section('Coach', score('coachRating', `Rating of ${coachName}`), text('coach', `What they said about ${coachName}`))}
    {section('Curriculum', score('curriculumRating', 'Rating of the course content and modules'),
      text('curriculum', 'What they said about the course content and modules'))}
    {section('Overall', score('score', 'Overall rating of the course', SCORES),
      text('note', 'What they said overall', 'In their words: what is going well, what could be better', 3))}
  </>;
  return <>
    <label className="wide" htmlFor={`${idPrefix}-score`}>Satisfaction score
      <select id={`${idPrefix}-score`} required value={form.score} onChange={set('score')}>
        <option value="">Choose a score</option>
        {SCORES.map(([value, label]) => <option key={value} value={value}>{value} — {label}</option>)}
      </select>
    </label>
    {text('note', 'Employer feedback: what they said', 'In their words: what is going well, what is not, about whom', 3)}
    {text('problem', 'Issue raised (write None if there is no issue)')}
    {text('action', 'Agreed action, owner and date (or No action needed)')}
  </>;
}

export default function SatisfactionFeedback({ caseId, name, employer = false, session, onSaved, command = 'complete_feedback', extra = false, held = null, tutors = [], coach = '' }: {
  caseId: number; name: string; employer?: boolean; session: Session;
  /** The learner's tutors and coach, named in the form. */
  tutors?: string[]; coach?: string;
  /** Feedback already saved on this review and waiting for Zoom, or dropped because the call was not answered. */
  held?: HeldFeedback | null;
  /** `held`: given straight after the call, it completes the review once Zoom reports the call answered. */
  onSaved: (held?: boolean) => void;
  /** `extra_feedback` on an optional call whose learner's review is already done: kept with the call only. */
  command?: string; extra?: boolean;
}) {
  const who = employer ? 'Employer' : 'Learner';
  const [form, setForm] = useState<FeedbackForm>(EMPTY_FEEDBACK);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  // Saved here and waiting for Zoom; `editing` shows the form again to replace what was saved.
  const [savedAt, setSavedAt] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const waiting = savedAt ? { at: savedAt, by: '' } : held?.state === 'held' ? held : null;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy || session.preview || !session.canAct) return;
    setBusy(true);
    setError('');
    try {
      const missing = feedbackProblem(form, employer);
      if (missing) throw new Error(missing);
      const result = await caseAction(session, caseId, command, feedbackPayload(form, employer));
      if (result.held) {
        setSavedAt(new Date().toISOString());
        setEditing(false);
      }
      onSaved(!!result.held);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Feedback could not be saved.');
    } finally {
      setBusy(false);
    }
  }

  if (waiting && !editing) {
    return <>
      <h2>{who} feedback saved</h2>
      <p role="status">Saved {when(waiting.at)}{waiting.by ? ` by ${waiting.by}` : ''}. It completes this review as soon as Zoom
        confirms the call was answered, usually within a few minutes. You do not need to wait here or save it again.</p>
      <p className="ec-muted">If Zoom reports the call as not answered, the review stays open and this page says so.</p>
      <button type="button" disabled={session.preview || !session.canAct} onClick={() => setEditing(true)}>Change the feedback</button>
    </>;
  }

  return <>
    <h2>Complete {who.toLowerCase()} feedback</h2>
    {held?.state === 'dropped' && !savedAt && <p className="ec-alert" role="alert">
      The feedback saved {when(held.at)} was not used: Zoom reported the call as not answered. Call again, then complete the review.</p>}
    <p>{extra
      ? `${name}: their review is already done for this period, so this feedback is kept with the call and changes no dates.`
      : `${name}: saving completes this review once Zoom confirms the call was answered (you do not need to wait); the next is due in three calendar months.`}</p>
    <form className="ec-form" onSubmit={event => void submit(event)}>
      <fieldset disabled={busy || session.preview || !session.canAct} style={{ display: 'contents' }}>
        <FeedbackFields form={form} onChange={setForm} employer={employer} idPrefix={`fb-${caseId}`} tutors={tutors} coach={coach} />
        {error && <p className="ec-alert wide" role="alert">{error}</p>}
        <button type="submit" className="primary">{busy ? 'Saving…' : 'Complete review'}</button>
      </fieldset>
    </form>
  </>;
}
