// Words for Full case: what a case is about, its state, and its history in plain language.
import type { Case } from '../api';
import { appointmentTime, callResult, human, longDate, shortDate } from './model';

export const STATUS_NAMES: Record<string, string> = {
  new: 'To call', in_progress: 'Being worked', pending_learner: 'Callback booked', pending_verification: 'Waiting for proof',
  ai_suggested_close: 'AI suggests closing', resolved: 'Closed', unreachable: 'Unreachable', escalated: 'Escalated',
};

/** The day or meeting a case is about, in one line. */
export function caseWhen(c: Pick<Case, 'source_type' | 'issue_name' | 'issue_date' | 'booking_at' | 'missed_lecture'>) {
  if (c.source_type === 'reminder' && c.booking_at) return `${c.issue_name} · ${appointmentTime(c.booking_at)}`;
  if (c.source_type === 'attendance') {
    const title = c.missed_lecture?.title || c.missed_lecture?.module || c.issue_name;
    return [c.issue_date ? `Lecture ${shortDate(c.issue_date)}` : 'Lecture', title].filter(Boolean).join(' · ');
  }
  return [c.issue_name, c.issue_date ? shortDate(c.issue_date) : ''].filter(Boolean).join(' · ');
}

/** When the call is due, or how late it is. */
export function dueText(c: Pick<Case, 'status' | 'sla_breached' | 'sla_days_overdue' | 'due_at' | 'next_followup_at'>) {
  if (c.status === 'resolved') return '';
  if (c.next_followup_at && Date.parse(c.next_followup_at) > Date.now()) return `Back on ${longDate(c.next_followup_at)}`;
  if (c.sla_breached) return `${c.sla_days_overdue} ${c.sla_days_overdue === 1 ? 'day' : 'days'} late`;
  return `Call by ${longDate(c.due_at)}`;
}

const EVENT_NAMES: Record<string, string> = {
  created: 'Case opened', dial_requested: 'Call started', call_saved: 'Call saved', outcome: 'Outcome recorded',
  outcome_pending: 'Outcome waiting for Zoom', outcome_pending_dropped: 'Outcome not applied', outcome_call_linked: 'Zoom call attached',
  outcome_call_mismatch: 'Outcome does not match Zoom', feedback_call_linked: 'Zoom call attached',
  feedback_call_mismatch: 'Feedback on a call Zoom reports not answered',
  not_discussed: 'Not discussed',
  resolved: 'Closed', reopened: 'Reopened', note: 'Note', claimed: 'Taken', released: 'Released', session_booked: 'Session booked',
  meeting_cancelled: 'Meeting cancelled', meeting_rescheduled: 'Meeting moved', employer_check: 'Employer step',
  employer_dialled: 'Employer rung', email_dry_run: 'Email (dry run)', email_requested: 'Email sent', reminder_eligibility_changed: 'Reminder changed',
  learner_feedback_completed: 'Satisfaction feedback completed', employer_feedback_completed: 'Employer feedback completed',
  phone_changed: 'Phone number changed', feedback_ai_added: 'Added by AI from the call', case_feedback_ai_added: 'Feedback checked by AI against the call', case_feedback: 'Feedback asked on the call',
};
export const eventName = (kind: string) => EVENT_NAMES[kind] || human(kind);

const EMPLOYER_RESULTS: Record<string, string> = {
  confirmed: 'Employer confirmed', cannot_attend: 'Employer says the learner cannot attend', no_answer: 'No answer from the employer',
  not_reachable: 'Employer could not be reached', no_manager: 'No line manager on record',
};

/** The useful part of an event's data, in words. */
export function eventText(kind: string, data: Record<string, unknown>) {
  const text = (key: string) => (data[key] === undefined || data[key] === null ? '' : String(data[key]));
  if (kind === 'employer_check') return [EMPLOYER_RESULTS[text('result')] || human(text('result')), text('note')].filter(Boolean).join(': ');
  if (kind === 'meeting_rescheduled' && text('to')) return `Moved to ${appointmentTime(text('to'))}`;
  if (kind === 'meeting_cancelled') return text('reason');
  if (kind === 'phone_changed') {
    const number = (key: string) => (text(key) ? `+${text(key)}` : 'no number');
    return [`${number('previous')} → ${number('phone')}`, data.restored ? 'the LMS/Aptem number again' : '', text('note')].filter(Boolean).join(' · ');
  }
  if (kind === 'case_feedback') {
    // The question this case asked on the call (once for every case asking it): about the tutor, the coach or the LMS.
    const subject = ({ tutor: 'Tutor', coach: 'Coach', lms: 'LMS' } as Record<string, string>)[text('subject')] || human(text('subject'));
    const declined = ({ busy: 'busy, no time now', call_back: 'will call us back to give it', refused: 'did not want to give feedback' } as Record<string, string>)[text('reason')];
    return [`${subject}: ${data.rating ? `${text('rating')}/5` : data.declined ? declined || 'would not give feedback' : 'not rated'}`,
      data.declined && declined && text('text').toLowerCase() === declined ? '' : text('text'),
      data.owed_from ? 'given when they called back' : ''].filter(Boolean).join(' · ');
  }
  if (kind === 'feedback_ai_added') {
    // What the AI heard on the call that the typed feedback leaves out: always shown as the AI's, never as typed.
    const list = (key: string) => (Array.isArray(data[key]) ? (data[key] as string[]) : []);
    return [text('summary'),
      data.asked === false ? 'Satisfaction was not asked on the call' : '',
      data.score_said ? `They said ${text('score_said')}/5` : data.score_heard ? `Sounded ${text('score_heard')}/5` : '',
      list('missed').length ? `Not in the typed feedback: ${list('missed').join('; ')}` : '',
      list('mismatches').length ? `Check: ${list('mismatches').join('; ')}` : '',
      text('follow_up') ? `Follow up: ${text('follow_up')}` : ''].filter(Boolean).join(' · ');
  }
  if (kind === 'case_feedback_ai_added') {
    // The AI's check of the typed tutor, coach or LMS answer against the call: always shown as the AI's.
    const subjects = (data.subjects && typeof data.subjects === 'object' ? data.subjects : {}) as
      Record<string, { point?: string; missed?: string[]; mismatch?: string; asked?: boolean }>;
    const names: Record<string, string> = { tutor: 'Tutor', coach: 'Coach', lms: 'LMS' };
    return [text('summary'), ...Object.entries(subjects).map(([subject, value]) => [
      `${names[subject] || human(subject)}: ${value.point || 'not talked about on the call'}`,
      value.asked === false ? 'not asked on the call' : '',
      value.missed?.length ? `missing from the typed answer: ${value.missed.join('; ')}` : '',
      value.mismatch ? `check: ${value.mismatch}` : ''].filter(Boolean).join(', '))].filter(Boolean).join(' · ');
  }
  if (kind === 'outcome_call_linked' || kind === 'feedback_call_linked') return `Zoom: ${callResult(text('result'))}`;
  if (kind === 'outcome_call_mismatch') return `Saved as ${human(text('outcome'))}, but Zoom reports ${callResult(text('result'))}`;
  if (kind === 'feedback_call_mismatch') return `Zoom reports ${callResult(text('result'))}`;
  if (data.without_call) return [eventText('', { ...data, without_call: false }), 'saved without a Zoom call'].filter(Boolean).join(' · ');
  const parts = ['tutor', 'coach', 'curriculum'].filter(key => text(key))
    .map(key => `${human(key)}${data[`${key}_rating`] ? ` ${text(`${key}_rating`)}/5` : ''}: ${text(key)}`)
    .concat(['note', 'outcome', 'option', 'reason', 'error', 'problem', 'agreed_action'].map(text).filter(Boolean).map(human));
  if (data.score) parts.unshift(`Satisfaction: ${text('score')}/5`);
  return parts.join(' · ');
}
