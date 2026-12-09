# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: call-log.spec.ts >> a specialist sees their last calls with every outcome, booking and satisfaction feedback
- Location: tests\ui\call-log.spec.ts:111:1

# Error details

```
Error: expect(received).toEqual(expected) // deep equality

- Expected  - 1
+ Received  + 3

- Array []
+ Array [
+   "/api/auth/activity/start/",
+ ]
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
        - button "My lists (0)" [ref=e23] [cursor=pointer]:
          - img [ref=e24]
          - generic [ref=e26]: My lists (0)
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
      - strong [ref=e50]: operator@example.org
  - generic [ref=e51]:
    - banner [ref=e52]:
      - link "Back to dashboard" [ref=e53] [cursor=pointer]:
        - /url: /dashboard
        - img [ref=e54]
        - generic [ref=e56]: Back to dashboard
      - generic [ref=e57]:
        - generic "Europe/London — adjusts automatically for British Summer Time" [ref=e58]: "All times: London"
        - generic [ref=e59]: operator@example.org
        - button "Sign out" [ref=e60] [cursor=pointer]:
          - img [ref=e61]
          - generic [ref=e63]: Sign out
    - main [ref=e64]:
      - generic [ref=e67]:
        - alert [ref=e68]: Synchronization is overdue or has not completed. Refresh only reloads saved cases; it does not run synchronization.
        - generic [ref=e69]:
          - generic [ref=e70]:
            - paragraph [ref=e71]: 20 Oct 2026 · Operator
            - heading "My calls" [level=1] [ref=e72]
          - generic [ref=e73]:
            - generic [ref=e74]: Lists last updated not recorded yet
            - button "Refresh" [ref=e75] [cursor=pointer]
        - status
        - generic [ref=e76]:
          - region "My last calls" [ref=e77]:
            - generic [ref=e78]:
              - generic [ref=e79]:
                - generic [ref=e80]:
                  - heading "Calls and what they did" [level=2] [ref=e81]
                  - paragraph [ref=e82]: "Every call started with Call, and what it did to each case: the outcome, cases closed, sessions booked and satisfaction feedback. A call made from the Zoom app directly is not here."
                - generic [ref=e83]:
                  - generic [ref=e84]:
                    - text: Period
                    - combobox "Period" [ref=e85]:
                      - option "Today"
                      - option "Last 7 days"
                      - option "Last 30 days" [selected]
                      - option "Last 90 days"
                  - button "Refresh" [ref=e86] [cursor=pointer]
              - generic [ref=e87]:
                - article [ref=e88]:
                  - generic [ref=e89]: Calls
                  - strong [ref=e90]: "2"
                  - generic [ref=e91]: 1 answered
                - article [ref=e92]:
                  - generic [ref=e93]: Zoom has no call
                  - strong [ref=e94]: "0"
                  - generic [ref=e95]: Not counted
                - article [ref=e96]:
                  - generic [ref=e97]: Cases closed
                  - strong [ref=e98]: "2"
                  - generic [ref=e99]: By you
                - article [ref=e100]:
                  - generic [ref=e101]: Sessions booked
                  - strong [ref=e102]: "1"
                  - generic [ref=e103]: With coaches
                - article [ref=e104]:
                  - generic [ref=e105]: Satisfaction feedback
                  - strong [ref=e106]: "1"
                  - generic [ref=e107]: Reviews completed
            - generic [ref=e108]:
              - article "Call to Akmal Learner" [ref=e110]:
                - generic [ref=e111]:
                  - button "20/10/2026, 11:30:00 Akmal Learner 2 cases · 2 closed · 1 booked answered · 4m 5s Good" [expanded] [active] [ref=e112] [cursor=pointer]:
                    - generic [ref=e113]: ›
                    - generic [ref=e114]:
                      - time [ref=e115]: 20/10/2026, 11:30:00
                      - strong [ref=e116]: Akmal Learner
                      - generic [ref=e117]: 2 cases · 2 closed · 1 booked
                    - generic [ref=e118]:
                      - generic [ref=e119]: answered · 4m 5s
                      - generic [ref=e120]: Good
                  - generic "Recording of the call to Akmal Learner" [ref=e122]
                - generic [ref=e123]:
                  - generic [ref=e124]:
                    - generic [ref=e125]: akmal@example.org
                    - generic [ref=e126]: "+447700900123"
                    - button "Open the learner’s case" [ref=e127] [cursor=pointer]
                  - generic [ref=e128]:
                    - generic [ref=e129]:
                      - generic [ref=e130]:
                        - 'button "Missed lecture · #1" [ref=e131] [cursor=pointer]'
                        - generic [ref=e132]: "Now: Closed"
                      - paragraph [ref=e133]:
                        - strong [ref=e134]: "Reached: Book a catch-up session"
                        - generic [ref=e135]: “Was ill, booked a catch-up.”
                      - paragraph [ref=e136]: "Closed by this call: Catch-up booked in the LMS."
                      - generic [ref=e137]:
                        - generic [ref=e138]: Booked · Catch-up session
                        - strong [ref=e139]: 22/10/2026, 10:00:00
                        - generic [ref=e140]:
                          - term [ref=e141]: Coach
                          - definition [ref=e142]: Coach Carter
                          - term [ref=e143]: Join link
                          - definition [ref=e144]:
                            - link "https://zoom.example/j/1" [ref=e145] [cursor=pointer]:
                              - /url: https://zoom.example/j/1
                    - generic [ref=e146]:
                      - generic [ref=e147]:
                        - 'button "Learner satisfaction · #2" [ref=e148] [cursor=pointer]'
                        - generic [ref=e149]: "Now: Closed"
                      - paragraph [ref=e150]: No outcome saved for this case.
                      - paragraph [ref=e151]: Closed by this call
                      - generic [ref=e152]:
                        - generic [ref=e153]: Satisfaction feedback · Review completed · next due 20 Jan
                        - strong [ref=e154]: 4 / 5
                        - generic [ref=e155]:
                          - term [ref=e156]: Problem
                          - definition [ref=e157]: Lecture times clash with work
                          - term [ref=e158]: Agreed action
                          - definition [ref=e159]: Coach to share recordings
                          - term [ref=e160]: Note
                          - definition [ref=e161]: Enjoying the course.
                  - group [ref=e162]:
                    - generic "Transcript and AI review Ready" [ref=e163] [cursor=pointer]
              - navigation "Call history pages" [ref=e164]:
                - button "Previous page" [disabled] [ref=e165]: ←
                - button "Page 1" [ref=e167] [cursor=pointer]: "1"
                - button "Next page" [disabled] [ref=e168]: →
          - region "Search call transcripts" [ref=e169]:
            - generic [ref=e171]:
              - heading "Search call transcripts" [level=2] [ref=e172]
              - paragraph [ref=e173]: Find your calls where a phrase was said, e.g. “gateway”, “withdraw” or a coach’s name.
            - search [ref=e174]:
              - textbox "Phrase" [ref=e175]:
                - /placeholder: Words said on the call
              - combobox "Period" [ref=e176]:
                - option "Last 7 days"
                - option "Last 30 days" [selected]
                - option "Last 90 days"
              - button "Search" [disabled] [ref=e177]
          - region "Calls without a recording" [ref=e178]:
            - generic [ref=e179]:
              - generic [ref=e180]:
                - heading "Calls without a recording (0)" [level=2] [ref=e181]
                - paragraph [ref=e182]: "Answered calls of 30 seconds or more with no recording in Zoom three hours later: no transcript and no AI review. Usually automatic recording is off for that number: check it under Zoom Phone → Zoom accounts → Numbers."
              - generic [ref=e183]:
                - text: Period
                - combobox "Period" [ref=e184]:
                  - option "Today"
                  - option "Last 7 days" [selected]
                  - option "Last 30 days"
            - table [ref=e186]:
              - rowgroup [ref=e187]:
                - row "Call Specialist Number Learner" [ref=e188]:
                  - columnheader "Call" [ref=e189]
                  - columnheader "Specialist" [ref=e190]
                  - columnheader "Number" [ref=e191]
                  - columnheader "Learner" [ref=e192]
              - rowgroup [ref=e193]:
                - row "Every answered call in this period was recorded." [ref=e194]:
                  - cell "Every answered call in this period was recorded." [ref=e195]
```

# Test source

```ts
  32  |         { id: 3, source_type: 'pr', organisation: '', status: 'pending_verification', resolution_option: '', next_followup_at: null,
  33  |           outcome: { state: 'applied', outcome: 'reached', option: '', note: '', callback_at: null, promised_at: null, mismatch: 'cut_off' },
  34  |           closed: null, bookings: [], feedback: null },
  35  |       ],
  36  |     },
  37  |   ],
  38  | };
  39  | 
  40  | async function open(page: Page, manager: boolean) {
  41  |   await page.addInitScript(() => {
  42  |     if (window.top !== window) return;
  43  |     localStorage.setItem('kbc-auth-user', JSON.stringify({
  44  |       id: 1, email: 'operator@example.org', username: 'operator', displayName: 'Operator',
  45  |       groups: [], access: {}, loggedInAt: new Date().toISOString(),
  46  |     }));
  47  |   });
  48  |   await page.routeWebSocket('**', socket => {
  49  |     if (['127.0.0.1', 'localhost'].includes(new URL(socket.url()).hostname)) socket.connectToServer();
  50  |     else socket.close();
  51  |   });
  52  |   const requests: URL[] = [];
  53  |   const writes: string[] = [];
  54  |   await page.route('**/*', route => {
  55  |     const request = route.request();
  56  |     const url = new URL(request.url());
  57  |     if (!['127.0.0.1', 'localhost'].includes(url.hostname)) return route.abort();
  58  |     if (!url.pathname.startsWith('/api/')) return route.continue();
  59  |     if (!['GET', 'HEAD'].includes(request.method())) writes.push(url.pathname);
  60  |     const json = (body: unknown) => route.fulfill({ json: body });
  61  |     if (url.pathname === '/api/callcentre/config/') {
  62  |       return json({ csrf_token: 'test', agent_id: 1, is_manager: manager, is_superuser: false,
  63  |         email_mode: 'dry_run', ai_enabled: false, agents: [], sources: [], cycle: null });
  64  |     }
  65  |     if (url.pathname === '/api/callcentre/overview/') {
  66  |       return json({
  67  |         today: '2026-10-20', next_workday: '2026-10-21', holidays: [], month: '2026-10', generated_at: '2026-10-20T12:00:00Z',
  68  |         access: { role: manager ? 'director' : 'operator', agent_id: 1, is_superuser: false, display_name: 'Operator', email: 'operator@example.org' },
  69  |         agents: [{ id: 1, display_name: 'Operator', zoom_account: 'student', zoom_phone_number: '',
  70  |           target_seconds: 10800, today: { attempts: 0, connected: 0, seconds: 0 },
  71  |           month: { attempts: 0, connected: 0, seconds: 0, resolved: 0, pending: 0, sla_breaches: 0, unique_learners: 0, emails: 0, daily: [] },
  72  |           sync: { last_success_at: null, error: '', recordings_error: '' } }],
  73  |         cases: [], cases_truncated: false, resolutions: { agent: 0, ai: 0, system: 0 }, unclaimed_breaches: 0,
  74  |         sources: [], cycle: null, connections: { calling: true, email_mode: 'dry_run', ai: false }, call_reviews: null,
  75  |       });
  76  |     }
  77  |     if (url.pathname === '/api/callcentre/call-log/') {
  78  |       requests.push(url);
  79  |       const who = url.searchParams.get('agent_id');
  80  |       const calls = manager && who ? LOG.calls.filter(call => String(call.agent.id) === who) : manager ? LOG.calls : LOG.calls.slice(0, 1);
  81  |       return json({ ...LOG, calls, total: calls.length, agents: manager ? LOG.agents : undefined });
  82  |     }
  83  |     if (url.pathname === '/api/callcentre/employer-specialists/') {
  84  |       return json({ values: { enabled: false, agent_ids: [] }, revision: 0, set_up: true, not_set_up: '', open_employer_cases: 0,
  85  |         agents: [], history: [] });
  86  |     }
  87  |     if (url.pathname === '/api/callcentre/inbound/') {
  88  |       return json({ items: [], summary: { open: 0, received: 0, done: 0, median_minutes: null, within_hour: 0, days: 7 } });
  89  |     }
  90  |     if (url.pathname === '/api/callcentre/scorecard/') return json({ week: '2026-10-19', cards: [] });
  91  |     if (url.pathname === '/api/callcentre/missing-recordings/') return json({ calls: [] });
  92  |     if (/^\/api\/zoom\/calls\/\d+\/recordings\/$/.test(url.pathname)) {
  93  |       return json({ recordings: [{ id: 31, recording_type: 'Automatic', owner_name: 'Operator', duration_seconds: 245, transcript_status: 'ready', transcript_error: '' }] });
  94  |     }
  95  |     if (url.pathname === '/api/zoom/recordings/31/transcript/') return json({ status: 'ready', text: 'Hello Akmal, it is about your catch-up.', error: '', review: null });
  96  |     if (url.pathname === '/api/zoom/recordings/31/audio/') {
  97  |       requests.push(url);
  98  |       return route.fulfill({ status: 502, json: { detail: 'Zoom has no audio for this recording any more.' } });
  99  |     }
  100 |     if (url.pathname === '/api/auth/access/') return json({ id: 1, email: 'operator@example.org', access: {}, groups: [] });
  101 |     return json({});
  102 |   });
  103 |   const errors: string[] = [];
  104 |   page.on('pageerror', error => errors.push(error.message));
  105 |   await page.goto(manager ? '/dashboard/call-centre?view=calls' : '/dashboard/call-centre?view=operator&section=calls');
  106 |   await expect(page.getByRole('heading', { name: manager ? 'Call monitor' : 'Calls and what they did', exact: true }),
  107 |     `Browser errors: ${errors.join('; ')}`).toBeVisible();
  108 |   return { requests, writes };
  109 | }
  110 | 
  111 | test('a specialist sees their last calls with every outcome, booking and satisfaction feedback', async ({ page }) => {
  112 |   await page.setViewportSize({ width: 1440, height: 1100 });
  113 |   const { requests, writes } = await open(page, false);
  114 |   expect(requests[0].searchParams.get('agent_id')).toBe('1');
  115 |   const call = page.getByRole('article', { name: 'Call to Akmal Learner' });
  116 |   // Closed: who, what Zoom reported, the AI rating and the recording to play straight away.
  117 |   await expect(call.locator('.cl-head')).toContainText('Good');
  118 |   await expect(call.locator('.cl-head audio')).toHaveAttribute('src', '/api/zoom/recordings/31/audio/');
  119 |   await expect(call.locator('.cl-body')).toHaveCount(0);
  120 |   await call.locator('.cl-toggle').click();
  121 |   await expect(call).toContainText('answered · 4m 5s');
  122 |   await expect(call).toContainText('Reached: Book a catch-up session');
  123 |   await expect(call).toContainText('Booked · Catch-up session');
  124 |   await expect(call).toContainText('Coach Carter');
  125 |   await expect(call.getByRole('link', { name: 'https://zoom.example/j/1' })).toBeVisible();
  126 |   await expect(call).toContainText('Satisfaction feedback · Review completed');
  127 |   await expect(call).toContainText('Coach to share recordings');
  128 |   await expect(page.locator('.ed-log-totals')).toContainText('Sessions booked1');
  129 |   await page.getByRole('region', { name: 'My last calls' }).getByLabel('Period').selectOption('30');
  130 |   await expect.poll(() => requests.at(-1)?.searchParams.get('days')).toBe('30');
  131 |   await page.screenshot({ path: test.info().outputPath('last-calls.png'), fullPage: true });
> 132 |   expect(writes).toEqual([]);
      |                  ^ Error: expect(received).toEqual(expected) // deep equality
  133 | });
  134 | 
  135 | test('the director monitors every specialist’s calls on the Call monitor page', async ({ page }) => {
  136 |   await page.setViewportSize({ width: 1440, height: 1100 });
  137 |   const { requests } = await open(page, true);
  138 |   await expect(page.getByRole('heading', { name: 'Contact and support patterns' })).toHaveCount(0);
  139 |   await expect(page.getByRole('heading', { name: 'Red flags & development' })).toHaveCount(0);
  140 |   expect(requests[0].searchParams.get('agent_id')).toBeNull();
  141 |   const monitor = page.getByRole('region', { name: 'Call monitor' });
  142 |   await expect(monitor.getByRole('article', { name: /^Call to/ })).toHaveCount(2);
  143 |   await expect(monitor.getByRole('article', { name: 'Call to Bea Learner' })).toContainText('cut off · under 10 s');
  144 |   await expect(monitor.getByRole('article', { name: 'Call to Bea Learner' })).toContainText('No recording');
  145 |   await monitor.getByRole('article', { name: 'Call to Bea Learner' }).locator('.cl-toggle').click();
  146 |   await expect(monitor.getByRole('article', { name: 'Call to Bea Learner' })).toContainText('Zoom says cut off · under 10 s: check this outcome');
  147 |   await monitor.getByLabel('Specialist').selectOption('2');
  148 |   await expect.poll(() => requests.at(-1)?.searchParams.get('agent_id')).toBe('2');
  149 |   await expect(monitor.getByRole('article', { name: /^Call to/ })).toHaveCount(1);
  150 |   await monitor.screenshot({ path: test.info().outputPath('call-monitor.png') });
  151 | });
  152 | 
  153 | test('a call opens to what it did, the learner’s case, and its transcript with the AI review', async ({ page }) => {
  154 |   await page.setViewportSize({ width: 1440, height: 1100 });
  155 |   await open(page, false);
  156 |   const call = page.getByRole('article', { name: 'Call to Akmal Learner' });
  157 |   await call.locator('.cl-toggle').click();
  158 |   await expect(call.locator('.cl-toggle')).toHaveAttribute('aria-expanded', 'true');
  159 |   // The transcript waits in its own small accordion until asked for.
  160 |   const transcript = call.locator('details.cl-transcript');
  161 |   await expect(transcript).not.toHaveAttribute('open', '');
  162 |   await transcript.locator('summary').click();
  163 |   await expect(transcript).toContainText('Hello Akmal, it is about your catch-up.');
  164 |   await expect(transcript.getByRole('button', { name: 'Download text' })).toBeVisible();
  165 |   // The director (or the specialist) opens the learner's case from the call, to see everything done on it.
  166 |   await page.route('**/api/callcentre/tickets/1/**', route => route.fulfill({ status: 404, json: { detail: 'Record not found.' } }));
  167 |   const asked = page.waitForRequest(request => new URL(request.url()).pathname === '/api/callcentre/tickets/1/');
  168 |   await call.getByRole('button', { name: 'Open the learner’s case' }).click();
  169 |   await asked;
  170 |   await expect(page.locator('dialog.ed-case-dialog')).toBeVisible();
  171 | });
  172 | 
  173 | test('the director reviews a call’s case as it was when the specialist called, read only', async ({ page }) => {
  174 |   await page.setViewportSize({ width: 1440, height: 1100 });
  175 |   const { writes } = await open(page, true);
  176 |   await page.route('**/api/callcentre/call-log/11/', route => route.fulfill({ json: {
  177 |     id: 11, pressed_at: '2026-10-20T10:30:00Z', incoming: false, agent: { id: 1, name: 'Operator' }, number: '+447700900123',
  178 |     learner_email: 'akmal@example.org', recordings: [],
  179 |     zoom: { state: 'answered', id: 501, started_at: '2026-10-20T10:30:20Z', duration_seconds: 245, transcript: 'none' },
  180 |     cases: [{
  181 |       id: 1, source_type: 'attendance', status: 'resolved', issue_name: 'Marketing', issue_date: '2026-10-14', module: 'Marketing',
  182 |       booking_at: null, created_at: '2026-10-15T08:00:00Z', learner_email: 'akmal@example.org',
  183 |       contact: { learner_name: 'Akmal Learner', learner_phone: '+447700900999', coach: 'Coach Carter', organisation: 'Acme',
  184 |         programme: 'Level 3', manager_name: 'Mo Manager', manager_email: 'mo@acme.example' },
  185 |       at_call: { closed: false, next_followup_at: null, promised_at: null, calls_before: 1,
  186 |         last_outcome: { outcome: 'no_answer', option: '', note: 'Rang twice', at: '2026-10-17T09:00:00Z' } },
  187 |       before: [{ id: 5, kind: 'created', actor: 'System', data: {}, created_at: '2026-10-15T08:00:00Z' },
  188 |         { id: 6, kind: 'outcome', actor: 'Operator', data: { outcome: 'no_answer', note: 'Rang twice' }, created_at: '2026-10-17T09:00:00Z' }],
  189 |       during: [{ id: 7, kind: 'dial_requested', actor: 'Operator', data: {}, created_at: '2026-10-20T10:30:00Z' }],
  190 |       impact: LOG.calls[0].cases[0],
  191 |       after: [],
  192 |       now: { status: 'resolved', resolution_option: 'catch_up_session', resolved_at: '2026-10-20T10:36:00Z', resolved_by: 'agent',
  193 |         next_followup_at: null, archived: false },
  194 |     }],
  195 |   } }));
  196 |   const call = page.getByRole('article', { name: 'Call to Akmal Learner' });
  197 |   await call.locator('.cl-toggle').click();
  198 |   await call.getByRole('button', { name: 'See the full case at this call' }).click();
  199 |   const review = page.getByRole('dialog', { name: 'Call review' });
  200 |   await expect(review).toContainText('Review only');
  201 |   await expect(review).toContainText('When Operator called');
  202 |   await expect(review).toContainText('+447700900999');   // the number the specialist had then
  203 |   await expect(review).toContainText('Rang twice');
  204 |   await expect(review).toContainText('What this call did');
  205 |   await expect(review).toContainText('Was ill, booked a catch-up.');
  206 |   await expect(review).toContainText('Since then');
  207 |   // Read only: the only buttons close the review itself, and nothing was written.
  208 |   const buttons = await review.getByRole('button').allTextContents();
  209 |   expect(buttons.map(text => text.trim()).filter(text => !['×', 'Close'].includes(text))).toEqual([]);
  210 |   await expect(review.getByRole('button', { name: 'Close call review' })).toBeVisible();
  211 |   expect(writes).toEqual([]);
  212 |   await review.screenshot({ path: test.info().outputPath('call-review.png') });
  213 | });
  214 | 
```