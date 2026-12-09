# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: review-meetings.spec.ts >> a next-day reminder moves the meeting to a time the coach is free
- Location: tests\ui\review-meetings.spec.ts:127:1

# Error details

```
Error: expect(received).toEqual(expected) // deep equality

- Expected  - 0
+ Received  + 9

@@ -1,8 +1,17 @@
  Array [
    Object {
      "body": Object {
+       "authProvider": "existing_session",
+       "email": "alice@example.org",
+       "userId": 1,
+       "username": "alice",
+     },
+     "path": "/api/auth/activity/start/",
+   },
+   Object {
+     "body": Object {
        "action": "reschedule",
        "agent_id": 1,
        "note": "",
        "reason": "learner_asked",
        "start": "2026-10-22T14:00:00+01:00",
```

# Page snapshot

```yaml
- generic [ref=e5]:
  - complementary "Engagement Centre navigation" [ref=e6]:
    - generic [ref=e7]:
      - img "Kent Business College" [ref=e8]
      - generic [ref=e9]:
        - strong [ref=e10]: Engagement Centre
        - generic [ref=e11]: Kent Business College
      - button "Close navigation" [expanded] [ref=e12] [cursor=pointer]:
        - img [ref=e13]
    - navigation [ref=e16]:
      - generic [ref=e17]:
        - paragraph [ref=e18]: My calling day
        - button "Today" [ref=e19] [cursor=pointer]:
          - img [ref=e20]
          - generic [ref=e22]: Today
        - button "My lists (1)" [ref=e23] [cursor=pointer]:
          - img [ref=e24]
          - generic [ref=e26]: My lists (1)
        - button "Missed calls" [ref=e27] [cursor=pointer]:
          - img [ref=e28]
          - generic [ref=e30]: Missed calls
        - button "My calls" [ref=e31] [cursor=pointer]:
          - img [ref=e32]
          - generic [ref=e34]: My calls
        - button "How I’m doing" [ref=e35] [cursor=pointer]:
          - img [ref=e36]
          - generic [ref=e38]: How I’m doing
        - button "Booking links" [ref=e39] [cursor=pointer]:
          - img [ref=e40]
          - generic [ref=e42]: Booking links
      - generic [ref=e43]:
        - paragraph [ref=e44]: Engagement
        - button "Zoom Phone" [ref=e45] [cursor=pointer]:
          - img [ref=e46]
          - generic [ref=e48]: Zoom Phone
    - generic [ref=e49]:
      - text: Signed in as
      - strong [ref=e50]: alice@example.org
  - generic [ref=e51]:
    - banner [ref=e52]:
      - link "Back to dashboard" [ref=e53] [cursor=pointer]:
        - /url: /dashboard
        - img [ref=e54]
        - generic [ref=e56]: Back to dashboard
      - generic [ref=e57]:
        - generic "Europe/London — adjusts automatically for British Summer Time" [ref=e58]: "All times: London"
        - generic [ref=e59]: alice@example.org
        - button "Sign out" [ref=e60] [cursor=pointer]:
          - img [ref=e61]
          - generic [ref=e63]: Sign out
    - main [ref=e64]:
      - generic [ref=e67]:
        - generic [ref=e68]:
          - generic [ref=e69]:
            - paragraph [ref=e70]: 20 Oct 2026 · Alice
            - heading "My lists" [level=1] [ref=e71]
          - generic [ref=e72]:
            - generic [ref=e73]: Lists last updated 09/12/2026, 09:31:54 (London)
            - button "Refresh" [ref=e74] [cursor=pointer]
        - tablist "Your call lists" [ref=e75]:
          - tab "Due (0)" [ref=e76] [cursor=pointer]
          - tab "Next Day (1)" [selected] [ref=e77] [cursor=pointer]
          - tab "Missed (0)" [ref=e78] [cursor=pointer]
          - tab "Learner Satisfaction (0)" [ref=e79] [cursor=pointer]
          - tab "Employer Satisfaction (0)" [ref=e80] [cursor=pointer]
          - tab "MISSING SIGNATURE (0)" [ref=e81] [cursor=pointer]
          - tab "Extra Calls by Manager (0)" [ref=e82] [cursor=pointer]
          - tab "Technical issues (0)" [ref=e83] [cursor=pointer]
          - tab "Follow-ups (0)" [ref=e84] [cursor=pointer]
        - generic [ref=e85]:
          - generic [ref=e86]:
            - generic "Only Zoom-verified calls started from this system or the Events hub count." [ref=e87]: Connected call time
            - strong [ref=e88]:
              - text: 0h 0m 0s
              - generic [ref=e89]: / 3h 0m 0s
            - meter "Daily connected call time" [ref=e90]
          - generic [ref=e91]:
            - generic [ref=e92]: Connections
            - strong [ref=e93]: "0"
          - generic [ref=e94]:
            - generic [ref=e95]: Points today
            - strong [ref=e96]:
              - text: "0"
              - generic [ref=e97]: / 300
          - generic [ref=e98]:
            - generic [ref=e99]: Call quality this month
            - strong [ref=e100]:
              - text: Unscored
              - generic [ref=e101]: 0 calls today
        - status [ref=e102]: Jade Seamer’s meeting is moved to Thu 22 Oct, 14:00. Outlook has sent them the new time and their coach has a note.
        - generic [ref=e103]:
          - paragraph [ref=e104]: Appointments on the next working day. Confirm each learner will attend; if they cannot, ask them to contact their coach to rearrange.
          - generic [ref=e105]:
            - searchbox "Search the call sheet" [ref=e106]
            - combobox "Filter call reason" [ref=e107]:
              - option "All call reasons" [selected]
              - option "Tomorrow’s appointment"
            - combobox "Follow-up timing" [ref=e108]:
              - option "All active" [selected]
              - option "Due now"
            - combobox "Ticket order" [ref=e109]:
              - option "Priority order"
              - option "Oldest first"
              - option "Newest first" [selected]
            - group "Ticket date filter" [ref=e110]:
              - combobox "Date filter" [ref=e111]:
                - option "All dates" [selected]
                - option "Specific day"
                - option "Date range"
          - group "Coach, cohort and module filters" [ref=e112]:
            - generic [ref=e113]:
              - text: Coach
              - combobox "Filter by coach" [ref=e114]:
                - option "All coaches" [selected]
                - option "Med Maher"
            - generic [ref=e115]:
              - text: Cohort
              - combobox "Filter by cohort" [ref=e116]:
                - option "All cohorts" [selected]
                - option "Not recorded"
            - generic [ref=e117]:
              - text: Module
              - combobox "Filter by module" [ref=e118]:
                - option "All modules" [selected]
                - option "Not recorded"
          - paragraph [ref=e119]: Date filters and oldest / newest use the issue date, then the appointment date or ticket opened date if unavailable. Dates are UK calendar days; a range includes both days. Tickets with unsaved edits stay selected for their contact.
          - paragraph [ref=e120]: Call, press End call when you hang up, choose the outcome, then Save. Zoom Phone opens with your caller ID; keep the Zoom desktop app signed in. Nothing changes on the case until you save; saving moves it on straight away.
          - generic [ref=e121]:
            - paragraph [ref=e122]: This section contains 1 open tickets across 1 contacts before the filters below. A contact can have multiple tickets.
            - generic [ref=e123]:
              - text: 1–1 of 1 contact · Newest first · One row per contact
              - generic [ref=e124]: Tab between fields · Ctrl/⌘ + Enter to save a row
            - region "Quick call register" [ref=e125]:
              - table "Learner calls. Edit the outcome, notes and follow-up date, then save that row." [ref=e126]:
                - caption [ref=e127]: Learner calls. Edit the outcome, notes and follow-up date, then save that row.
                - rowgroup [ref=e128]:
                  - row "Learner / phone Call reason / coach Call Booking Outcome Notes / agreed action Follow-up Save" [ref=e129]:
                    - columnheader "Learner / phone" [ref=e130]
                    - columnheader "Call reason / coach" [ref=e131]
                    - columnheader "Call" [ref=e132]
                    - columnheader "Booking" [ref=e133]
                    - columnheader "Outcome" [ref=e134]
                    - columnheader "Notes / agreed action" [ref=e135]
                    - columnheader "Follow-up" [ref=e136]
                    - columnheader "Save" [ref=e137]
                - rowgroup [ref=e138]:
                  - 'row "Jade Seamer +44770090017 All cases (1) Report technical issue Tomorrow’s appointment Med Maher Monthly coaching Appointment: 21/10/2026, 11:00:00 (London) Ticket opened: 20 Oct 2026 Call due by: 21 Oct 2026 Due now Full case Call Jade Seamer Med Maher Accepted in Outlook Cancel or reschedule Already booked. If the learner cannot attend, cancel it or move it to a time the coach is free. Choose outcome… London time Quick follow-up dates for Jade Seamer Save" [ref=e139]':
                    - rowheader "Jade Seamer +44770090017 All cases (1) Report technical issue" [ref=e140]:
                      - strong [ref=e141]: Jade Seamer
                      - generic [ref=e142]: "+44770090017"
                      - button "All cases (1)" [ref=e143] [cursor=pointer]
                      - button "Report technical issue" [disabled] [ref=e145]
                      - group [ref=e146]:
                        - generic "Contact details" [ref=e147] [cursor=pointer]
                    - 'cell "Tomorrow’s appointment Med Maher Monthly coaching Appointment: 21/10/2026, 11:00:00 (London) Ticket opened: 20 Oct 2026 Call due by: 21 Oct 2026 Due now Full case" [ref=e148]':
                      - strong [ref=e149]: Tomorrow’s appointment
                      - generic [ref=e150]: Med Maher
                      - generic [ref=e151]: Monthly coaching
                      - generic [ref=e152]:
                        - generic [ref=e153]:
                          - text: "Appointment:"
                          - time [ref=e154]: 21/10/2026, 11:00:00 (London)
                        - generic [ref=e155]:
                          - text: "Ticket opened:"
                          - time [ref=e156]: 20 Oct 2026
                        - generic [ref=e157]:
                          - text: "Call due by:"
                          - time [ref=e158]: 21 Oct 2026
                      - generic [ref=e159]: Due now
                      - button "Full case" [ref=e160] [cursor=pointer]
                    - cell "Call Jade Seamer" [ref=e161]:
                      - button "Call Jade Seamer" [ref=e163] [cursor=pointer]: Call
                    - cell "Med Maher Accepted in Outlook Cancel or reschedule Already booked. If the learner cannot attend, cancel it or move it to a time the coach is free." [ref=e164]:
                      - strong [ref=e165]: Med Maher
                      - generic [ref=e166]:
                        - generic [ref=e167]: Accepted in Outlook
                        - button "Cancel or reschedule" [active] [ref=e168] [cursor=pointer]
                      - generic [ref=e169]: Already booked. If the learner cannot attend, cancel it or move it to a time the coach is free.
                    - cell "Choose outcome…" [ref=e170]:
                      - combobox "Outcome for Jade Seamer" [ref=e171]:
                        - option "Choose outcome…" [selected]
                        - option "Reached"
                        - option "No answer"
                        - option "Wrong number"
                        - option "Callback requested"
                        - option "Refused or problem"
                    - cell [ref=e172]:
                      - textbox "Notes and action for Jade Seamer" [ref=e173]:
                        - /placeholder: What was agreed? Who will do what, by when?
                    - cell "London time Quick follow-up dates for Jade Seamer" [ref=e174]:
                      - generic [ref=e175]: London time
                      - textbox "Follow-up date and time for Jade Seamer" [ref=e176]
                      - generic "Quick follow-up dates for Jade Seamer" [ref=e177]:
                        - button "+3 days" [ref=e178] [cursor=pointer]
                        - button "+5 days" [ref=e179] [cursor=pointer]
                    - cell "Save" [ref=e180]:
                      - button "Save" [disabled] [ref=e181]
                      - status
            - navigation "Ticket pages" [ref=e182]:
              - button "Previous page" [disabled] [ref=e183]
              - generic [ref=e184]:
                - text: Page
                - combobox "Ticket page" [ref=e185]:
                  - option "1" [selected]
                - text: of 1
              - button "Next page" [disabled] [ref=e186]
              - generic [ref=e187]: 20 contacts per page
```

# Test source

```ts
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
  101 |   await expect(page.locator('h1').first(), `Browser errors: ${errors.join('; ')}`).toBeVisible();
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
> 143 |   expect(posts).toEqual([{ path: '/api/callcentre/tickets/7/meeting/', body: { action: 'reschedule', reason: 'learner_asked', note: '',
      |                 ^ Error: expect(received).toEqual(expected) // deep equality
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
  202 |   await expect(page.getByRole('region', { name: 'Employer confirmation for Ann Lee' })).toBeVisible();
  203 |   expect(errors).toEqual([]);
  204 | });
  205 | 
```