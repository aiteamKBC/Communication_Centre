import { useState } from 'react';
import type { FormEvent } from 'react';
import type { HeldFeedback } from '../api';
import { caseAction } from './actions';
import type { Session } from './actions';
import { when } from './model';
import { EMPTY_FEEDBACK, RATINGS, SCORES, SUBJECT_LABELS, callSubjects, feedbackPayload, feedbackProblem, names, reviewQuestions, subjectQuestion } from './feedbackForm';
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

/** One subject's question on the call form: a rating out of 5 (required when a case asks it, unless they would not
 * say) and what they said. */
export function SubjectFields({ subject, answer, onChange, rated, why, idPrefix }: {
  subject: Subject; answer: SubjectAnswer; onChange: (answer: SubjectAnswer) => void; rated: boolean; why: string; idPrefix: string;
}) {
  return (
    <fieldset className="ed-subject">
      <legend>{SUBJECT_LABELS[subject]}{why && <small> · {why}</small>}</legend>
      <label htmlFor={`${idPrefix}-rating`}>Rating{rated && !answer.declined ? '' : ' (optional)'}
        <select id={`${idPrefix}-rating`} value={answer.rating} onChange={event => onChange({ ...answer, rating: event.target.value })}>
          <option value="">Choose a rating</option>
          {RATINGS.map(([value, label]) => <option key={value} value={value}>{value} — {label}</option>)}
        </select>
      </label>
      <label className="wide">{answer.declined ? 'What they said when they would not say' : 'What they said'}
        <textarea rows={2} maxLength={3500} value={answer.text} onChange={event => onChange({ ...answer, text: event.target.value })}
          placeholder={subject === 'lms' ? 'In their words: what works, what is still hard' : `In their words: about the ${subject}`} />
      </label>
      {rated && (
        <label className="ed-subject-declined">
          <input type="checkbox" checked={answer.declined} onChange={event => onChange({ ...answer, declined: event.target.checked })} />
          {' '}They would not give a rating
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
  return <>
    <label className="wide" htmlFor={`${idPrefix}-score`}>Satisfaction score
      <select id={`${idPrefix}-score`} required value={form.score} onChange={set('score')}>
        <option value="">Choose a score</option>
        {SCORES.map(([value, label]) => <option key={value} value={value}>{value} — {label}</option>)}
      </select>
    </label>
    {employer ? <>
      {text('note', 'Employer feedback: what they said', 'In their words: what is going well, what is not, about whom', 3)}
      {text('problem', 'Issue raised (write None if there is no issue)')}
      {text('action', 'Agreed action, owner and date (or No action needed)')}
    </> : <>
      {!shared && text('tutor', tutors.length ? `Tutor: what they said about ${names(tutors)} and their sessions` : 'Tutor: what they said about their tutor and sessions')}
      {!shared && text('coach', coach.trim() ? `Coach: what they said about ${coach.trim()}` : 'Coach: what they said about their coach')}
      {text('curriculum', 'Curriculum: what they said about the course content and modules')}
      {text('note', 'Overall feedback on the course', 'In their words: what is going well, what could be better', 3)}
    </>}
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
