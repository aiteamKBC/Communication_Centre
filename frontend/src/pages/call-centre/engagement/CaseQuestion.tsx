import { useState } from 'react';
import type { OverviewCase } from '../api';
import { caseAction } from './actions';
import type { Session } from './actions';
import { CASE_SUBJECTS, DECLINE_REASONS, caseSubjects, EMPTY_ANSWER, SUBJECT_LABELS, answerPayload, answerProblem, subjectPeople, subjectQuestion } from './feedbackForm';
import type { Subject, SubjectAnswer } from './feedbackForm';
import { SubjectFields } from './SatisfactionFeedback';
import { caseKind, issueLabel, when } from './model';

const declineLabel = (reason = '') => DECLINE_REASONS.find(([value]) => value === reason)?.[1] || 'Would not give feedback';

type Saved = { rating: number | null; text: string; declined: boolean; reason?: string };
type QuestionCase = Pick<OverviewCase, 'id' | 'source_type' | 'coach' | 'issue_name' | 'issue_date' | 'missed_lecture' | 'optional' | 'missed_review' | 'coach_given'>;
type Props = {
  /** This case, the open cases on the call being made (none before the call), and the learner's open cases (the
   * question is shown once among them before the call too). */
  c: QuestionCase; onCall: QuestionCase[]; related?: QuestionCase[];
  /** The answers already saved in the call's cases. */
  saved: Partial<Record<Subject, Saved>>;
  session: Session; notify: (message: string, error?: boolean) => void; onSaved: () => void;
};

/** A case's own question, in the case, with its form right under it: a rating out of 5 and what the learner said about
 * its subject (a missed lecture: the tutor; a review, coaching meeting or EPA: the coach; a technical issue: the LMS).
 * Asked once: the first case asking it holds the form and the answer goes on every case asking it (on the call, or the
 * learner's open cases). The AI later checks it against the call's recording and adds what it leaves out. */
export default function CaseQuestion({ c, onCall, related = [], saved, session, notify, onSaved }: Props) {
  const subjects = caseSubjects(c);
  const given = c.coach_given;
  const note = given && !c.optional && (
    <p className="lf-question-pointer">Coach feedback: not asked again. They gave it on {new Date(given.at).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })}
      {' '}({given.rating}/5, {given.by}), within the last week.</p>
  );
  if (!subjects.length) return note || null;
  return <>{note}{subjects.map(subject => (
    <Question key={subject} subject={subject} c={c} onCall={onCall} related={related} saved={saved[subject]} session={session} notify={notify} onSaved={onSaved} />
  ))}</>;
}

function Question({ subject, c, onCall, related = [], saved, session, notify, onSaved }: Omit<Props, 'saved'> & { subject: Subject; saved?: Saved }) {
  const [answer, setAnswer] = useState<SubjectAnswer>(EMPTY_ANSWER);
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const calling = onCall.some(item => item.id === c.id);
  // The cases asking it: on the call, or before it the learner's open cases. The one whose own subject it is first (a
  // missed lecture holds the tutor question, not a missing signature), then the oldest.
  const pool = calling ? onCall : related.some(item => item.id === c.id) ? related : [c];
  const group = pool.filter(item => caseSubjects(item).includes(subject))
    .sort((a, b) => Number(CASE_SUBJECTS[caseKind(a)][0] !== subject) - Number(CASE_SUBJECTS[caseKind(b)][0] !== subject) || a.id - b.id);
  const first = group[0]?.id === c.id;
  const label = SUBJECT_LABELS[subject];
  const others = group.length > 1 ? `Asked once for the ${group.length} cases${calling ? ' on this call' : ''} that ask about the ${label.toLowerCase()}` : '';
  if (!first) {
    return <p className="lf-question-pointer">{label} feedback: asked once, in {issueLabel(group[0])} above.</p>;
  }

  async function save() {
    const missing = answerProblem(subject, answer);
    if (missing) {
      notify(missing, true);
      return;
    }
    setBusy(true);
    try {
      await caseAction(session, c.id, 'answer_question', {
        subject, answer: answerPayload(answer),
        case_ids: group.map(item => item.id),
      });
      setAnswer(EMPTY_ANSWER);
      setEditing(false);
      notify(`${label} feedback saved${group.length > 1 ? ` on ${group.length} cases` : ''}.`);
      onSaved();
    } catch (failure) {
      notify(failure instanceof Error ? failure.message : 'The feedback could not be saved.', true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="lf-question" aria-label={`${label} feedback`}>
      <h4>{label} feedback{subjectPeople(subject, group, c.coach) && <span className="lf-question-who">: {subjectPeople(subject, group, c.coach)}</span>}
        {' '}<small>rating out of 5 and what they said</small></h4>
      <p className="lf-question-ask">{subjectQuestion(subject, group, c.coach)}</p>
      {saved && !editing ? (
          <p className="lf-question-saved">
            <strong>{saved.rating ? `${saved.rating}/5` : declineLabel(saved.reason)}</strong>{saved.text && saved.text !== declineLabel(saved.reason) ? ` · ${saved.text}` : ''}
            {others && <small> · {others}</small>}
            <button type="button" className="ed-sheet-link" disabled={busy || session.preview} onClick={() => {
              setAnswer({ rating: saved.rating ? String(saved.rating) : '', text: saved.declined ? '' : saved.text, declined: saved.declined, reason: saved.reason || '' });
              setEditing(true);
            }}>Change</button>
          </p>
        ) : (
          <>
            {others && <small className="ec-muted">{others}.</small>}
            <SubjectFields subject={subject} answer={answer} onChange={setAnswer} rated why="" idPrefix={`case-q-${c.id}-${subject}`} />
            <small className="ec-muted lf-question-note">The AI checks this against the call’s recording and adds anything the learner said that is missing, marked as added by AI.</small>
            <div className="ec-buttons">
              <button type="button" className="primary" disabled={busy || session.preview || !session.canAct} onClick={() => void save()}>
                {busy ? 'Saving…' : `Save ${label.toLowerCase()} feedback`}
              </button>
              {editing && <button type="button" disabled={busy} onClick={() => setEditing(false)}>Cancel</button>}
            </div>
          </>
        )}
    </section>
  );
}

type Owed = { subject: Subject; event_id: number; case_ids: number[]; at: string; by: string };

/** Feedback the learner said they would call back with: each question shown until it is answered, so when they ring
 * the specialist takes it here, whatever became of the cases it was asked for. */
export function OwedFeedback({ caseId, owed, session, notify, onSaved }: {
  caseId: number; owed: Owed[] | undefined; session: Session; notify: (message: string, error?: boolean) => void; onSaved: () => void;
}) {
  if (!owed?.length) return null;
  return (
    <section className="lf-owed" aria-label="Feedback they will call back with">
      <h3>Feedback they said they would call back with</h3>
      {owed.map(item => <OwedQuestion key={item.subject} item={item} caseId={caseId} session={session} notify={notify} onSaved={onSaved} />)}
    </section>
  );
}

function OwedQuestion({ item, caseId, session, notify, onSaved }: {
  item: Owed; caseId: number; session: Session; notify: (message: string, error?: boolean) => void; onSaved: () => void;
}) {
  const [answer, setAnswer] = useState<SubjectAnswer>(EMPTY_ANSWER);
  const [busy, setBusy] = useState(false);
  const label = SUBJECT_LABELS[item.subject];
  async function save() {
    const missing = answerProblem(item.subject, answer);
    if (missing) {
      notify(missing, true);
      return;
    }
    setBusy(true);
    try {
      await caseAction(session, caseId, 'answer_owed', { subject: item.subject, answer: answerPayload(answer) });
      notify(`${label} feedback saved.`);
      setAnswer(EMPTY_ANSWER);
      onSaved();
    } catch (failure) {
      notify(failure instanceof Error ? failure.message : 'The feedback could not be saved.', true);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="lf-question">
      <h4>{label} feedback <small>asked {when(item.at)}{item.by ? ` by ${item.by}` : ''}, for {item.case_ids.length} case{item.case_ids.length === 1 ? '' : 's'}</small></h4>
      <SubjectFields subject={item.subject} answer={answer} onChange={setAnswer} rated why="" idPrefix={`owed-${caseId}-${item.subject}`} />
      <div className="ec-buttons">
        <button type="button" className="primary" disabled={busy || session.preview || !session.canAct} onClick={() => void save()}>
          {busy ? 'Saving…' : `Save ${label.toLowerCase()} feedback`}
        </button>
      </div>
    </div>
  );
}
