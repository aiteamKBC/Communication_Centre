// The satisfaction feedback forms, and the questions each call asks.
import { caseKind } from './model';

/** A review's form. A learner's: a rating out of 5 and what they said for each of their tutor, their coach, the
 * curriculum and the course overall (the overall rating is the `score`, its words the `note`). An employer's: the
 * score, what they said, any issue and the agreed action. */
export type FeedbackForm = { score: string; note: string; tutor: string; coach: string; curriculum: string; problem: string; action: string;
  tutorRating: string; coachRating: string; curriculumRating: string };
export const EMPTY_FEEDBACK: FeedbackForm = { score: '', note: '', tutor: '', coach: '', curriculum: '', problem: '', action: '',
  tutorRating: '', coachRating: '', curriculumRating: '' };
export const SCORES = [['1', 'Very dissatisfied'], ['2', 'Dissatisfied'], ['3', 'Neutral'], ['4', 'Satisfied'], ['5', 'Very satisfied']];
export const RATINGS = [['1', 'Very poor'], ['2', 'Poor'], ['3', 'OK'], ['4', 'Good'], ['5', 'Very good']];

/** What is still missing from the form ('' when it can be saved), checked as the server checks it. On a call the
 * learner's tutor and coach feedback are the call's own questions (`shared`), so they are not checked here. */
export function feedbackProblem(form: FeedbackForm, employer = false, shared = false) {
  if (employer) {
    if (!form.score) return 'Choose the satisfaction score they gave.';
    if (form.note.trim().length < 10) return 'Write what they said (at least 10 characters).';
    if (!form.problem.trim()) return 'Write any issue they raised, or None.';
    if (!form.action.trim()) return 'Write the agreed action, or No action needed.';
    return '';
  }
  if (!shared && !form.tutorRating) return 'Choose the rating they gave their tutor.';
  if (!shared && form.tutor.trim().length < 2) return 'Write what they said about their tutor.';
  if (!shared && !form.coachRating) return 'Choose the rating they gave their coach.';
  if (!shared && form.coach.trim().length < 2) return 'Write what they said about their coach.';
  if (!form.curriculumRating) return 'Choose the rating they gave the curriculum.';
  if (form.curriculum.trim().length < 2) return 'Write what they said about the curriculum.';
  if (!form.score) return 'Choose their overall rating of the course.';
  if (form.note.trim().length < 10) return 'Write their overall feedback on the course (at least 10 characters).';
  return '';
}

/** The form as the server takes it. */
export function feedbackPayload(form: FeedbackForm, employer = false) {
  return employer
    ? { score: Number(form.score), note: form.note, problem: form.problem, agreed_action: form.action }
    : { score: Number(form.score), note: form.note, tutor: form.tutor, coach: form.coach, curriculum: form.curriculum,
      tutor_rating: form.tutorRating ? Number(form.tutorRating) : null, coach_rating: form.coachRating ? Number(form.coachRating) : null,
      curriculum_rating: form.curriculumRating ? Number(form.curriculumRating) : null };
}

/** What a call asks the learner about, once for the call: the tutor, the coach or the LMS. */
export type Subject = 'tutor' | 'coach' | 'lms';
export const SUBJECTS: Subject[] = ['tutor', 'coach', 'lms'];
export const SUBJECT_LABELS: Record<Subject, string> = { tutor: 'Tutor', coach: 'Coach', lms: 'LMS' };
/** Which subject each kind of case asks about when it is discussed (services.CASE_SUBJECTS). */
export const CASE_SUBJECTS: Record<string, Subject[]> = {
  attendance: ['tutor'], pr: ['coach'], mcm: ['coach'], pr_missed: ['coach'], mcm_missed: ['coach'], epa: ['coach'],
  tech_support: ['lms'], signature: ['tutor', 'coach'], otj: ['tutor', 'coach'], reminder: ['coach'],
};

/** What this case asks about: its kind's subjects, less the coach when the learner gave that feedback this week
 * (a missed coaching meeting or progress review, ``coach_given``). An optional call asks nothing. */
export function caseSubjects(c: CallCase): Subject[] {
  if (c.optional) return [];
  const all = CASE_SUBJECTS[caseKind(c)] || [];
  return c.coach_given ? all.filter(subject => subject !== 'coach') : all;
}
/** The answer to one subject's question: a rating out of 5 and what they said, or that they would not give feedback
 * now and why (`reason`, services.DECLINE_REASONS). "Will call us back" keeps the question owed until they do. */
export type SubjectAnswer = { rating: string; text: string; declined: boolean; reason: string };
export const EMPTY_ANSWER: SubjectAnswer = { rating: '', text: '', declined: false, reason: '' };
export const DECLINE_REASONS: [string, string][] = [
  ['busy', 'Busy, no time now'], ['call_back', 'Will call us back to give it'], ['refused', 'Did not want to give feedback'],
];
/** What is still missing from one subject's answer ('' when it can be saved), checked as the server checks it. */
export function answerProblem(subject: Subject, answer: SubjectAnswer, rated = true) {
  const label = SUBJECT_LABELS[subject];
  if (answer.declined) return answer.reason ? '' : `${label}: choose why they would not give feedback.`;
  if (rated && !answer.rating) return `${label}: choose the rating they gave, or tick that they would not give feedback now.`;
  return answer.text.trim().length < 2 ? `${label}: write what they said.` : '';
}
/** One subject's answer as the server takes it. */
export const answerPayload = (answer: SubjectAnswer) => (answer.declined
  ? { rating: null, text: answer.text.trim(), declined: true, reason: answer.reason }
  : { rating: answer.rating ? Number(answer.rating) : null, text: answer.text.trim(), declined: false, reason: '' });

/** A case, as much of it as the questions need. */
type CallCase = { source_type: string; missed_review?: string; issue_date?: string | null; missed_lecture?: { module: string; title: string; tutor?: string } | null;
  optional?: boolean; coach_given?: { at: string; rating: number; by: string } | null };

const day = (date: string) => new Date(`${date.slice(0, 10)}T12:00:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });

/** What the question is asked for: "3 missed lectures (Data modelling 4 Dec, …)", "a missed monthly coaching meeting". */
const REASONS: Record<string, [string, string]> = {
  attendance: ['missed lecture', 'missed lectures'], pr: ['progress review due', 'progress reviews due'],
  mcm: ['monthly coaching meeting due', 'monthly coaching meetings due'], pr_missed: ['missed progress review', 'missed progress reviews'],
  mcm_missed: ['missed coaching meeting', 'missed coaching meetings'], epa: ['EPA preparation', 'EPA preparation'],
  tech_support: ['technical issue', 'technical issues'], signature: ['review to sign', 'reviews to sign'],
  otj: ['off-the-job hours', 'off-the-job hours'], reminder: ['appointment tomorrow', 'appointments tomorrow'],
};
function reasonText(cases: CallCase[]) {
  const kinds = [...new Set(cases.map(c => caseKind(c)))];
  return kinds.map(kind => {
    const same = cases.filter(c => caseKind(c) === kind);
    const [one, many] = REASONS[kind] || [kind, kind];
    const lectures = kind === 'attendance' ? same.map(c => [c.missed_lecture?.title || c.missed_lecture?.module, c.issue_date && day(c.issue_date)]
      .filter(Boolean).join(' ')).filter(Boolean) : [];
    return `${same.length > 1 && one !== many ? `${same.length} ${many}` : one}${lectures.length ? ` (${lectures.join(', ')})` : ''}`;
  }).join(', ');
}

/** The subjects these cases ask about, each once, with the cases that ask it (in the order tutor, coach, LMS). */
export function callSubjects<C extends CallCase>(cases: C[]): { subject: Subject; cases: C[] }[] {
  return SUBJECTS.map(subject => ({ subject, cases: cases.filter(c => caseSubjects(c).includes(subject)) }))
    .filter(item => item.cases.length > 0);
}

/** The question to ask about a subject, for the cases on the call that ask it. */
/** The tutors of these cases' missed lectures, by name (from the LMS module), in the order they first appear. */
export function tutorNames(cases: CallCase[]) {
  return [...new Set(cases.map(c => c.missed_lecture?.tutor?.trim() || '').filter(Boolean))];
}
export const names = (list: string[]) => (list.length > 1 ? `${list.slice(0, -1).join(', ')} and ${list[list.length - 1]}` : list[0] || '');

/** Who the question is about, by name: the lectures' tutors, the learner's coach; empty when unknown or the LMS. */
export function subjectPeople(subject: Subject, cases: CallCase[], coach = '') {
  if (subject === 'tutor') return names(tutorNames(cases));
  return subject === 'coach' ? coach.trim() : '';
}

export function subjectQuestion(subject: Subject, cases: CallCase[], coach = '') {
  const name = coach.trim() || 'your coach';
  const why = cases.length ? `For the ${reasonText(cases)}: ` : '';
  if (subject === 'tutor') {
    const tutors = tutorNames(cases);
    const who = !tutors.length ? 'your tutor' : tutors.length === 1 ? `${tutors[0]} as your tutor` : `your tutors (${names(tutors)})`;
    return `${why}on a scale of 1 to 5, how would you rate ${who} and their sessions, and why?${cases.some(c => c.source_type === 'attendance')
      ? ` Was missing the session anything to do with ${tutors.length === 1 ? tutors[0] : 'the tutor'}?` : ''}`;
  }
  if (subject === 'coach') return `${why}on a scale of 1 to 5, how would you rate ${name} as your coach, and why?`;
  return `${why}on a scale of 1 to 5, how is the LMS working for you now, and what is still hard to use?`;
}

/** The satisfaction review's own questions: a rating out of 5 and why for the tutor, coach, curriculum and overall. */
export function reviewQuestions(coach = '', asked: Subject[] = [], tutors: string[] = []) {
  const name = coach.trim() || 'your coach';
  const tutor = !tutors.length ? 'your tutor' : tutors.length === 1 ? tutors[0] : `your tutors (${names(tutors)})`;
  return [
    ...(asked.includes('tutor') ? [] : [['Tutor', `On a scale of 1 to 5, how do you rate ${tutor} and their sessions, and why?`]]),
    ...(asked.includes('coach') ? [] : [['Coach', `On a scale of 1 to 5, how do you rate ${name} as your coach, and why?`]]),
    ['Curriculum', 'On a scale of 1 to 5, how do you rate the course content and modules, and why?'],
    ['Overall', 'On a scale of 1 to 5, how satisfied are you with your course overall: what is going well, and what could be better?'],
  ] as [string, string][];
}
