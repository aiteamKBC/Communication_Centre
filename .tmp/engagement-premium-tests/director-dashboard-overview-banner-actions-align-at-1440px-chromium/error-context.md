# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: director-dashboard.spec.ts >> overview banner actions align at 1440px
- Location: tests\ui\director-dashboard.spec.ts:173:3

# Error details

```
Error: expect(received).toBe(expected) // Object.is equality

Expected: -175
Received: 50

Call Log:
- Timeout 10000ms exceeded while waiting on the predicate
```

# Page snapshot

```yaml
- generic [active] [ref=e1]:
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
        - strong [ref=e92]: director@example.org
    - generic [ref=e93]:
      - banner [ref=e94]:
        - link "Back to dashboard" [ref=e95] [cursor=pointer]:
          - /url: /dashboard
          - img [ref=e96]
          - generic [ref=e98]: Back to dashboard
        - generic [ref=e99]:
          - generic "Europe/London — adjusts automatically for British Summer Time" [ref=e100]: "All times: London"
          - generic [ref=e101]: director@example.org
          - button "Sign out" [ref=e102] [cursor=pointer]:
            - img [ref=e103]
            - generic [ref=e105]: Sign out
      - main [ref=e106]:
        - generic [ref=e109]:
          - status [ref=e110]
          - generic [ref=e112]:
            - region "Overview" [ref=e113]:
              - generic [ref=e114]:
                - paragraph [ref=e115]: Kent Business College · Engagement · Director
                - heading "Overview" [level=1] [ref=e116]
                - paragraph [ref=e117]: 20 Oct 2026 · Director
                - paragraph [ref=e118]: See your team’s live call activity, the actions that need attention, and performance across calls and events.
              - generic [ref=e119]:
                - button "+ Request a call" [ref=e120] [cursor=pointer]
                - group [ref=e121]:
                  - generic "Needs you, 6 items" [ref=e122] [cursor=pointer]:
                    - img [ref=e123]
                    - generic [ref=e125]: "6"
                - button "Refresh" [ref=e126] [cursor=pointer]:
                  - img [ref=e127]
            - region "The board today" [ref=e132]:
              - generic [ref=e133]:
                - generic [ref=e134]:
                  - heading "The board today" [level=2] [ref=e135]
                  - paragraph [ref=e136]: 1 on a call now · live from Zoom
                - list "Key" [ref=e137]:
                  - listitem [ref=e138]: On a call
                  - listitem [ref=e140]: Ringing
                  - listitem [ref=e142]: Available
                  - listitem [ref=e144]: Away or offline
                  - listitem [ref=e146]: Learner calls
                  - listitem [ref=e148]: Event calls
              - list [ref=e150]:
                - listitem [ref=e151]:
                  - 'button "Alice Brown: open their page" [ref=e152] [cursor=pointer]':
                    - generic [ref=e154]:
                      - strong [ref=e155]: Alice Brown
                      - generic [ref=e156]: On a call · 4:20 · Ann Smith
                    - generic [ref=e157]:
                      - generic [ref=e158]: "20"
                      - text: calls
                      - generic [ref=e159]: 11 answered
                    - 'meter "Alice Brown: talk time today" [ref=e160]'
                    - generic [ref=e161]:
                      - generic [ref=e162]: 2h 34m 20s
                      - generic [ref=e163]: of 3h 0m 0s
                - listitem [ref=e164]:
                  - 'button "Tina Shah: open their page" [ref=e165] [cursor=pointer]':
                    - generic [ref=e167]:
                      - strong [ref=e168]: Tina Shah
                      - generic [ref=e169]: Being rung · Ben Ray (line manager)
                    - generic [ref=e170]:
                      - generic [ref=e171]: "15"
                      - text: calls
                      - generic [ref=e172]: 8 answered
                    - 'meter "Tina Shah: talk time today" [ref=e173]'
                    - generic [ref=e174]:
                      - generic [ref=e175]: 1h 52m 30s
                      - generic [ref=e176]: of 3h 0m 0s
                - listitem [ref=e177]:
                  - 'button "Omar Patel: open their page" [ref=e178] [cursor=pointer]':
                    - generic [ref=e180]:
                      - strong [ref=e181]: Omar Patel
                      - generic [ref=e182]: Available
                    - generic [ref=e183]:
                      - generic [ref=e184]: "10"
                      - text: calls
                      - generic [ref=e185]: 6 answered
                    - 'meter "Omar Patel: talk time today" [ref=e186]'
                    - generic [ref=e187]:
                      - generic [ref=e188]: 1h 15m 0s
                      - generic [ref=e189]: of 3h 0m 0s
                - listitem [ref=e190]:
                  - 'button "Grace Lee: open their page" [ref=e191] [cursor=pointer]':
                    - generic [ref=e193]:
                      - strong [ref=e194]: Grace Lee
                      - generic [ref=e195]: Away
                    - generic [ref=e196]:
                      - generic [ref=e197]: "6"
                      - text: calls
                      - generic [ref=e198]: 3 answered
                    - 'meter "Grace Lee: talk time today" [ref=e199]'
                    - generic [ref=e200]:
                      - generic [ref=e201]: 0h 45m 0s
                      - generic [ref=e202]: of 3h 0m 0s
            - region "October 2026" [ref=e203]:
              - generic [ref=e204]:
                - generic [ref=e205]:
                  - paragraph [ref=e206]: The month in calls so far
                  - heading "October 2026" [level=2] [ref=e207]
                - generic [ref=e208]:
                  - generic [ref=e209]: Month
                  - 'button "Month: October 2026" [ref=e210] [cursor=pointer]':
                    - text: October 2026
                    - img [ref=e211]
              - generic [ref=e214]:
                - generic [ref=e215]:
                  - generic [ref=e216]: Calls made
                  - strong [ref=e217]: "860"
                  - generic [ref=e218]: 479 answered
                - generic [ref=e219]:
                  - generic [ref=e220]: Answer rate
                  - strong [ref=e221]: 56%
                  - generic [ref=e222]: Answered of calls made
                - generic [ref=e223]:
                  - generic [ref=e224]: Talk time
                  - strong [ref=e225]: 98h 10m 30s
                  - generic [ref=e226]: Confirmed by Zoom
                - generic [ref=e227]:
                  - generic [ref=e228]: Learners reached
                  - strong [ref=e229]: "153"
                  - generic [ref=e230]: Added up per specialist
                - generic [ref=e231]:
                  - generic [ref=e232]: Cases resolved
                  - strong [ref=e233]: "77"
                  - generic [ref=e234]: 9 by AI review · 14 by evidence
                - generic [ref=e235]:
                  - generic [ref=e236]: Cases gone late
                  - strong [ref=e237]: "2"
                  - generic [ref=e238]: Passed their call date this month
              - generic [ref=e239]:
                - article [ref=e240]:
                  - heading "Talk time per day" [level=3] [ref=e241]
                  - paragraph [ref=e242]: Each colour is a specialist; the gold line is the team’s daily target.
                  - img "Talk time per working day against a daily target of 12h 0m 0s" [ref=e243]:
                    - generic [ref=e245]:
                      - list [ref=e247]:
                        - listitem [ref=e248]:
                          - img "Alice Brown legend icon" [ref=e249]
                          - text: Alice Brown
                        - listitem [ref=e251]:
                          - img "Tina Shah legend icon" [ref=e252]
                          - text: Tina Shah
                        - listitem [ref=e254]:
                          - img "Omar Patel legend icon" [ref=e255]
                          - text: Omar Patel
                        - listitem [ref=e257]:
                          - img "Grace Lee legend icon" [ref=e258]
                          - text: Grace Lee
                      - application [ref=e260]:
                        - generic [ref=e264]:
                          - generic [ref=e266]: 1 Oct
                          - generic [ref=e268]: 5 Oct
                          - generic [ref=e270]: 7 Oct
                          - generic [ref=e272]: 9 Oct
                          - generic [ref=e274]: 13 Oct
                          - generic [ref=e276]: 15 Oct
                          - generic [ref=e278]: 20 Oct
                        - generic [ref=e280]:
                          - generic [ref=e282]: 0h
                          - generic [ref=e284]: 3h
                          - generic [ref=e286]: 6h
                          - generic [ref=e288]: 9h
                          - generic [ref=e290]: 12h
                        - generic [ref=e292]: Target 12h 0m 0s
                - article [ref=e417]:
                  - heading "Calls per day" [level=3] [ref=e418]
                  - paragraph [ref=e419]: Answered, and not answered (voicemail, no answer, busy).
                  - img "Calls made per working day, answered and not answered" [ref=e420]:
                    - generic [ref=e422]:
                      - list [ref=e424]:
                        - listitem [ref=e425]:
                          - img "Answered legend icon" [ref=e426]
                          - text: Answered
                        - listitem [ref=e428]:
                          - img "Not answered legend icon" [ref=e429]
                          - text: Not answered
                      - application [ref=e431]:
                        - generic [ref=e435]:
                          - generic [ref=e437]: 1 Oct
                          - generic [ref=e439]: 5 Oct
                          - generic [ref=e441]: 7 Oct
                          - generic [ref=e443]: 9 Oct
                          - generic [ref=e445]: 13 Oct
                          - generic [ref=e447]: 15 Oct
                          - generic [ref=e449]: 20 Oct
                        - generic [ref=e451]:
                          - generic [ref=e453]: "0"
                          - generic [ref=e455]: "20"
                          - generic [ref=e457]: "40"
                          - generic [ref=e459]: "60"
                          - generic [ref=e461]: "80"
            - region "The team" [ref=e524]:
              - generic [ref=e525]:
                - generic [ref=e526]:
                  - paragraph [ref=e527]: Ranked by talk time this month
                  - heading "The team" [level=2] [ref=e528]
                - button "Weekly scorecards" [ref=e529] [cursor=pointer]
              - table [ref=e532]:
                - rowgroup [ref=e533]:
                  - row "Specialist Today Calls Answer rate Talk time Resolved Call quality Their open cases" [ref=e534]:
                    - columnheader "Specialist" [ref=e535]
                    - columnheader "Today" [ref=e536]
                    - columnheader "Calls" [ref=e537]
                    - columnheader "Answer rate" [ref=e538]
                    - columnheader "Talk time" [ref=e539]
                    - columnheader "Resolved" [ref=e540]
                    - columnheader "Call quality" [ref=e541]
                    - columnheader "Their open cases" [ref=e542]
                - rowgroup [ref=e543]:
                  - row "1 Alice Brown 2h 34m 20s of 3h 0m 0s 336 188 answered 56% 38h 30m 0s 30 9 excellent · 14 good · 1 bad 9 4 past their date" [ref=e544]:
                    - cell "1 Alice Brown" [ref=e545]:
                      - button "1 Alice Brown" [ref=e546] [cursor=pointer]:
                        - generic [ref=e547]: "1"
                        - text: Alice Brown
                    - cell "2h 34m 20s of 3h 0m 0s" [ref=e548]:
                      - text: 2h 34m 20s
                      - generic [ref=e549]: of 3h 0m 0s
                    - cell "336 188 answered" [ref=e550]:
                      - text: "336"
                      - generic [ref=e551]: 188 answered
                    - cell "56%" [ref=e552]
                    - cell "38h 30m 0s" [ref=e553]
                    - cell "30" [ref=e554]
                    - cell "9 excellent · 14 good · 1 bad" [ref=e555]:
                      - generic "9 excellent, 14 good, 1 bad" [ref=e556]:
                        - generic [ref=e561]:
                          - text: 9 excellent · 14 good ·
                          - generic [ref=e562]: 1 bad
                    - cell "9 4 past their date" [ref=e563]:
                      - text: "9"
                      - generic [ref=e564]: 4 past their date
                  - row "2 Tina Shah 1h 52m 30s of 3h 0m 0s 255 143 answered 56% 28h 52m 30s 23 4 excellent · 12 good · 3 bad 12 0 past their date" [ref=e565]:
                    - cell "2 Tina Shah" [ref=e566]:
                      - button "2 Tina Shah" [ref=e567] [cursor=pointer]:
                        - generic [ref=e568]: "2"
                        - text: Tina Shah
                    - cell "1h 52m 30s of 3h 0m 0s" [ref=e569]:
                      - text: 1h 52m 30s
                      - generic [ref=e570]: of 3h 0m 0s
                    - cell "255 143 answered" [ref=e571]:
                      - text: "255"
                      - generic [ref=e572]: 143 answered
                    - cell "56%" [ref=e573]
                    - cell "28h 52m 30s" [ref=e574]
                    - cell "23" [ref=e575]
                    - cell "4 excellent · 12 good · 3 bad" [ref=e576]:
                      - generic "4 excellent, 12 good, 3 bad" [ref=e577]:
                        - generic [ref=e582]:
                          - text: 4 excellent · 12 good ·
                          - generic [ref=e583]: 3 bad
                    - cell "12 0 past their date" [ref=e584]:
                      - text: "12"
                      - generic [ref=e585]: 0 past their date
                  - row "3 Omar Patel 1h 15m 0s of 3h 0m 0s 171 95 answered 56% 19h 15m 0s 15 2 excellent · 6 good · 0 bad 9 0 past their date" [ref=e586]:
                    - cell "3 Omar Patel" [ref=e587]:
                      - button "3 Omar Patel" [ref=e588] [cursor=pointer]:
                        - generic [ref=e589]: "3"
                        - text: Omar Patel
                    - cell "1h 15m 0s of 3h 0m 0s" [ref=e590]:
                      - text: 1h 15m 0s
                      - generic [ref=e591]: of 3h 0m 0s
                    - cell "171 95 answered" [ref=e592]:
                      - text: "171"
                      - generic [ref=e593]: 95 answered
                    - cell "56%" [ref=e594]
                    - cell "19h 15m 0s" [ref=e595]
                    - cell "15" [ref=e596]
                    - cell "2 excellent · 6 good · 0 bad" [ref=e597]:
                      - generic "2 excellent, 6 good, 0 bad" [ref=e598]:
                        - generic [ref=e602]:
                          - text: 2 excellent · 6 good ·
                          - generic [ref=e603]: 0 bad
                    - cell "9 0 past their date" [ref=e604]:
                      - text: "9"
                      - generic [ref=e605]: 0 past their date
                  - row "4 Grace Lee 0h 45m 0s of 3h 0m 0s 98 53 answered 54% 11h 33m 0s 9 No rated calls 11 0 past their date" [ref=e606]:
                    - cell "4 Grace Lee" [ref=e607]:
                      - button "4 Grace Lee" [ref=e608] [cursor=pointer]:
                        - generic [ref=e609]: "4"
                        - text: Grace Lee
                    - cell "0h 45m 0s of 3h 0m 0s" [ref=e610]:
                      - text: 0h 45m 0s
                      - generic [ref=e611]: of 3h 0m 0s
                    - cell "98 53 answered" [ref=e612]:
                      - text: "98"
                      - generic [ref=e613]: 53 answered
                    - cell "54%" [ref=e614]
                    - cell "11h 33m 0s" [ref=e615]
                    - cell "9" [ref=e616]
                    - cell "No rated calls" [ref=e617]
                    - cell "11 0 past their date" [ref=e618]:
                      - text: "11"
                      - generic [ref=e619]: 0 past their date
  - generic [ref=e620]: "0"
```

# Test source

```ts
  88  |           agent: { id: agent.id, name: agent.display_name }, calls: 40, answered: 22, not_answered: 18, reach_rate: 55, learners_reached: 19,
  89  |           talk_seconds: 9000, talk_out_seconds: 8400, incoming_answered: 2, talk_in_seconds: 600, target_seconds: 54000, working_days: 2,
  90  |           short_answered: 0, wrap_up_median_seconds: 95, forms_saved: 20, forms_missing: 0, closed: 6,
  91  |           callbacks: { received: 4, done: 3, open: 1, median_minutes: 35 }, recordings_missing: 0, reviews: { excellent: 4, good: 10, bad: 1 } })) });
  92  |       case '/api/callcentre/call-log/':
  93  |         return json({ calls: [], total: 0, page: 1, page_size: 25, has_next: false, summary: { calls: 0, answered: 0, not_matched: 0, closed: 0, booked: 0, feedback: 0 } });
  94  |       case '/api/auth/access/': return json({ id: 1, email: 'director@example.org', access: {}, groups: [] });
  95  |       default: return json({});
  96  |     }
  97  |   });
  98  |   const errors: string[] = [];
  99  |   page.on('pageerror', error => errors.push(error.message));
  100 |   await page.goto(path);
  101 |   return { asked, errors };
  102 | }
  103 | 
  104 | test('the overview shows the board live, what needs the director, the month in graphs and the team ranked', async ({ page }) => {
  105 |   await page.setViewportSize({ width: 1440, height: 1000 });
  106 |   const { errors } = await open(page);
  107 |   await expect(page.getByRole('heading', { name: 'Overview', exact: true }), errors.join('; ')).toBeVisible();
  108 |   const board = page.getByRole('region', { name: 'The board today' });
  109 |   await expect(board.getByRole('listitem').filter({ hasText: 'Alice Brown' })).toContainText(/On a call · 4:0\d · Ann Smith/);
  110 |   await expect(board.getByRole('listitem').filter({ hasText: 'Tina Shah' })).toContainText('Being rung · Ben Ray (line manager)');
  111 |   await expect(board.getByRole('listitem').filter({ hasText: 'Alice Brown' })).toHaveCSS('background-color', 'rgb(56, 36, 73)');
  112 |   await expect(board.getByRole('meter', { name: 'Grace Lee: talk time today' })).toBeVisible();
  113 |   await page.getByLabel(/Needs you, \d+ items?/).click();
  114 |   const needs = page.getByRole('region', { name: 'Needs you' });
  115 |   await expect(needs.getByRole('button', { name: /3 learners waiting for a call back/ })).toBeVisible();
  116 |   await expect(needs.getByRole('button', { name: /1 Zoom changes that stop matching or recording/ })).toBeVisible();
  117 |   await expect(needs.getByRole('button', { name: /^5 learners in the shared queue/ })).toBeVisible();
  118 |   await expect(page.locator('.dd-figure').filter({ has: page.getByText('Calls made', { exact: true }) }).locator('strong')).toHaveText('860');
  119 |   await expect(page.getByRole('img', { name: /Talk time per working day/ }).locator('.recharts-bar-rectangle').first()).toBeVisible();
  120 |   await expect(page.getByRole('img', { name: /Calls made per working day/ })).toBeVisible();
  121 |   await page.screenshot({ path: test.info().outputPath('overview.png'), fullPage: true });
  122 | 
  123 |   // The sidebar: Monitor, Calls and cases, Setup; Zoom Phone stays.
  124 |   const nav = page.getByRole('navigation').first();
  125 |   for (const name of ['Overview', 'Scorecards', 'Calls', 'Calling desk', 'Zoom Phone', 'Learner allocation', 'Settings']) {
  126 |     await expect(nav.getByRole('button', { name, exact: true })).toBeVisible();
  127 |   }
  128 |   await expect(nav.getByRole('button', { name: 'Specialists', exact: true })).toHaveCount(0);
  129 |   await needs.getByRole('button', { name: /learners waiting for a call back/ }).click();
  130 |   await expect(page.getByRole('heading', { name: 'Missed calls & voicemails', level: 1 })).toBeVisible();
  131 | });
  132 | 
  133 | test('each specialist has a page: live line, lists today, month, graphs, caseload, quality, week and calls', async ({ page }) => {
  134 |   await page.setViewportSize({ width: 1440, height: 1000 });
  135 |   const { asked } = await open(page);
  136 |   await page.getByRole('region', { name: 'The team' }).getByRole('button', { name: /Tina Shah/ }).click();
  137 |   await expect(page.getByRole('heading', { name: 'Tina Shah', level: 2 })).toBeVisible();
  138 |   await expect(page.getByText('Ranked 2 of 4 by talk time this month')).toBeVisible();
  139 |   await expect(page.getByRole('region', { name: 'Now' })).toContainText('Being rung');
  140 |   await expect(page.getByRole('list', { name: "Tina's open cases by stage" })).toBeVisible();
  141 |   await expect(page.getByRole('button', { name: /Did not confirm the catch-up date/ })).toBeVisible();
  142 |   const week = page.getByRole('region', { name: 'Weekly scorecard' });
  143 |   await expect(week.getByRole('row')).toHaveCount(2);   // header + Tina only
  144 |   await expect(page.getByRole('region', { name: 'Tina’s lists' })).toBeVisible();
  145 |   await expect.poll(() => asked.some(url => url.pathname.endsWith('/call-log/') && url.searchParams.get('agent_id') === '2')).toBe(true);
  146 |   // Missed calls to call back have their own page; the specialist page no longer repeats them.
  147 |   expect(asked.some(url => url.pathname.endsWith('/inbound/') && url.searchParams.get('agent_id') === '2')).toBe(false);
  148 |   await page.screenshot({ path: test.info().outputPath('specialist.png'), fullPage: true });
  149 |   await page.getByRole('button', { name: 'Omar Patel' }).click();
  150 |   await expect(page.getByRole('heading', { name: 'Omar Patel', level: 2 })).toBeVisible();
  151 |   await page.getByRole('button', { name: '← Overview' }).click();
  152 |   await expect(page.getByRole('button', { name: /Grace Lee/ })).toBeVisible();
  153 |   await expect(page.getByRole('heading', { name: 'Overview', level: 1 })).toBeVisible();
  154 | });
  155 | 
  156 | test('the old Import & export and Connections links land on Settings, which now holds both', async ({ page }) => {
  157 |   await page.setViewportSize({ width: 1280, height: 900 });
  158 |   await open(page, '/dashboard/call-centre?view=connections');
  159 |   await expect(page.getByRole('heading', { name: 'Settings', level: 1 })).toBeVisible();
  160 |   await expect(page.getByRole('navigation').first().getByRole('button', { name: 'Settings', exact: true })).toHaveAttribute('aria-current', 'page');
  161 | });
  162 | 
  163 | test('the overview works on a phone', async ({ page }) => {
  164 |   await page.setViewportSize({ width: 390, height: 844 });
  165 |   await open(page);
  166 |   await expect(page.getByRole('region', { name: 'The board today' })).toBeVisible();
  167 |   const width = await page.evaluate(() => document.documentElement.scrollWidth);
  168 |   expect(width).toBeLessThanOrEqual(390);
  169 |   await page.screenshot({ path: test.info().outputPath('overview-phone.png'), fullPage: true });
  170 | });
  171 | 
  172 | for (const width of [1440, 390]) {
  173 |   test(`overview banner actions align at ${width}px`, async ({ page }) => {
  174 |     await page.setViewportSize({ width, height: 900 });
  175 |     await open(page);
  176 |     const request = await page.getByRole('button', { name: /Request a call/ }).boundingBox();
  177 |     const priorities = await page.getByLabel(/Needs you, \d+ items?/).boundingBox();
  178 |     const refresh = await page.getByRole('button', { name: 'Refresh', exact: true }).boundingBox();
  179 |     expect(request && priorities && refresh).toBeTruthy();
  180 |     expect(Math.abs((request!.y + request!.height / 2) - (priorities!.y + priorities!.height / 2))).toBeLessThan(2);
  181 |     expect(Math.abs((refresh!.y + refresh!.height / 2) - (priorities!.y + priorities!.height / 2))).toBeLessThan(2);
  182 |     expect(request!.height).toBeLessThan(55);
  183 |     const requestButton = page.getByRole('button', { name: /Request a call/ });
  184 |     await requestButton.hover();
  185 |     await expect.poll(() => requestButton.evaluate(element => {
  186 |       const wave = getComputedStyle(element, '::after');
  187 |       return Math.round(parseFloat(wave.top) / element.clientHeight * 100);
> 188 |     })).toBe(-175);
      |         ^ Error: expect(received).toBe(expected) // Object.is equality
  189 |     const prioritiesButton = page.getByLabel(/Needs you, \d+ items?/);
  190 |     await prioritiesButton.click();
  191 |     await expect(page.getByRole('region', { name: 'Needs you' })).toBeVisible();
  192 |     const opened = await prioritiesButton.boundingBox();
  193 |     expect(Math.abs(opened!.y - priorities!.y)).toBeLessThan(1);
  194 |     await expect(prioritiesButton).toHaveCSS('outline-style', 'none');
  195 |   });
  196 | }
  197 | 
  198 | test('month picker limits future months and selects an earlier month', async ({ page }) => {
  199 |   const { asked } = await open(page);
  200 |   const trigger = page.getByRole('button', { name: 'Month: October 2026' });
  201 |   await trigger.click();
  202 |   const picker = page.getByRole('group', { name: 'Choose month' });
  203 |   await expect(picker.getByRole('button', { name: 'Nov' })).toBeDisabled();
  204 |   await expect(picker.getByRole('button', { name: 'Oct' })).toHaveAttribute('aria-pressed', 'true');
  205 |   await picker.getByRole('button', { name: 'Previous year' }).click();
  206 |   await expect(picker.getByText('2025')).toBeVisible();
  207 |   await picker.getByRole('button', { name: 'Dec' }).click();
  208 |   await expect(picker).toBeHidden();
  209 |   await expect.poll(() => asked.some(url => url.pathname === '/api/callcentre/overview/' && url.searchParams.get('month') === '2025-12')).toBe(true);
  210 |   await trigger.click();
  211 |   await page.keyboard.press('Escape');
  212 |   await expect(picker).toBeHidden();
  213 |   await expect(trigger).toBeFocused();
  214 | });
  215 | 
```