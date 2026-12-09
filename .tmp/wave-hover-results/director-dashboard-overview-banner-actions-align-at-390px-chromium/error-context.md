# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: director-dashboard.spec.ts >> overview banner actions align at 390px
- Location: tests\ui\director-dashboard.spec.ts:172:3

# Error details

```
Error: expect(received).toBe(expected) // Object.is equality

Expected: -175
Received: -166

Call Log:
- Timeout 10000ms exceeded while waiting on the predicate
```

# Page snapshot

```yaml
- generic [active] [ref=e1]:
  - generic [ref=e5]:
    - complementary "Engagement Centre navigation" [ref=e6]:
      - generic [ref=e7]:
        - generic [ref=e8]: KBC
        - generic [ref=e9]:
          - strong [ref=e10]: Engagement Centre
          - generic [ref=e11]: Kent Business College
        - button "Close navigation" [ref=e12] [cursor=pointer]:
          - img [ref=e13]
      - navigation [ref=e15]:
        - generic [ref=e16]:
          - paragraph [ref=e17]: Monitor
          - button "Overview" [ref=e18] [cursor=pointer]:
            - img [ref=e19]
            - generic [ref=e21]: Overview
          - button "Coaches" [ref=e22] [cursor=pointer]:
            - img [ref=e23]
            - generic [ref=e25]: Coaches
          - button "Scorecards" [ref=e26] [cursor=pointer]:
            - img [ref=e27]
            - generic [ref=e29]: Scorecards
          - button "Satisfaction" [ref=e30] [cursor=pointer]:
            - img [ref=e31]
            - generic [ref=e33]: Satisfaction
          - button "Review meetings" [ref=e34] [cursor=pointer]:
            - img [ref=e35]
            - generic [ref=e37]: Review meetings
          - button "Review outcomes" [ref=e38] [cursor=pointer]:
            - img [ref=e39]
            - generic [ref=e41]: Review outcomes
          - button "Emails" [ref=e42] [cursor=pointer]:
            - img [ref=e43]
            - generic [ref=e45]: Emails
        - generic [ref=e46]:
          - paragraph [ref=e47]: Calls
          - button "Calls" [ref=e48] [cursor=pointer]:
            - img [ref=e49]
            - generic [ref=e51]: Calls
          - button "Missed calls & voicemails" [ref=e52] [cursor=pointer]:
            - img [ref=e53]
            - generic [ref=e55]: Missed calls & voicemails
          - button "Attendance edits" [ref=e56] [cursor=pointer]:
            - img [ref=e57]
            - generic [ref=e59]: Attendance edits
          - button "Task delegation" [ref=e60] [cursor=pointer]:
            - img [ref=e61]
            - generic [ref=e63]: Task delegation
          - button "Calling desk" [ref=e64] [cursor=pointer]:
            - img [ref=e65]
            - generic [ref=e67]: Calling desk
        - generic [ref=e68]:
          - paragraph [ref=e69]: Setup
          - button "Zoom Phone" [ref=e70] [cursor=pointer]:
            - img [ref=e71]
            - generic [ref=e73]: Zoom Phone
          - button "Learner allocation" [ref=e74] [cursor=pointer]:
            - img [ref=e75]
            - generic [ref=e77]: Learner allocation
          - button "Event allocation" [ref=e78] [cursor=pointer]:
            - img [ref=e79]
            - generic [ref=e81]: Event allocation
          - button "Coach booking links" [ref=e82] [cursor=pointer]:
            - img [ref=e83]
            - generic [ref=e85]: Coach booking links
          - button "Settings" [ref=e86] [cursor=pointer]:
            - img [ref=e87]
            - generic [ref=e89]: Settings
      - generic [ref=e90]:
        - text: Signed in as
        - strong [ref=e91]: director@example.org
    - generic [ref=e92]:
      - banner [ref=e93]:
        - button "Open navigation" [ref=e94] [cursor=pointer]:
          - img [ref=e95]
        - link "Back to dashboard" [ref=e97] [cursor=pointer]:
          - /url: /dashboard
          - img [ref=e98]
          - generic [ref=e100]: Back to dashboard
        - button "Sign out" [ref=e102] [cursor=pointer]:
          - img [ref=e103]
      - main [ref=e105]:
        - generic [ref=e108]:
          - status [ref=e109]
          - generic [ref=e111]:
            - region "Overview" [ref=e112]:
              - generic [ref=e113]:
                - paragraph [ref=e114]: Kent Business College · Engagement · Director
                - heading "Overview" [level=1] [ref=e115]
                - paragraph [ref=e116]: 20 Oct 2026 · Director
                - paragraph [ref=e117]: See your team’s live call activity, the actions that need attention, and performance across calls and events.
              - generic [ref=e118]:
                - button "+ Request a call" [ref=e119] [cursor=pointer]
                - group [ref=e120]:
                  - generic "Needs you, 6 items" [ref=e121] [cursor=pointer]:
                    - img [ref=e122]
                    - generic [ref=e124]: "6"
                - button "Refresh" [ref=e125] [cursor=pointer]:
                  - img [ref=e126]
            - region "The board today" [ref=e131]:
              - generic [ref=e132]:
                - generic [ref=e133]:
                  - heading "The board today" [level=2] [ref=e134]
                  - paragraph [ref=e135]: 1 on a call now · live from Zoom
                - list "Key" [ref=e136]:
                  - listitem [ref=e137]: On a call
                  - listitem [ref=e139]: Ringing
                  - listitem [ref=e141]: Available
                  - listitem [ref=e143]: Away or offline
                  - listitem [ref=e145]: Learner calls
                  - listitem [ref=e147]: Event calls
              - list [ref=e149]:
                - listitem [ref=e150]:
                  - 'button "Alice Brown: open their page" [ref=e151] [cursor=pointer]':
                    - generic [ref=e153]:
                      - strong [ref=e154]: Alice Brown
                      - generic [ref=e155]: On a call · 4:09 · Ann Smith
                    - generic [ref=e156]:
                      - generic [ref=e157]: "20"
                      - text: calls
                      - generic [ref=e158]: 11 answered
                    - 'meter "Alice Brown: talk time today" [ref=e159]'
                    - generic [ref=e160]:
                      - generic [ref=e161]: 2h 34m 9s
                      - generic [ref=e162]: of 3h 0m 0s
                - listitem [ref=e163]:
                  - 'button "Tina Shah: open their page" [ref=e164] [cursor=pointer]':
                    - generic [ref=e166]:
                      - strong [ref=e167]: Tina Shah
                      - generic [ref=e168]: Being rung · Ben Ray (line manager)
                    - generic [ref=e169]:
                      - generic [ref=e170]: "15"
                      - text: calls
                      - generic [ref=e171]: 8 answered
                    - 'meter "Tina Shah: talk time today" [ref=e172]'
                    - generic [ref=e173]:
                      - generic [ref=e174]: 1h 52m 30s
                      - generic [ref=e175]: of 3h 0m 0s
                - listitem [ref=e176]:
                  - 'button "Omar Patel: open their page" [ref=e177] [cursor=pointer]':
                    - generic [ref=e179]:
                      - strong [ref=e180]: Omar Patel
                      - generic [ref=e181]: Available
                    - generic [ref=e182]:
                      - generic [ref=e183]: "10"
                      - text: calls
                      - generic [ref=e184]: 6 answered
                    - 'meter "Omar Patel: talk time today" [ref=e185]'
                    - generic [ref=e186]:
                      - generic [ref=e187]: 1h 15m 0s
                      - generic [ref=e188]: of 3h 0m 0s
                - listitem [ref=e189]:
                  - 'button "Grace Lee: open their page" [ref=e190] [cursor=pointer]':
                    - generic [ref=e192]:
                      - strong [ref=e193]: Grace Lee
                      - generic [ref=e194]: Away
                    - generic [ref=e195]:
                      - generic [ref=e196]: "6"
                      - text: calls
                      - generic [ref=e197]: 3 answered
                    - 'meter "Grace Lee: talk time today" [ref=e198]'
                    - generic [ref=e199]:
                      - generic [ref=e200]: 0h 45m 0s
                      - generic [ref=e201]: of 3h 0m 0s
            - region "October 2026" [ref=e202]:
              - generic [ref=e203]:
                - generic [ref=e204]:
                  - paragraph [ref=e205]: The month in calls so far
                  - heading "October 2026" [level=2] [ref=e206]
                - generic [ref=e207]:
                  - text: Month
                  - textbox "Month" [ref=e208] [cursor=pointer]: 2026-10
              - generic [ref=e209]:
                - generic [ref=e210]:
                  - generic [ref=e211]: Calls made
                  - strong [ref=e212]: "860"
                  - generic [ref=e213]: 479 answered
                - generic [ref=e214]:
                  - generic [ref=e215]: Answer rate
                  - strong [ref=e216]: 56%
                  - generic [ref=e217]: Answered of calls made
                - generic [ref=e218]:
                  - generic [ref=e219]: Talk time
                  - strong [ref=e220]: 98h 10m 30s
                  - generic [ref=e221]: Confirmed by Zoom
                - generic [ref=e222]:
                  - generic [ref=e223]: Learners reached
                  - strong [ref=e224]: "153"
                  - generic [ref=e225]: Added up per specialist
                - generic [ref=e226]:
                  - generic [ref=e227]: Cases resolved
                  - strong [ref=e228]: "77"
                  - generic [ref=e229]: 9 by AI review · 14 by evidence
                - generic [ref=e230]:
                  - generic [ref=e231]: Cases gone late
                  - strong [ref=e232]: "2"
                  - generic [ref=e233]: Passed their call date this month
              - generic [ref=e234]:
                - article [ref=e235]:
                  - heading "Talk time per day" [level=3] [ref=e236]
                  - paragraph [ref=e237]: Each colour is a specialist; the gold line is the team’s daily target.
                  - img "Talk time per working day against a daily target of 12h 0m 0s" [ref=e238]:
                    - generic [ref=e240]:
                      - list [ref=e242]:
                        - listitem [ref=e243]:
                          - img "Alice Brown legend icon" [ref=e244]
                          - text: Alice Brown
                        - listitem [ref=e246]:
                          - img "Tina Shah legend icon" [ref=e247]
                          - text: Tina Shah
                        - listitem [ref=e249]:
                          - img "Omar Patel legend icon" [ref=e250]
                          - text: Omar Patel
                        - listitem [ref=e252]:
                          - img "Grace Lee legend icon" [ref=e253]
                          - text: Grace Lee
                      - application [ref=e255]:
                        - generic [ref=e259]:
                          - generic [ref=e261]: 1 Oct
                          - generic [ref=e263]: 6 Oct
                          - generic [ref=e265]: 9 Oct
                          - generic [ref=e267]: 14 Oct
                          - generic [ref=e269]: 20 Oct
                        - generic [ref=e271]:
                          - generic [ref=e273]: 0h
                          - generic [ref=e275]: 3h
                          - generic [ref=e277]: 6h
                          - generic [ref=e279]: 9h
                          - generic [ref=e281]: 12h
                        - generic [ref=e283]: Target 12h 0m 0s
                - article [ref=e408]:
                  - heading "Calls per day" [level=3] [ref=e409]
                  - paragraph [ref=e410]: Answered, and not answered (voicemail, no answer, busy).
                  - img "Calls made per working day, answered and not answered" [ref=e411]:
                    - generic [ref=e413]:
                      - list [ref=e415]:
                        - listitem [ref=e416]:
                          - img "Answered legend icon" [ref=e417]
                          - text: Answered
                        - listitem [ref=e419]:
                          - img "Not answered legend icon" [ref=e420]
                          - text: Not answered
                      - application [ref=e422]:
                        - generic [ref=e426]:
                          - generic [ref=e428]: 1 Oct
                          - generic [ref=e430]: 6 Oct
                          - generic [ref=e432]: 9 Oct
                          - generic [ref=e434]: 14 Oct
                          - generic [ref=e436]: 20 Oct
                        - generic [ref=e438]:
                          - generic [ref=e440]: "0"
                          - generic [ref=e442]: "20"
                          - generic [ref=e444]: "40"
                          - generic [ref=e446]: "60"
                          - generic [ref=e448]: "80"
            - region "The team" [ref=e511]:
              - generic [ref=e512]:
                - generic [ref=e513]:
                  - paragraph [ref=e514]: Ranked by talk time this month
                  - heading "The team" [level=2] [ref=e515]
                - button "Weekly scorecards" [ref=e516] [cursor=pointer]
              - table [ref=e519]:
                - rowgroup [ref=e520]:
                  - row "Specialist Today Calls Answer rate Talk time Resolved Call quality Their open cases" [ref=e521]:
                    - columnheader "Specialist" [ref=e522]
                    - columnheader "Today" [ref=e523]
                    - columnheader "Calls" [ref=e524]
                    - columnheader "Answer rate" [ref=e525]
                    - columnheader "Talk time" [ref=e526]
                    - columnheader "Resolved" [ref=e527]
                    - columnheader "Call quality" [ref=e528]
                    - columnheader "Their open cases" [ref=e529]
                - rowgroup [ref=e530]:
                  - row "1 Alice Brown 2h 34m 9s of 3h 0m 0s 336 188 answered 56% 38h 30m 0s 30 9 excellent · 14 good · 1 bad 9 4 past their date" [ref=e531]:
                    - cell "1 Alice Brown" [ref=e532]:
                      - button "1 Alice Brown" [ref=e533] [cursor=pointer]:
                        - generic [ref=e534]: "1"
                        - text: Alice Brown
                    - cell "2h 34m 9s of 3h 0m 0s" [ref=e535]:
                      - text: 2h 34m 9s
                      - generic [ref=e536]: of 3h 0m 0s
                    - cell "336 188 answered" [ref=e537]:
                      - text: "336"
                      - generic [ref=e538]: 188 answered
                    - cell "56%" [ref=e539]
                    - cell "38h 30m 0s" [ref=e540]
                    - cell "30" [ref=e541]
                    - cell "9 excellent · 14 good · 1 bad" [ref=e542]:
                      - generic "9 excellent, 14 good, 1 bad" [ref=e543]:
                        - generic [ref=e548]:
                          - text: 9 excellent · 14 good ·
                          - generic [ref=e549]: 1 bad
                    - cell "9 4 past their date" [ref=e550]:
                      - text: "9"
                      - generic [ref=e551]: 4 past their date
                  - row "2 Tina Shah 1h 52m 30s of 3h 0m 0s 255 143 answered 56% 28h 52m 30s 23 4 excellent · 12 good · 3 bad 12 0 past their date" [ref=e552]:
                    - cell "2 Tina Shah" [ref=e553]:
                      - button "2 Tina Shah" [ref=e554] [cursor=pointer]:
                        - generic [ref=e555]: "2"
                        - text: Tina Shah
                    - cell "1h 52m 30s of 3h 0m 0s" [ref=e556]:
                      - text: 1h 52m 30s
                      - generic [ref=e557]: of 3h 0m 0s
                    - cell "255 143 answered" [ref=e558]:
                      - text: "255"
                      - generic [ref=e559]: 143 answered
                    - cell "56%" [ref=e560]
                    - cell "28h 52m 30s" [ref=e561]
                    - cell "23" [ref=e562]
                    - cell "4 excellent · 12 good · 3 bad" [ref=e563]:
                      - generic "4 excellent, 12 good, 3 bad" [ref=e564]:
                        - generic [ref=e569]:
                          - text: 4 excellent · 12 good ·
                          - generic [ref=e570]: 3 bad
                    - cell "12 0 past their date" [ref=e571]:
                      - text: "12"
                      - generic [ref=e572]: 0 past their date
                  - row "3 Omar Patel 1h 15m 0s of 3h 0m 0s 171 95 answered 56% 19h 15m 0s 15 2 excellent · 6 good · 0 bad 9 0 past their date" [ref=e573]:
                    - cell "3 Omar Patel" [ref=e574]:
                      - button "3 Omar Patel" [ref=e575] [cursor=pointer]:
                        - generic [ref=e576]: "3"
                        - text: Omar Patel
                    - cell "1h 15m 0s of 3h 0m 0s" [ref=e577]:
                      - text: 1h 15m 0s
                      - generic [ref=e578]: of 3h 0m 0s
                    - cell "171 95 answered" [ref=e579]:
                      - text: "171"
                      - generic [ref=e580]: 95 answered
                    - cell "56%" [ref=e581]
                    - cell "19h 15m 0s" [ref=e582]
                    - cell "15" [ref=e583]
                    - cell "2 excellent · 6 good · 0 bad" [ref=e584]:
                      - generic "2 excellent, 6 good, 0 bad" [ref=e585]:
                        - generic [ref=e589]:
                          - text: 2 excellent · 6 good ·
                          - generic [ref=e590]: 0 bad
                    - cell "9 0 past their date" [ref=e591]:
                      - text: "9"
                      - generic [ref=e592]: 0 past their date
                  - row "4 Grace Lee 0h 45m 0s of 3h 0m 0s 98 53 answered 54% 11h 33m 0s 9 No rated calls 11 0 past their date" [ref=e593]:
                    - cell "4 Grace Lee" [ref=e594]:
                      - button "4 Grace Lee" [ref=e595] [cursor=pointer]:
                        - generic [ref=e596]: "4"
                        - text: Grace Lee
                    - cell "0h 45m 0s of 3h 0m 0s" [ref=e597]:
                      - text: 0h 45m 0s
                      - generic [ref=e598]: of 3h 0m 0s
                    - cell "98 53 answered" [ref=e599]:
                      - text: "98"
                      - generic [ref=e600]: 53 answered
                    - cell "54%" [ref=e601]
                    - cell "11h 33m 0s" [ref=e602]
                    - cell "9" [ref=e603]
                    - cell "No rated calls" [ref=e604]
                    - cell "11 0 past their date" [ref=e605]:
                      - text: "11"
                      - generic [ref=e606]: 0 past their date
  - generic [ref=e607]: "0"
```

# Test source

```ts
  87  |         return json({ week: '2026-10-19', cards: AGENTS.map(agent => ({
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
  111 |   await expect(board.getByRole('meter', { name: 'Grace Lee: talk time today' })).toBeVisible();
  112 |   await page.getByLabel(/Needs you, \d+ items?/).click();
  113 |   const needs = page.getByRole('region', { name: 'Needs you' });
  114 |   await expect(needs.getByRole('button', { name: /3 learners waiting for a call back/ })).toBeVisible();
  115 |   await expect(needs.getByRole('button', { name: /1 Zoom changes that stop matching or recording/ })).toBeVisible();
  116 |   await expect(needs.getByRole('button', { name: /^5 learners in the shared queue/ })).toBeVisible();
  117 |   await expect(page.locator('.dd-figure').filter({ has: page.getByText('Calls made', { exact: true }) }).locator('strong')).toHaveText('860');
  118 |   await expect(page.getByRole('img', { name: /Talk time per working day/ }).locator('.recharts-bar-rectangle').first()).toBeVisible();
  119 |   await expect(page.getByRole('img', { name: /Calls made per working day/ })).toBeVisible();
  120 |   await page.screenshot({ path: test.info().outputPath('overview.png'), fullPage: true });
  121 | 
  122 |   // The sidebar: Monitor, Calls and cases, Setup; Zoom Phone stays.
  123 |   const nav = page.getByRole('navigation').first();
  124 |   for (const name of ['Overview', 'Scorecards', 'Calls', 'Calling desk', 'Zoom Phone', 'Learner allocation', 'Settings']) {
  125 |     await expect(nav.getByRole('button', { name, exact: true })).toBeVisible();
  126 |   }
  127 |   await expect(nav.getByRole('button', { name: 'Specialists', exact: true })).toHaveCount(0);
  128 |   await needs.getByRole('button', { name: /learners waiting for a call back/ }).click();
  129 |   await expect(page.getByRole('heading', { name: 'Missed calls & voicemails', level: 1 })).toBeVisible();
  130 | });
  131 | 
  132 | test('each specialist has a page: live line, lists today, month, graphs, caseload, quality, week and calls', async ({ page }) => {
  133 |   await page.setViewportSize({ width: 1440, height: 1000 });
  134 |   const { asked } = await open(page);
  135 |   await page.getByRole('region', { name: 'The team' }).getByRole('button', { name: /Tina Shah/ }).click();
  136 |   await expect(page.getByRole('heading', { name: 'Tina Shah', level: 2 })).toBeVisible();
  137 |   await expect(page.getByText('Ranked 2 of 4 by talk time this month')).toBeVisible();
  138 |   await expect(page.getByRole('region', { name: 'Now' })).toContainText('Being rung');
  139 |   await expect(page.getByRole('list', { name: "Tina's open cases by stage" })).toBeVisible();
  140 |   await expect(page.getByRole('button', { name: /Did not confirm the catch-up date/ })).toBeVisible();
  141 |   const week = page.getByRole('region', { name: 'Weekly scorecard' });
  142 |   await expect(week.getByRole('row')).toHaveCount(2);   // header + Tina only
  143 |   await expect(page.getByRole('region', { name: 'Tina’s lists' })).toBeVisible();
  144 |   await expect.poll(() => asked.some(url => url.pathname.endsWith('/call-log/') && url.searchParams.get('agent_id') === '2')).toBe(true);
  145 |   // Missed calls to call back have their own page; the specialist page no longer repeats them.
  146 |   expect(asked.some(url => url.pathname.endsWith('/inbound/') && url.searchParams.get('agent_id') === '2')).toBe(false);
  147 |   await page.screenshot({ path: test.info().outputPath('specialist.png'), fullPage: true });
  148 |   await page.getByRole('button', { name: 'Omar Patel' }).click();
  149 |   await expect(page.getByRole('heading', { name: 'Omar Patel', level: 2 })).toBeVisible();
  150 |   await page.getByRole('button', { name: '← Overview' }).click();
  151 |   await expect(page.getByRole('button', { name: /Grace Lee/ })).toBeVisible();
  152 |   await expect(page.getByRole('heading', { name: 'Overview', level: 1 })).toBeVisible();
  153 | });
  154 | 
  155 | test('the old Import & export and Connections links land on Settings, which now holds both', async ({ page }) => {
  156 |   await page.setViewportSize({ width: 1280, height: 900 });
  157 |   await open(page, '/dashboard/call-centre?view=connections');
  158 |   await expect(page.getByRole('heading', { name: 'Settings', level: 1 })).toBeVisible();
  159 |   await expect(page.getByRole('navigation').first().getByRole('button', { name: 'Settings', exact: true })).toHaveAttribute('aria-current', 'page');
  160 | });
  161 | 
  162 | test('the overview works on a phone', async ({ page }) => {
  163 |   await page.setViewportSize({ width: 390, height: 844 });
  164 |   await open(page);
  165 |   await expect(page.getByRole('region', { name: 'The board today' })).toBeVisible();
  166 |   const width = await page.evaluate(() => document.documentElement.scrollWidth);
  167 |   expect(width).toBeLessThanOrEqual(390);
  168 |   await page.screenshot({ path: test.info().outputPath('overview-phone.png'), fullPage: true });
  169 | });
  170 | 
  171 | for (const width of [1440, 390]) {
  172 |   test(`overview banner actions align at ${width}px`, async ({ page }) => {
  173 |     await page.setViewportSize({ width, height: 900 });
  174 |     await open(page);
  175 |     const request = await page.getByRole('button', { name: /Request a call/ }).boundingBox();
  176 |     const priorities = await page.getByLabel(/Needs you, \d+ items?/).boundingBox();
  177 |     const refresh = await page.getByRole('button', { name: 'Refresh', exact: true }).boundingBox();
  178 |     expect(request && priorities && refresh).toBeTruthy();
  179 |     expect(Math.abs((request!.y + request!.height / 2) - (priorities!.y + priorities!.height / 2))).toBeLessThan(2);
  180 |     expect(Math.abs((refresh!.y + refresh!.height / 2) - (priorities!.y + priorities!.height / 2))).toBeLessThan(2);
  181 |     expect(request!.height).toBeLessThan(55);
  182 |     const requestButton = page.getByRole('button', { name: /Request a call/ });
  183 |     await requestButton.hover();
  184 |     await expect.poll(() => requestButton.evaluate(element => {
  185 |       const wave = getComputedStyle(element, '::after');
  186 |       return Math.round(parseFloat(wave.top) / element.getBoundingClientRect().height * 100);
> 187 |     })).toBe(-175);
      |         ^ Error: expect(received).toBe(expected) // Object.is equality
  188 |     const prioritiesButton = page.getByLabel(/Needs you, \d+ items?/);
  189 |     await prioritiesButton.click();
  190 |     await expect(page.getByRole('region', { name: 'Needs you' })).toBeVisible();
  191 |     const opened = await prioritiesButton.boundingBox();
  192 |     expect(Math.abs(opened!.y - priorities!.y)).toBeLessThan(1);
  193 |     await expect(prioritiesButton).toHaveCSS('outline-style', 'none');
  194 |   });
  195 | }
  196 | 
```