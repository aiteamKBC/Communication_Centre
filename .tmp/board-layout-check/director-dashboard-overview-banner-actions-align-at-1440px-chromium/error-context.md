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
        - link "Back to Communication Centre Leave this dashboard" [ref=e95] [cursor=pointer]:
          - /url: /dashboard
          - img [ref=e96]
          - generic [ref=e98]:
            - text: Back to Communication Centre
            - generic [ref=e99]: Leave this dashboard
        - generic [ref=e100]:
          - generic "Europe/London — adjusts automatically for British Summer Time" [ref=e101]: "All times: London"
          - generic [ref=e102]: director@example.org
          - button "Sign out" [ref=e103] [cursor=pointer]:
            - img [ref=e104]
            - generic [ref=e106]: Sign out
      - main [ref=e107]:
        - generic [ref=e110]:
          - status [ref=e111]
          - generic [ref=e113]:
            - region "Overview" [ref=e114]:
              - generic [ref=e115]:
                - paragraph [ref=e116]: Kent Business College · Engagement · Director
                - heading "Overview" [level=1] [ref=e117]
                - paragraph [ref=e118]: 20 Oct 2026 · Director
                - paragraph [ref=e119]: See your team’s live call activity, the actions that need attention, and performance across calls and events.
              - generic [ref=e120]:
                - button "+ Request a call" [ref=e121] [cursor=pointer]
                - group [ref=e122]:
                  - generic "Needs you, 6 items" [ref=e123] [cursor=pointer]:
                    - img [ref=e124]
                    - generic [ref=e126]: "6"
                - button "Refresh" [ref=e127] [cursor=pointer]:
                  - img [ref=e128]
            - region "The board today" [ref=e133]:
              - generic [ref=e134]:
                - generic [ref=e135]:
                  - heading "The board today" [level=2] [ref=e136]
                  - paragraph [ref=e137]: 1 on a call now · live from Zoom
                - list "Key" [ref=e138]:
                  - listitem [ref=e139]: On a call
                  - listitem [ref=e141]: Ringing
                  - listitem [ref=e143]: Available
                  - listitem [ref=e145]: Away or offline
                  - listitem [ref=e147]: Learner calls
                  - listitem [ref=e149]: Event calls
              - list [ref=e151]:
                - listitem [ref=e152]:
                  - 'button "Alice Brown: open their page" [ref=e153] [cursor=pointer]':
                    - generic [ref=e155]:
                      - strong [ref=e156]: Alice Brown
                      - generic [ref=e157]: On a call · 4:07 · Ann Smith
                    - generic [ref=e158]:
                      - generic [ref=e159]: 20 calls
                      - generic [ref=e160]: 11 answered
                    - 'meter "Alice Brown: talk time today" [ref=e161]'
                    - generic [ref=e162]:
                      - generic [ref=e163]: 2h 34m 7s
                      - generic [ref=e164]: of 3h 0m 0s
                - listitem [ref=e165]:
                  - 'button "Tina Shah: open their page" [ref=e166] [cursor=pointer]':
                    - generic [ref=e168]:
                      - strong [ref=e169]: Tina Shah
                      - generic [ref=e170]: Being rung · Ben Ray (line manager)
                    - generic [ref=e171]:
                      - generic [ref=e172]: 15 calls
                      - generic [ref=e173]: 8 answered
                    - 'meter "Tina Shah: talk time today" [ref=e174]'
                    - generic [ref=e175]:
                      - generic [ref=e176]: 1h 52m 30s
                      - generic [ref=e177]: of 3h 0m 0s
                - listitem [ref=e178]:
                  - 'button "Omar Patel: open their page" [ref=e179] [cursor=pointer]':
                    - generic [ref=e181]:
                      - strong [ref=e182]: Omar Patel
                      - generic [ref=e183]: Available
                    - generic [ref=e184]:
                      - generic [ref=e185]: 10 calls
                      - generic [ref=e186]: 6 answered
                    - 'meter "Omar Patel: talk time today" [ref=e187]'
                    - generic [ref=e188]:
                      - generic [ref=e189]: 1h 15m 0s
                      - generic [ref=e190]: of 3h 0m 0s
                - listitem [ref=e191]:
                  - 'button "Grace Lee: open their page" [ref=e192] [cursor=pointer]':
                    - generic [ref=e194]:
                      - strong [ref=e195]: Grace Lee
                      - generic [ref=e196]: Away
                    - generic [ref=e197]:
                      - generic [ref=e198]: 6 calls
                      - generic [ref=e199]: 3 answered
                    - 'meter "Grace Lee: talk time today" [ref=e200]'
                    - generic [ref=e201]:
                      - generic [ref=e202]: 0h 45m 0s
                      - generic [ref=e203]: of 3h 0m 0s
            - region "October 2026" [ref=e204]:
              - generic [ref=e205]:
                - generic [ref=e206]:
                  - paragraph [ref=e207]: The month in calls so far
                  - heading "October 2026" [level=2] [ref=e208]
                - generic [ref=e209]:
                  - generic [ref=e210]: Month
                  - 'button "Month: October 2026" [ref=e211] [cursor=pointer]':
                    - text: October 2026
                    - img [ref=e212]
              - generic [ref=e215]:
                - generic [ref=e216]:
                  - generic [ref=e217]: Calls made
                  - strong [ref=e218]: "860"
                  - generic [ref=e219]: 479 answered
                - generic [ref=e220]:
                  - generic [ref=e221]: Answer rate
                  - strong [ref=e222]: 56%
                  - generic [ref=e223]: Answered of calls made
                - generic [ref=e224]:
                  - generic [ref=e225]: Talk time
                  - strong [ref=e226]: 98h 10m 30s
                  - generic [ref=e227]: Confirmed by Zoom
                - generic [ref=e228]:
                  - generic [ref=e229]: Learners reached
                  - strong [ref=e230]: "153"
                  - generic [ref=e231]: Added up per specialist
                - generic [ref=e232]:
                  - generic [ref=e233]: Cases resolved
                  - strong [ref=e234]: "77"
                  - generic [ref=e235]: 9 by AI review · 14 by evidence
                - generic [ref=e236]:
                  - generic [ref=e237]: Cases gone late
                  - strong [ref=e238]: "2"
                  - generic [ref=e239]: Passed their call date this month
              - generic [ref=e240]:
                - article [ref=e241]:
                  - heading "Talk time per day" [level=3] [ref=e242]
                  - paragraph [ref=e243]: Each colour is a specialist; the gold line is the team’s daily target.
                  - img "Talk time per working day against a daily target of 12h 0m 0s" [ref=e244]:
                    - generic [ref=e246]:
                      - list [ref=e248]:
                        - listitem [ref=e249]:
                          - img "Alice Brown legend icon" [ref=e250]
                          - text: Alice Brown
                        - listitem [ref=e252]:
                          - img "Tina Shah legend icon" [ref=e253]
                          - text: Tina Shah
                        - listitem [ref=e255]:
                          - img "Omar Patel legend icon" [ref=e256]
                          - text: Omar Patel
                        - listitem [ref=e258]:
                          - img "Grace Lee legend icon" [ref=e259]
                          - text: Grace Lee
                      - application [ref=e261]:
                        - generic [ref=e265]:
                          - generic [ref=e267]: 1 Oct
                          - generic [ref=e269]: 5 Oct
                          - generic [ref=e271]: 7 Oct
                          - generic [ref=e273]: 9 Oct
                          - generic [ref=e275]: 13 Oct
                          - generic [ref=e277]: 15 Oct
                          - generic [ref=e279]: 20 Oct
                        - generic [ref=e281]:
                          - generic [ref=e283]: 0h
                          - generic [ref=e285]: 3h
                          - generic [ref=e287]: 6h
                          - generic [ref=e289]: 9h
                          - generic [ref=e291]: 12h
                        - generic [ref=e293]: Target 12h 0m 0s
                - article [ref=e418]:
                  - heading "Calls per day" [level=3] [ref=e419]
                  - paragraph [ref=e420]: Answered, and not answered (voicemail, no answer, busy).
                  - img "Calls made per working day, answered and not answered" [ref=e421]:
                    - generic [ref=e423]:
                      - list [ref=e425]:
                        - listitem [ref=e426]:
                          - img "Answered legend icon" [ref=e427]
                          - text: Answered
                        - listitem [ref=e429]:
                          - img "Not answered legend icon" [ref=e430]
                          - text: Not answered
                      - application [ref=e432]:
                        - generic [ref=e436]:
                          - generic [ref=e438]: 1 Oct
                          - generic [ref=e440]: 5 Oct
                          - generic [ref=e442]: 7 Oct
                          - generic [ref=e444]: 9 Oct
                          - generic [ref=e446]: 13 Oct
                          - generic [ref=e448]: 15 Oct
                          - generic [ref=e450]: 20 Oct
                        - generic [ref=e452]:
                          - generic [ref=e454]: "0"
                          - generic [ref=e456]: "20"
                          - generic [ref=e458]: "40"
                          - generic [ref=e460]: "60"
                          - generic [ref=e462]: "80"
            - region "The team" [ref=e525]:
              - generic [ref=e526]:
                - generic [ref=e527]:
                  - paragraph [ref=e528]: Ranked by talk time this month
                  - heading "The team" [level=2] [ref=e529]
                - button "Weekly scorecards" [ref=e530] [cursor=pointer]
              - table [ref=e533]:
                - rowgroup [ref=e534]:
                  - row "Specialist Today Calls Answer rate Talk time Resolved Call quality Their open cases" [ref=e535]:
                    - columnheader "Specialist" [ref=e536]
                    - columnheader "Today" [ref=e537]
                    - columnheader "Calls" [ref=e538]
                    - columnheader "Answer rate" [ref=e539]
                    - columnheader "Talk time" [ref=e540]
                    - columnheader "Resolved" [ref=e541]
                    - columnheader "Call quality" [ref=e542]
                    - columnheader "Their open cases" [ref=e543]
                - rowgroup [ref=e544]:
                  - row "1 Alice Brown 2h 34m 7s of 3h 0m 0s 336 188 answered 56% 38h 30m 0s 30 9 excellent · 14 good · 1 bad 9 4 past their date" [ref=e545]:
                    - cell "1 Alice Brown" [ref=e546]:
                      - button "1 Alice Brown" [ref=e547] [cursor=pointer]:
                        - generic [ref=e548]: "1"
                        - text: Alice Brown
                    - cell "2h 34m 7s of 3h 0m 0s" [ref=e549]:
                      - text: 2h 34m 7s
                      - generic [ref=e550]: of 3h 0m 0s
                    - cell "336 188 answered" [ref=e551]:
                      - text: "336"
                      - generic [ref=e552]: 188 answered
                    - cell "56%" [ref=e553]
                    - cell "38h 30m 0s" [ref=e554]
                    - cell "30" [ref=e555]
                    - cell "9 excellent · 14 good · 1 bad" [ref=e556]:
                      - generic "9 excellent, 14 good, 1 bad" [ref=e557]:
                        - generic [ref=e562]:
                          - text: 9 excellent · 14 good ·
                          - generic [ref=e563]: 1 bad
                    - cell "9 4 past their date" [ref=e564]:
                      - text: "9"
                      - generic [ref=e565]: 4 past their date
                  - row "2 Tina Shah 1h 52m 30s of 3h 0m 0s 255 143 answered 56% 28h 52m 30s 23 4 excellent · 12 good · 3 bad 12 0 past their date" [ref=e566]:
                    - cell "2 Tina Shah" [ref=e567]:
                      - button "2 Tina Shah" [ref=e568] [cursor=pointer]:
                        - generic [ref=e569]: "2"
                        - text: Tina Shah
                    - cell "1h 52m 30s of 3h 0m 0s" [ref=e570]:
                      - text: 1h 52m 30s
                      - generic [ref=e571]: of 3h 0m 0s
                    - cell "255 143 answered" [ref=e572]:
                      - text: "255"
                      - generic [ref=e573]: 143 answered
                    - cell "56%" [ref=e574]
                    - cell "28h 52m 30s" [ref=e575]
                    - cell "23" [ref=e576]
                    - cell "4 excellent · 12 good · 3 bad" [ref=e577]:
                      - generic "4 excellent, 12 good, 3 bad" [ref=e578]:
                        - generic [ref=e583]:
                          - text: 4 excellent · 12 good ·
                          - generic [ref=e584]: 3 bad
                    - cell "12 0 past their date" [ref=e585]:
                      - text: "12"
                      - generic [ref=e586]: 0 past their date
                  - row "3 Omar Patel 1h 15m 0s of 3h 0m 0s 171 95 answered 56% 19h 15m 0s 15 2 excellent · 6 good · 0 bad 9 0 past their date" [ref=e587]:
                    - cell "3 Omar Patel" [ref=e588]:
                      - button "3 Omar Patel" [ref=e589] [cursor=pointer]:
                        - generic [ref=e590]: "3"
                        - text: Omar Patel
                    - cell "1h 15m 0s of 3h 0m 0s" [ref=e591]:
                      - text: 1h 15m 0s
                      - generic [ref=e592]: of 3h 0m 0s
                    - cell "171 95 answered" [ref=e593]:
                      - text: "171"
                      - generic [ref=e594]: 95 answered
                    - cell "56%" [ref=e595]
                    - cell "19h 15m 0s" [ref=e596]
                    - cell "15" [ref=e597]
                    - cell "2 excellent · 6 good · 0 bad" [ref=e598]:
                      - generic "2 excellent, 6 good, 0 bad" [ref=e599]:
                        - generic [ref=e603]:
                          - text: 2 excellent · 6 good ·
                          - generic [ref=e604]: 0 bad
                    - cell "9 0 past their date" [ref=e605]:
                      - text: "9"
                      - generic [ref=e606]: 0 past their date
                  - row "4 Grace Lee 0h 45m 0s of 3h 0m 0s 98 53 answered 54% 11h 33m 0s 9 No rated calls 11 0 past their date" [ref=e607]:
                    - cell "4 Grace Lee" [ref=e608]:
                      - button "4 Grace Lee" [ref=e609] [cursor=pointer]:
                        - generic [ref=e610]: "4"
                        - text: Grace Lee
                    - cell "0h 45m 0s of 3h 0m 0s" [ref=e611]:
                      - text: 0h 45m 0s
                      - generic [ref=e612]: of 3h 0m 0s
                    - cell "98 53 answered" [ref=e613]:
                      - text: "98"
                      - generic [ref=e614]: 53 answered
                    - cell "54%" [ref=e615]
                    - cell "11h 33m 0s" [ref=e616]
                    - cell "9" [ref=e617]
                    - cell "No rated calls" [ref=e618]
                    - cell "11 0 past their date" [ref=e619]:
                      - text: "11"
                      - generic [ref=e620]: 0 past their date
  - generic [ref=e621]: "0"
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