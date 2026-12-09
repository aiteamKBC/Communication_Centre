# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: review-meetings.spec.ts >> the director audits review meetings: counts, filters, the history of one and a CSV
- Location: tests\ui\review-meetings.spec.ts:148:1

# Error details

```
TypeError: Cannot read properties of undefined (reading 'meeting')
```

```
Error: Browser errors: 

expect(locator).toBeVisible() failed

Locator: locator('h1').first()
Expected: visible
Error: element(s) not found

Call log:
  - Browser errors:  with timeout 10000ms
  - waiting for locator('h1').first()

```

```yaml
- status "Loading"
```

# Test source

```ts
  1   | // Next-day reminders of Outlook review meetings (the learner's reply, Cancel meeting) and the director's meeting audit.
  2   | import { expect, test, type Page } from '@playwright/test';
  3   | import type { Overview, OverviewCase, ReviewMeetingSummary } from '../../src/pages/call-centre/api';
  4   | 
  5   | function reminder(id: number, name: string, meeting: Partial<ReviewMeetingSummary>): OverviewCase {
  6   |   return {
  7   |     id, source_type: 'reminder', source_id: null, learner_name: name, learner_email: `${name.split(' ')[0].toLowerCase()}@example.org`,
  8   |     learner_phone: `+4477009001${id}`, coach: 'Med Maher', organisation: 'Test Company', programme: 'Marketing L3',
  9   |     manager_name: '', manager_email: '', issue_name: 'Monthly coaching', issue_date: null, status: 'new', risk: 'amber',
  10  |     claimed_by: null, claimed_agent_id: null, last_actor: 'System', last_action_at: '2026-10-20T08:00:00Z',
  11  |     attempts: 0, next_followup_at: null, due_at: '2026-10-21T10:00:00Z', sla_breached: false, sla_days_overdue: 0,
  12  |     learner_days_overdue: 0, misses: 0, booking_at: '2026-10-21T10:00:00Z', ai_summary: '', ai_confidence: null,
  13  |     resolution_option: '', resolved_at: null, resolved_by: '', archived: false, escalated: false, created_at: '2026-10-20T08:00:00Z',
  14  |     purpose: '', requested_by: '', helpdesk: null, promised_at: null, promise_missed: false, promises: {}, specialist_closes: true,
  15  |     missed_call: false, bookable: [], booking_email: false, booking_links: {}, allocated_agent_id: null, followup_agent_id: null,
  16  |     meeting: { id, status: 'scheduled', cancelled_how: '', learner_response: 'accepted', confirmed: false, organizer: 'med@kbc.test',
  17  |       cancellable: true, ...meeting },
  18  |   };
  19  | }
  20  | 
  21  | const MEETINGS = [
  22  |   { id: 1, review_type: 'mcm', subject: 'Monthly Coaching Review with Med Maher - Jade Seamer', organizer_email: 'med@kbc.test',
  23  |     coach_email: 'med@kbc.test', learner_email: 'jade@example.org', learner_name: 'Jade Seamer', matched_by: 'email',
  24  |     learner_response: 'accepted', learner_response_at: null, status: 'scheduled', cancelled_how: '', cancelled_by: '', cancel_reason: '',
  25  |     cancelled_at: null, confirmed_at: '2026-10-20T09:00:00Z', confirmed_by: 'Alice', start_at: '2026-10-21T10:00:00Z', end_at: null,
  26  |     first_seen_at: '2026-10-01T09:00:00Z', last_seen_at: '2026-10-20T09:00:00Z' },
  27  |   { id: 2, review_type: 'pr', subject: 'Progress Review Meeting with Radwa - Warren Mortimer', organizer_email: 'radwa@kbc.test',
  28  |     coach_email: 'radwa@kbc.test', learner_email: 'warren@example.org', learner_name: 'Warren Mortimer', matched_by: 'name',
  29  |     learner_response: 'declined', learner_response_at: null, status: 'cancelled', cancelled_how: 'engagement_centre', cancelled_by: 'Alice',
  30  |     cancel_reason: 'The learner cannot attend: shift moved', cancelled_at: '2026-10-20T10:00:00Z', confirmed_at: null, confirmed_by: '',
  31  |     start_at: '2026-10-22T13:00:00Z', end_at: null, first_seen_at: '2026-10-01T09:00:00Z', last_seen_at: '2026-10-20T10:00:00Z' },
  32  | ];
  33  | 
  34  | async function open(page: Page, path: string, cases: OverviewCase[], role: 'operator' | 'director' = 'operator') {
  35  |   const posts: { path: string; body: Record<string, unknown> }[] = [];
  36  |   const asked: URL[] = [];
  37  |   const errors: string[] = [];
  38  |   page.on('pageerror', error => errors.push(error.message));
  39  |   await page.setViewportSize({ width: 1440, height: 1000 });
  40  |   await page.addInitScript(() => {
  41  |     localStorage.setItem('kbc-auth-user', JSON.stringify({ id: 1, email: 'alice@example.org', username: 'alice', displayName: 'Alice', groups: [], access: {}, loggedInAt: new Date().toISOString() }));
  42  |   });
  43  |   await page.routeWebSocket('**', socket => {
  44  |     if (['127.0.0.1', 'localhost'].includes(new URL(socket.url()).hostname)) socket.connectToServer();
  45  |     else socket.close();
  46  |   });
  47  |   await page.route('**/*', route => {
  48  |     const url = new URL(route.request().url());
  49  |     if (!['127.0.0.1', 'localhost'].includes(url.hostname)) return route.abort();
  50  |     if (!url.pathname.startsWith('/api/')) return route.continue();
  51  |     const json = (body: unknown) => route.fulfill({ json: body });
  52  |     if (route.request().method() === 'POST') {
  53  |       const body = route.request().postDataJSON();
  54  |       posts.push({ path: url.pathname, body });
  55  |       if (url.pathname.endsWith('/employer_call/')) return json({ number: '+447700900555' });
  56  |       if (url.pathname.endsWith('/employer_check/')) return json({ ok: true });
  57  |       return json({ ok: true, start: body.start || '2026-10-21T10:00:00Z',
  58  |         meeting: { ...cases[0].meeting, ...(body.action === 'cancel' ? { status: 'cancelled', cancelled_how: 'engagement_centre', cancellable: false } : {}) } });
  59  |     }
  60  |     if (/^\/api\/callcentre\/tickets\/\d+\/meeting\/$/.test(url.pathname)) {
  61  |       asked.push(url);
  62  |       return json({ start: '2026-10-21T10:00:00Z', coach: 'med@kbc.test', timezone: 'Europe/London', times: [
  63  |         { start: '2026-10-22T09:00:00+01:00', date: '2026-10-22', time: '09:00' }, { start: '2026-10-22T14:00:00+01:00', date: '2026-10-22', time: '14:00' },
  64  |         { start: '2026-10-23T10:00:00+01:00', date: '2026-10-23', time: '10:00' }] });
  65  |     }
  66  |     asked.push(url);
  67  |     if (url.pathname === '/api/callcentre/config/') return json({ csrf_token: 't', agent_id: 1, agents: [], sources: [], cycle: null });
  68  |     if (url.pathname === '/api/callcentre/live/') return json({ enabled: true, calls: [] });
  69  |     if (url.pathname === '/api/callcentre/inbound/') return json({ summary: { open: 0, received: 0, done: 0, median_minutes: null, within_hour: 0, days: 90 }, items: [] });
  70  |     if (url.pathname === '/api/callcentre/review-meetings/') {
  71  |       if (url.searchParams.get('id')) {
  72  |         return json({ case_ids: [7], meeting: { ...MEETINGS[1], events: [
  73  |           { at: '2026-10-01T09:00:00Z', kind: 'found', detail: { subject: MEETINGS[1].subject, organizer: 'radwa@kbc.test' }, actor: 'System' },
  74  |           { at: '2026-10-19T09:00:00Z', kind: 'learner_replied', detail: { response: 'declined' }, actor: 'System' },
  75  |           { at: '2026-10-20T10:00:00Z', kind: 'cancelled_by_specialist', detail: { reason: 'cannot_attend', note: 'shift moved' }, actor: 'Alice' },
  76  |           { at: '2026-10-20T10:00:01Z', kind: 'coach_note', detail: { to: 'radwa@kbc.test', sent: true }, actor: 'Alice' },
  77  |         ] } });
  78  |       }
  79  |       const status = url.searchParams.get('status');
  80  |       return json({ from: url.searchParams.get('from'), to: url.searchParams.get('to'),
  81  |         items: status === 'cancelled' ? [MEETINGS[1]] : MEETINGS,
  82  |         counts: { total: 2, scheduled: 1, confirmed: 1, declined: 0, cancelled_here: 1, cancelled_outlook: 0, removed: 0, unmatched: 0 },
  83  |         sync: { last_success_at: '2026-10-20T10:05:00Z', error: '' } });
  84  |     }
  85  |     if (url.pathname === '/api/callcentre/overview/') {
  86  |       return json({
  87  |         today: '2026-10-20', next_workday: '2026-10-21', holidays: [], month: '2026-10', generated_at: new Date().toISOString(),
  88  |         access: { role, agent_id: role === 'director' ? null : 1, is_superuser: role === 'director', display_name: 'Alice', email: 'alice@example.org' },
  89  |         agents: [{ id: 1, display_name: 'Alice', zoom_account: 'student', zoom_phone_number: '', target_seconds: 10800,
  90  |           today: { attempts: 0, connected: 0, seconds: 0 },
  91  |           month: { attempts: 0, connected: 0, seconds: 0, resolved: 0, pending: 0, sla_breaches: 0, unique_learners: 0, emails: 0, daily: [] },
  92  |           sync: { last_success_at: null, error: '', recordings_error: '' } }],
  93  |         cases, cases_truncated: false, resolutions: { agent: 0, ai: 0, system: 0 }, unclaimed_breaches: 0, sources: [],
  94  |         cycle: { last_success_at: new Date().toISOString(), details: {} }, connections: { calling: true, email_mode: 'dry_run', ai: false },
  95  |         call_reviews: null,
  96  |       } as unknown as Overview);
  97  |     }
  98  |     return json({});
  99  |   });
  100 |   await page.goto(path);
> 101 |   await expect(page.locator('h1').first(), `Browser errors: ${errors.join('; ')}`).toBeVisible();
      |                                                                                    ^ Error: Browser errors: 
  102 |   return { posts, asked, errors };
  103 | }
  104 | 
  105 | test('a next-day reminder shows the learner’s Outlook reply and cancels the meeting with a reason', async ({ page }) => {
  106 |   const cases = [reminder(7, 'Jade Seamer', {}), reminder(8, 'Mo Patel', { learner_response: 'declined' }),
  107 |     reminder(9, 'Ann Lee', { status: 'cancelled', cancelled_how: 'outlook', cancellable: false })];
  108 |   const { posts, errors } = await open(page, '/dashboard/call-centre?view=operator&section=nextday', cases);
  109 |   const row = (id: number) => page.locator(`[data-sheet-row="${id}"]`);
  110 |   await expect(row(7).locator('.ed-meeting')).toContainText('Accepted in Outlook');
  111 |   await expect(row(8).locator('.ec-tag.red')).toHaveText('Declined in Outlook');
  112 |   await expect(row(9).locator('.ed-meeting')).toContainText('Cancelled in Outlook');
  113 |   await expect(row(9).getByRole('button', { name: 'Cancel or reschedule' })).toHaveCount(0);
  114 | 
  115 |   await row(7).getByRole('button', { name: 'Cancel or reschedule' }).click();
  116 |   const dialog = page.getByRole('dialog', { name: 'Cancel or reschedule' });
  117 |   await expect(dialog).toContainText('Outlook tells Jade Seamer straight away');
  118 |   await dialog.getByLabel('The learner asked to cancel').check();
  119 |   await dialog.getByLabel('Note for the coach (optional)').fill('Moving house that week');
  120 |   await dialog.getByRole('button', { name: 'Cancel the meeting', exact: true }).click();
  121 |   await expect(dialog).toBeHidden();
  122 |   expect(posts).toEqual([{ path: '/api/callcentre/tickets/7/meeting/', body: { action: 'cancel', reason: 'learner_asked', note: 'Moving house that week', agent_id: 1 } }]);
  123 |   await expect(page.locator('.ec-status')).toContainText('Jade Seamer’s meeting is cancelled');
  124 |   expect(errors).toEqual([]);
  125 | });
  126 | 
  127 | test('a next-day reminder moves the meeting to a time the coach is free', async ({ page }) => {
  128 |   const { posts, asked } = await open(page, '/dashboard/call-centre?view=operator&section=nextday', [reminder(7, 'Jade Seamer', {})]);
  129 |   await page.locator('[data-sheet-row="7"]').getByRole('button', { name: 'Cancel or reschedule' }).click();
  130 |   const dialog = page.getByRole('dialog', { name: 'Cancel or reschedule' });
  131 |   await dialog.getByRole('radio', { name: /Cancel & reschedule/ }).check();
  132 |   await expect(dialog.getByRole('button', { name: 'Move the meeting' })).toBeDisabled();
  133 |   // "Rebooked for another time" is a reason to cancel, not to move.
  134 |   await expect(dialog.getByLabel('Rebooked for another time')).toHaveCount(0);
  135 |   await expect.poll(() => asked.some(url => url.pathname === '/api/callcentre/tickets/7/meeting/' && url.searchParams.get('agent_id') === '1')).toBe(true);
  136 |   const [dayPicker, timePicker] = [dialog.getByRole('combobox').nth(0), dialog.getByRole('combobox').nth(1)];
  137 |   await dayPicker.selectOption('2026-10-22');
  138 |   await expect(timePicker.locator('option')).toHaveText(['Choose a time…', '09:00', '14:00']);
  139 |   await timePicker.selectOption('2026-10-22T14:00:00+01:00');
  140 |   await dialog.getByLabel('The learner asked to cancel').check();
  141 |   await dialog.getByRole('button', { name: 'Move the meeting' }).click();
  142 |   await expect(dialog).toBeHidden();
  143 |   expect(posts).toEqual([{ path: '/api/callcentre/tickets/7/meeting/', body: { action: 'reschedule', reason: 'learner_asked', note: '',
  144 |     agent_id: 1, start: '2026-10-22T14:00:00+01:00' } }]);
  145 |   await expect(page.locator('.ec-status')).toContainText('Jade Seamer’s meeting is moved to Thu 22 Oct, 14:00');
  146 | });
  147 | 
  148 | test('the director audits review meetings: counts, filters, the history of one and a CSV', async ({ page }) => {
  149 |   const { asked, posts } = await open(page, '/dashboard/call-centre?view=meetings', [], 'director');
  150 |   await expect(page.getByRole('heading', { name: 'Review meetings', level: 1 })).toBeVisible();
  151 |   await expect(page.getByRole('heading', { name: '20 Oct – 3 Nov 2026', level: 2 })).toBeVisible();
  152 |   await expect(page.getByRole('navigation').getByRole('button', { name: 'Review meetings' })).toHaveAttribute('aria-current', 'page');
  153 |   const table = page.locator('.rm-table');
  154 |   await expect(table.getByRole('row').filter({ hasText: 'Jade Seamer' })).toContainText('Confirmed on a call');
  155 |   const warren = table.getByRole('row').filter({ hasText: 'Warren Mortimer' });
  156 |   await expect(warren).toContainText('Cancelled from the Engagement Centre');
  157 |   await expect(warren).toContainText('The learner cannot attend: shift moved');
  158 |   await page.locator('.rm-filters [role=tab]').filter({ hasText: /^Cancelled\s*1$/ }).click();
  159 |   await expect.poll(() => asked.at(-1)?.searchParams.get('status')).toBe('cancelled');
  160 |   await expect(table.getByRole('row')).toHaveCount(2);   // the header and Warren
  161 |   await page.getByLabel('Find a meeting').fill('nobody here');
  162 |   await expect(table).toContainText('No meetings match.');
  163 |   await page.getByLabel('Find a meeting').fill('');
  164 | 
  165 |   await warren.getByRole('button', { name: 'History of Warren Mortimer' }).click();
  166 |   const history = page.getByRole('dialog', { name: 'Meeting history' });
  167 |   await expect(history.locator('.rm-history li')).toHaveCount(4);
  168 |   await expect(history).toContainText('Declined in Outlook');
  169 |   await expect(history).toContainText('Cancelled from the Engagement Centre');
  170 |   await expect(history).toContainText('Sent to radwa@kbc.test');
  171 |   await expect(history).toContainText('Reminder case 7');
  172 |   await history.getByRole('button', { name: 'Close meeting history' }).click();
  173 | 
  174 |   const download = page.waitForEvent('download');
  175 |   await page.getByRole('button', { name: 'Download CSV' }).click();
  176 |   expect((await download).suggestedFilename()).toMatch(/^KBC-Review-Meetings-2026-10-20-to-2026-11-03\.csv$/);
  177 |   expect(posts).toEqual([]);
  178 | });
  179 | 
  180 | test('a next-day progress review is confirmed with the employer too, in the row and on the call', async ({ page }) => {
  181 |   const employer = { manager_name: 'Max Manager', manager_email: 'max@employer.test', manager_phone: '+447700900555', result: '' as const,
  182 |     label: '', done: false, note: '', by: '', at: null, tries: 0 };
  183 |   const review = { ...reminder(7, 'Ann Lee', {}), issue_name: 'Progress review', employer_check: employer };
  184 |   const { posts, errors } = await open(page, '/dashboard/call-centre?view=operator&section=nextday', [review]);
  185 |   const step = page.locator('[data-sheet-row="7"]').getByRole('region', { name: 'Employer confirmation for Ann Lee' });
  186 |   await expect(step).toContainText('Not confirmed yet');
  187 |   await expect(step).toContainText('Max Manager');
  188 |   await expect(step.getByRole('link', { name: 'max@employer.test' })).toHaveAttribute('href', 'mailto:max@employer.test');
  189 |   await step.getByRole('button', { name: '📞 Call employer' }).click();
  190 |   await expect.poll(() => posts.map(p => p.path)).toEqual(['/api/callcentre/tickets/7/employer_call/']);
  191 |   // "Could not reach" needs to say what happened before it can be saved.
  192 |   await step.getByLabel('What the employer said about Ann Lee’s review').selectOption('not_reachable');
  193 |   await expect(step.getByRole('button', { name: 'Save employer step' })).toBeDisabled();
  194 |   await step.getByLabel('What the employer said about Ann Lee’s review').selectOption('confirmed');
  195 |   await step.getByLabel('Employer note for Ann Lee').fill('Max will release Ann at 2pm');
  196 |   await step.getByRole('button', { name: 'Save employer step' }).click();
  197 |   await expect.poll(() => posts.at(-1)).toEqual({ path: '/api/callcentre/tickets/7/employer_check/',
  198 |     body: { result: 'confirmed', note: 'Max will release Ann at 2pm', agent_id: 1 } });
  199 | 
  200 |   // On Today's call view the same step sits with the review.
  201 |   await page.getByRole('navigation').getByRole('button', { name: 'Today', exact: true }).click();
```