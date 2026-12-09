# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: call-log.spec.ts >> the director reviews a call’s case as it was when the specialist called, read only
- Location: tests\ui\call-log.spec.ts:173:1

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
        - paragraph [ref=e18]: Monitor
        - button "Overview" [ref=e19] [cursor=pointer]:
          - img [ref=e20]
          - generic [ref=e22]: Overview
        - button "Coaches" [ref=e23] [cursor=pointer]:
          - img [ref=e24]
          - generic [ref=e26]: Coaches
        - button "Scorecards" [ref=e27] [cursor=pointer]:
          - img [ref=e28]
          - generic [ref=e30]: Scorecards
        - button "Satisfaction" [ref=e31] [cursor=pointer]:
          - img [ref=e32]
          - generic [ref=e34]: Satisfaction
        - button "Review meetings" [ref=e35] [cursor=pointer]:
          - img [ref=e36]
          - generic [ref=e38]: Review meetings
        - button "Review outcomes" [ref=e39] [cursor=pointer]:
          - img [ref=e40]
          - generic [ref=e42]: Review outcomes
        - button "Emails" [ref=e43] [cursor=pointer]:
          - img [ref=e44]
          - generic [ref=e46]: Emails
      - generic [ref=e47]:
        - paragraph [ref=e48]: Calls
        - button "Calls" [ref=e49] [cursor=pointer]:
          - img [ref=e50]
          - generic [ref=e52]: Calls
        - button "Missed calls & voicemails" [ref=e53] [cursor=pointer]:
          - img [ref=e54]
          - generic [ref=e56]: Missed calls & voicemails
        - button "Attendance edits" [ref=e57] [cursor=pointer]:
          - img [ref=e58]
          - generic [ref=e60]: Attendance edits
        - button "Task delegation" [ref=e61] [cursor=pointer]:
          - img [ref=e62]
          - generic [ref=e64]: Task delegation
        - button "Calling desk" [ref=e65] [cursor=pointer]:
          - img [ref=e66]
          - generic [ref=e68]: Calling desk
      - generic [ref=e69]:
        - paragraph [ref=e70]: Setup
        - button "Zoom Phone" [ref=e71] [cursor=pointer]:
          - img [ref=e72]
          - generic [ref=e74]: Zoom Phone
        - button "Learner allocation" [ref=e75] [cursor=pointer]:
          - img [ref=e76]
          - generic [ref=e78]: Learner allocation
        - button "Event allocation" [ref=e79] [cursor=pointer]:
          - img [ref=e80]
          - generic [ref=e82]: Event allocation
        - button "Coach booking links" [ref=e83] [cursor=pointer]:
          - img [ref=e84]
          - generic [ref=e86]: Coach booking links
        - button "Settings" [ref=e87] [cursor=pointer]:
          - img [ref=e88]
          - generic [ref=e90]: Settings
    - generic [ref=e91]:
      - text: Signed in as
      - strong [ref=e92]: operator@example.org
  - generic [ref=e93]:
    - banner [ref=e94]:
      - link "Back to dashboard" [ref=e95] [cursor=pointer]:
        - /url: /dashboard
        - img [ref=e96]
        - generic [ref=e98]: Back to dashboard
      - generic [ref=e99]:
        - generic "Europe/London — adjusts automatically for British Summer Time" [ref=e100]: "All times: London"
        - generic [ref=e101]: operator@example.org
        - button "Sign out" [ref=e102] [cursor=pointer]:
          - img [ref=e103]
          - generic [ref=e105]: Sign out
    - main [ref=e106]:
      - generic [ref=e109]:
        - generic [ref=e110]:
          - generic [ref=e111]:
            - generic [ref=e112]: Kent Business College · Engagement · Director
            - heading "Calls" [level=1] [ref=e113]
            - generic [ref=e114]: 20 Oct 2026 · Operator
          - generic [ref=e115]:
            - button "+ Request a call" [ref=e116] [cursor=pointer]
            - button "Refresh" [ref=e117] [cursor=pointer]
        - status [ref=e118]
        - generic [ref=e120]:
          - generic [ref=e121]:
            - generic [ref=e123]:
              - heading "Calls rated bad" [level=2] [ref=e124]
              - paragraph [ref=e125]: The AI rates each call transcript excellent, good or bad as it arrives. Calls rated bad are listed here with what went wrong and what to change. AI findings require a human review.
            - paragraph [ref=e126]: AI call review is switched off, so transcripts are not being rated.
            - group [ref=e127]:
              - generic "How the AI rates calls" [ref=e128] [cursor=pointer]
          - region "Call monitor" [ref=e129]:
            - generic [ref=e130]:
              - generic [ref=e131]:
                - generic [ref=e132]:
                  - heading "Call monitor" [level=2] [ref=e133]
                  - paragraph [ref=e134]: "Every call started with Call, and what it did to each case: the outcome, cases closed, sessions booked and satisfaction feedback. A call made from the Zoom app directly is not here."
                - generic [ref=e135]:
                  - generic [ref=e136]:
                    - text: Specialist
                    - combobox "Specialist" [ref=e137]:
                      - option "Everyone" [selected]
                      - option "Operator"
                      - option "Tina"
                  - generic [ref=e138]:
                    - text: Period
                    - combobox "Period" [ref=e139]:
                      - option "Today"
                      - option "Last 7 days" [selected]
                      - option "Last 30 days"
                      - option "Last 90 days"
                  - button "Refresh" [ref=e140] [cursor=pointer]
              - generic [ref=e141]:
                - article [ref=e142]:
                  - generic [ref=e143]: Calls
                  - strong [ref=e144]: "2"
                  - generic [ref=e145]: 1 answered
                - article [ref=e146]:
                  - generic [ref=e147]: Zoom has no call
                  - strong [ref=e148]: "0"
                  - generic [ref=e149]: Not counted
                - article [ref=e150]:
                  - generic [ref=e151]: Cases closed
                  - strong [ref=e152]: "2"
                  - generic [ref=e153]: By specialists
                - article [ref=e154]:
                  - generic [ref=e155]: Sessions booked
                  - strong [ref=e156]: "1"
                  - generic [ref=e157]: With coaches
                - article [ref=e158]:
                  - generic [ref=e159]: Satisfaction feedback
                  - strong [ref=e160]: "1"
                  - generic [ref=e161]: Reviews completed
            - generic [ref=e162]:
              - generic [ref=e163]:
                - article "Call to Akmal Learner" [ref=e164]:
                  - generic [ref=e165]:
                    - button "20/10/2026, 11:30:00 · Operator Akmal Learner 2 cases · 2 closed · 1 booked answered · 4m 5s Good" [expanded] [ref=e166] [cursor=pointer]:
                      - generic [ref=e167]: ›
                      - generic [ref=e168]:
                        - time [ref=e169]: 20/10/2026, 11:30:00 · Operator
                        - strong [ref=e170]: Akmal Learner
                        - generic [ref=e171]: 2 cases · 2 closed · 1 booked
                      - generic [ref=e172]:
                        - generic [ref=e173]: answered · 4m 5s
                        - generic [ref=e174]: Good
                    - generic "Recording of the call to Akmal Learner" [ref=e176]
                  - generic [ref=e177]:
                    - generic [ref=e178]:
                      - generic [ref=e179]: akmal@example.org
                      - generic [ref=e180]: "+447700900123"
                      - generic [ref=e181]:
                        - button "See the full case at this call" [ref=e182] [cursor=pointer]
                        - button "Open the case now" [ref=e183] [cursor=pointer]
                    - generic [ref=e184]:
                      - generic [ref=e185]:
                        - generic [ref=e186]:
                          - 'button "Missed lecture · #1" [ref=e187] [cursor=pointer]'
                          - generic [ref=e188]: "Now: Closed"
                        - paragraph [ref=e189]:
                          - strong [ref=e190]: "Reached: Book a catch-up session"
                          - generic [ref=e191]: “Was ill, booked a catch-up.”
                        - paragraph [ref=e192]: "Closed by this call: Catch-up booked in the LMS."
                        - generic [ref=e193]:
                          - generic [ref=e194]: Booked · Catch-up session
                          - strong [ref=e195]: 22/10/2026, 10:00:00
                          - generic [ref=e196]:
                            - term [ref=e197]: Coach
                            - definition [ref=e198]: Coach Carter
                            - term [ref=e199]: Join link
                            - definition [ref=e200]:
                              - link "https://zoom.example/j/1" [ref=e201] [cursor=pointer]:
                                - /url: https://zoom.example/j/1
                      - generic [ref=e202]:
                        - generic [ref=e203]:
                          - 'button "Learner satisfaction · #2" [ref=e204] [cursor=pointer]'
                          - generic [ref=e205]: "Now: Closed"
                        - paragraph [ref=e206]: No outcome saved for this case.
                        - paragraph [ref=e207]: Closed by this call
                        - generic [ref=e208]:
                          - generic [ref=e209]: Satisfaction feedback · Review completed · next due 20 Jan
                          - strong [ref=e210]: 4 / 5
                          - generic [ref=e211]:
                            - term [ref=e212]: Problem
                            - definition [ref=e213]: Lecture times clash with work
                            - term [ref=e214]: Agreed action
                            - definition [ref=e215]: Coach to share recordings
                            - term [ref=e216]: Note
                            - definition [ref=e217]: Enjoying the course.
                    - group [ref=e218]:
                      - generic "Transcript and AI review Ready" [ref=e219] [cursor=pointer]
                - article "Call to Bea Learner" [ref=e220]:
                  - generic [ref=e221]:
                    - button "20/10/2026, 12:00:00 · Tina Bea Learner 1 case cut off · under 10 s" [ref=e222] [cursor=pointer]:
                      - generic [ref=e223]: ›
                      - generic [ref=e224]:
                        - time [ref=e225]: 20/10/2026, 12:00:00 · Tina
                        - strong [ref=e226]: Bea Learner
                        - generic [ref=e227]: 1 case
                      - generic [ref=e229]: cut off · under 10 s
                    - generic [ref=e231]: No recording
              - navigation "Call history pages" [ref=e232]:
                - button "Previous page" [disabled] [ref=e233]: ←
                - button "Page 1" [ref=e235] [cursor=pointer]: "1"
                - button "Next page" [disabled] [ref=e236]: →
            - dialog "Call review" [ref=e237]:
              - generic [ref=e238]:
                - heading "Call review" [level=2] [ref=e239]
                - button "Close call review" [active] [ref=e240] [cursor=pointer]:
                  - generic [ref=e241]: ×
              - generic [ref=e243]:
                - generic [ref=e244]:
                  - generic [ref=e245]:
                    - paragraph [ref=e246]: Review only · 1 case on this call
                    - heading "Akmal Learner" [level=2] [ref=e247]
                    - paragraph [ref=e248]: Called 20/10/2026, 11:30:00 by Operator · +447700900123
                  - generic [ref=e249]:
                    - generic [ref=e250]: answered · 4m 5s
                    - paragraph [ref=e251]: Nothing on this page changes the case.
                - paragraph [ref=e252]: No recording for this call.
                - 'region "Missed lecture · #1" [ref=e253]':
                  - generic [ref=e254]:
                    - generic [ref=e255]:
                      - 'heading "Missed lecture · #1" [level=3] [ref=e256]'
                      - paragraph [ref=e257]: Lecture 14 Oct · Marketing
                    - generic [ref=e258]: "Now: Closed"
                  - generic [ref=e259]:
                    - article [ref=e260]:
                      - heading "When Operator called" [level=4] [ref=e261]
                      - generic [ref=e262]:
                        - generic [ref=e263]:
                          - term [ref=e264]: Case
                          - definition [ref=e265]: Open · opened 15 Oct
                        - generic [ref=e266]:
                          - term [ref=e267]: Calls before this one
                          - definition [ref=e268]: "1"
                        - generic [ref=e269]:
                          - term [ref=e270]: Last outcome
                          - definition [ref=e271]:
                            - text: No answer · 17/10/2026, 10:00:00
                            - generic [ref=e272]: “Rang twice”
                    - article [ref=e273]:
                      - heading "Contact details then" [level=4] [ref=e274]
                      - generic [ref=e275]:
                        - generic [ref=e276]:
                          - term [ref=e277]: Learner
                          - definition [ref=e278]: Akmal Learner
                        - generic [ref=e279]:
                          - term [ref=e280]: Phone
                          - definition [ref=e281]: "+447700900999"
                        - generic [ref=e282]:
                          - term [ref=e283]: Email
                          - definition [ref=e284]: akmal@example.org
                        - generic [ref=e285]:
                          - term [ref=e286]: Programme
                          - definition [ref=e287]: Level 3
                        - generic [ref=e288]:
                          - term [ref=e289]: Coach
                          - definition [ref=e290]: Coach Carter
                        - generic [ref=e291]:
                          - term [ref=e292]: Employer
                          - definition [ref=e293]: Acme
                        - generic [ref=e294]:
                          - term [ref=e295]: Line manager
                          - definition [ref=e296]:
                            - text: Mo Manager
                            - generic [ref=e297]: mo@acme.example
                  - group [ref=e298]:
                    - generic "History Operator could see · 2 entries" [ref=e299] [cursor=pointer]
                  - generic [ref=e300]:
                    - heading "What this call did" [level=4] [ref=e301]
                    - paragraph [ref=e302]:
                      - strong [ref=e303]: "Reached: Book a catch-up session"
                      - generic [ref=e304]: “Was ill, booked a catch-up.”
                    - paragraph [ref=e305]: "Closed by this call: Catch-up booked in the LMS."
                    - generic [ref=e306]:
                      - generic [ref=e307]: Booked · Catch-up session
                      - strong [ref=e308]: 22/10/2026, 10:00:00
                      - generic [ref=e309]:
                        - term [ref=e310]: Coach
                        - definition [ref=e311]: Coach Carter
                        - term [ref=e312]: Join link
                        - definition [ref=e313]:
                          - link "https://zoom.example/j/1" [ref=e314] [cursor=pointer]:
                            - /url: https://zoom.example/j/1
                    - group [ref=e315]:
                      - generic "Every step of the call · 1" [ref=e316] [cursor=pointer]
                  - generic [ref=e317]:
                    - heading "Since then" [level=4] [ref=e318]
                    - paragraph [ref=e319]: Closed 20/10/2026, 11:36:00 by agent · Book a catch-up session
                    - paragraph [ref=e320]: Nothing has happened to this case since this call.
          - region "Search call transcripts" [ref=e321]:
            - generic [ref=e323]:
              - heading "Search call transcripts" [level=2] [ref=e324]
              - paragraph [ref=e325]: Find every call where a phrase was said, e.g. “gateway”, “withdraw” or a coach’s name.
            - search [ref=e326]:
              - textbox "Phrase" [ref=e327]:
                - /placeholder: Words said on the call
              - combobox "Period" [ref=e328]:
                - option "Last 7 days"
                - option "Last 30 days" [selected]
                - option "Last 90 days"
              - button "Search" [disabled] [ref=e329]
```

# Test source

```ts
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
  132 |   expect(writes).toEqual([]);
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
> 211 |   expect(writes).toEqual([]);
      |                  ^ Error: expect(received).toEqual(expected) // deep equality
  212 |   await review.screenshot({ path: test.info().outputPath('call-review.png') });
  213 | });
  214 | 
```