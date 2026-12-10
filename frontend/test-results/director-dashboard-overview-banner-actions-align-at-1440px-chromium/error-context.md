# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: director-dashboard.spec.ts >> overview banner actions align at 1440px
- Location: tests\ui\director-dashboard.spec.ts:188:3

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
        - generic [ref=e65]:
          - paragraph [ref=e66]: Calling desk
          - button "Today" [ref=e67] [cursor=pointer]:
            - img [ref=e68]
            - generic [ref=e70]: Today
          - button "My lists (13)" [ref=e71] [cursor=pointer]:
            - img [ref=e72]
            - generic [ref=e74]: My lists (13)
          - button "Missed calls" [ref=e75] [cursor=pointer]:
            - img [ref=e76]
            - generic [ref=e78]: Missed calls
          - button "My calls" [ref=e79] [cursor=pointer]:
            - img [ref=e80]
            - generic [ref=e82]: My calls
          - button "How I’m doing" [ref=e83] [cursor=pointer]:
            - img [ref=e84]
            - generic [ref=e86]: How I’m doing
          - button "Booking links" [ref=e87] [cursor=pointer]:
            - img [ref=e88]
            - generic [ref=e90]: Booking links
        - generic [ref=e91]:
          - paragraph [ref=e92]: Setup
          - button "Zoom Phone" [ref=e93] [cursor=pointer]:
            - img [ref=e94]
            - generic [ref=e96]: Zoom Phone
          - button "Learner allocation" [ref=e97] [cursor=pointer]:
            - img [ref=e98]
            - generic [ref=e100]: Learner allocation
          - button "Event allocation" [ref=e101] [cursor=pointer]:
            - img [ref=e102]
            - generic [ref=e104]: Event allocation
          - button "Coach booking links" [ref=e105] [cursor=pointer]:
            - img [ref=e106]
            - generic [ref=e108]: Coach booking links
          - button "Settings" [ref=e109] [cursor=pointer]:
            - img [ref=e110]
            - generic [ref=e112]: Settings
      - generic [ref=e113]:
        - text: Signed in as
        - strong [ref=e114]: director@example.org
    - generic [ref=e115]:
      - banner [ref=e116]:
        - link "Back to Communication Centre Leave this dashboard" [ref=e117] [cursor=pointer]:
          - /url: /dashboard
          - img [ref=e118]
          - generic [ref=e120]:
            - text: Back to Communication Centre
            - generic [ref=e121]: Leave this dashboard
        - generic [ref=e122]:
          - generic "Europe/London — adjusts automatically for British Summer Time" [ref=e123]: "All times: London"
          - generic [ref=e124]: director@example.org
          - button "Sign out" [ref=e125] [cursor=pointer]:
            - img [ref=e126]
            - generic [ref=e128]: Sign out
      - main [ref=e129]:
        - generic [ref=e132]:
          - status [ref=e133]
          - generic [ref=e135]:
            - region "Overview" [ref=e136]:
              - generic [ref=e137]:
                - paragraph [ref=e138]: Kent Business College · Engagement · Director
                - heading "Overview" [level=1] [ref=e139]
                - paragraph [ref=e140]: 20 Oct 2026 · Director
                - paragraph [ref=e141]: See your team’s live call activity, the actions that need attention, and performance across calls and events.
              - generic [ref=e142]:
                - button "+ Request a call" [ref=e143] [cursor=pointer]
                - group [ref=e144]:
                  - generic "Needs you, 6 items" [ref=e145] [cursor=pointer]:
                    - img [ref=e146]
                    - generic [ref=e148]: "6"
                - button "Refresh" [ref=e149] [cursor=pointer]:
                  - img [ref=e150]
            - region "The board today" [ref=e155]:
              - generic [ref=e156]:
                - generic [ref=e157]:
                  - heading "The board today" [level=2] [ref=e158]
                  - paragraph [ref=e159]: 1 on a call now · live from Zoom
                - list "Key" [ref=e160]:
                  - listitem [ref=e161]: On a call
                  - listitem [ref=e163]: Ringing
                  - listitem [ref=e165]: Available
                  - listitem [ref=e167]: Away or offline
                  - listitem [ref=e169]: Learner calls
                  - listitem [ref=e171]: Event calls
              - list [ref=e173]:
                - listitem [ref=e174]:
                  - 'button "Alice Brown: open their page" [ref=e175] [cursor=pointer]':
                    - generic [ref=e177]:
                      - strong [ref=e178]: Alice Brown
                      - generic [ref=e179]: On a call · 4:08 · Ann Smith
                    - generic [ref=e180]:
                      - generic [ref=e181]: 20 calls
                      - generic [ref=e182]: 11 answered
                    - 'meter "Alice Brown: talk time today" [ref=e183]'
                    - generic [ref=e184]:
                      - generic [ref=e185]: 2h 34m 8s
                      - generic [ref=e186]: of 3h 0m 0s
                - listitem [ref=e187]:
                  - 'button "Tina Shah: open their page" [ref=e188] [cursor=pointer]':
                    - generic [ref=e190]:
                      - strong [ref=e191]: Tina Shah
                      - generic [ref=e192]: Being rung · Ben Ray (line manager)
                    - generic [ref=e193]:
                      - generic [ref=e194]: 15 calls
                      - generic [ref=e195]: 8 answered
                    - 'meter "Tina Shah: talk time today" [ref=e196]'
                    - generic [ref=e197]:
                      - generic [ref=e198]: 1h 52m 30s
                      - generic [ref=e199]: of 3h 0m 0s
                - listitem [ref=e200]:
                  - 'button "Omar Patel: open their page" [ref=e201] [cursor=pointer]':
                    - generic [ref=e203]:
                      - strong [ref=e204]: Omar Patel
                      - generic [ref=e205]: Available
                    - generic [ref=e206]:
                      - generic [ref=e207]: 10 calls
                      - generic [ref=e208]: 6 answered
                    - 'meter "Omar Patel: talk time today" [ref=e209]'
                    - generic [ref=e210]:
                      - generic [ref=e211]: 1h 15m 0s
                      - generic [ref=e212]: of 3h 0m 0s
                - listitem [ref=e213]:
                  - 'button "Grace Lee: open their page" [ref=e214] [cursor=pointer]':
                    - generic [ref=e216]:
                      - strong [ref=e217]: Grace Lee
                      - generic [ref=e218]: Away
                    - generic [ref=e219]:
                      - generic [ref=e220]: 6 calls
                      - generic [ref=e221]: 3 answered
                    - 'meter "Grace Lee: talk time today" [ref=e222]'
                    - generic [ref=e223]:
                      - generic [ref=e224]: 0h 45m 0s
                      - generic [ref=e225]: of 3h 0m 0s
            - region "October 2026" [ref=e226]:
              - generic [ref=e227]:
                - generic [ref=e228]:
                  - paragraph [ref=e229]: The month in calls so far
                  - heading "October 2026" [level=2] [ref=e230]
                - generic [ref=e231]:
                  - generic [ref=e232]: Month
                  - 'button "Month: October 2026" [ref=e233] [cursor=pointer]':
                    - text: October 2026
                    - img [ref=e234]
              - generic [ref=e237]:
                - generic [ref=e238]:
                  - generic [ref=e239]: Calls made
                  - strong [ref=e240]: "860"
                  - generic [ref=e241]: 479 answered
                - generic [ref=e242]:
                  - generic [ref=e243]: Answer rate
                  - strong [ref=e244]: 56%
                  - generic [ref=e245]: Answered of calls made
                - generic [ref=e246]:
                  - generic [ref=e247]: Talk time
                  - strong [ref=e248]: 98h 10m 30s
                  - generic [ref=e249]: Confirmed by Zoom
                - generic [ref=e250]:
                  - generic [ref=e251]: Learners reached
                  - strong [ref=e252]: "153"
                  - generic [ref=e253]: Added up per specialist
                - generic [ref=e254]:
                  - generic [ref=e255]: Cases resolved
                  - strong [ref=e256]: "77"
                  - generic [ref=e257]: 9 by AI review · 14 by evidence
                - generic [ref=e258]:
                  - generic [ref=e259]: Cases gone late
                  - strong [ref=e260]: "2"
                  - generic [ref=e261]: Passed their call date this month
              - generic [ref=e262]:
                - article [ref=e263]:
                  - heading "Talk time per day" [level=3] [ref=e264]
                  - paragraph [ref=e265]: Each colour is a specialist; the gold line is the team’s daily target.
                  - img "Talk time per working day against a daily target of 12h 0m 0s" [ref=e266]:
                    - generic [ref=e268]:
                      - list [ref=e270]:
                        - listitem [ref=e271]:
                          - img "Alice Brown legend icon" [ref=e272]
                          - text: Alice Brown
                        - listitem [ref=e274]:
                          - img "Tina Shah legend icon" [ref=e275]
                          - text: Tina Shah
                        - listitem [ref=e277]:
                          - img "Omar Patel legend icon" [ref=e278]
                          - text: Omar Patel
                        - listitem [ref=e280]:
                          - img "Grace Lee legend icon" [ref=e281]
                          - text: Grace Lee
                      - application [ref=e283]:
                        - generic [ref=e287]:
                          - generic [ref=e289]: 1 Oct
                          - generic [ref=e291]: 5 Oct
                          - generic [ref=e293]: 7 Oct
                          - generic [ref=e295]: 9 Oct
                          - generic [ref=e297]: 13 Oct
                          - generic [ref=e299]: 15 Oct
                          - generic [ref=e301]: 20 Oct
                        - generic [ref=e303]:
                          - generic [ref=e305]: 0h
                          - generic [ref=e307]: 3h
                          - generic [ref=e309]: 6h
                          - generic [ref=e311]: 9h
                          - generic [ref=e313]: 12h
                        - generic [ref=e315]: Target 12h 0m 0s
                - article [ref=e440]:
                  - heading "Calls per day" [level=3] [ref=e441]
                  - paragraph [ref=e442]: Answered, and not answered (voicemail, no answer, busy).
                  - img "Calls made per working day, answered and not answered" [ref=e443]:
                    - generic [ref=e445]:
                      - list [ref=e447]:
                        - listitem [ref=e448]:
                          - img "Answered legend icon" [ref=e449]
                          - text: Answered
                        - listitem [ref=e451]:
                          - img "Not answered legend icon" [ref=e452]
                          - text: Not answered
                      - application [ref=e454]:
                        - generic [ref=e458]:
                          - generic [ref=e460]: 1 Oct
                          - generic [ref=e462]: 5 Oct
                          - generic [ref=e464]: 7 Oct
                          - generic [ref=e466]: 9 Oct
                          - generic [ref=e468]: 13 Oct
                          - generic [ref=e470]: 15 Oct
                          - generic [ref=e472]: 20 Oct
                        - generic [ref=e474]:
                          - generic [ref=e476]: "0"
                          - generic [ref=e478]: "20"
                          - generic [ref=e480]: "40"
                          - generic [ref=e482]: "60"
                          - generic [ref=e484]: "80"
            - region "The team" [ref=e547]:
              - generic [ref=e548]:
                - generic [ref=e549]:
                  - paragraph [ref=e550]: Ranked by talk time this month
                  - heading "The team" [level=2] [ref=e551]
                - button "Weekly scorecards" [ref=e552] [cursor=pointer]
              - table [ref=e555]:
                - rowgroup [ref=e556]:
                  - row "Specialist Today Calls Answer rate Talk time Resolved Call quality Their open cases" [ref=e557]:
                    - columnheader "Specialist" [ref=e558]
                    - columnheader "Today" [ref=e559]
                    - columnheader "Calls" [ref=e560]
                    - columnheader "Answer rate" [ref=e561]
                    - columnheader "Talk time" [ref=e562]
                    - columnheader "Resolved" [ref=e563]
                    - columnheader "Call quality" [ref=e564]
                    - columnheader "Their open cases" [ref=e565]
                - rowgroup [ref=e566]:
                  - row "1 Alice Brown 2h 34m 8s of 3h 0m 0s 336 188 answered 56% 38h 30m 0s 30 9 excellent · 14 good · 1 bad 9 4 past their date" [ref=e567]:
                    - cell "1 Alice Brown" [ref=e568]:
                      - button "1 Alice Brown" [ref=e569] [cursor=pointer]:
                        - generic [ref=e570]: "1"
                        - text: Alice Brown
                    - cell "2h 34m 8s of 3h 0m 0s" [ref=e571]:
                      - text: 2h 34m 8s
                      - generic [ref=e572]: of 3h 0m 0s
                    - cell "336 188 answered" [ref=e573]:
                      - text: "336"
                      - generic [ref=e574]: 188 answered
                    - cell "56%" [ref=e575]
                    - cell "38h 30m 0s" [ref=e576]
                    - cell "30" [ref=e577]
                    - cell "9 excellent · 14 good · 1 bad" [ref=e578]:
                      - generic "9 excellent, 14 good, 1 bad" [ref=e579]:
                        - generic [ref=e584]:
                          - text: 9 excellent · 14 good ·
                          - generic [ref=e585]: 1 bad
                    - cell "9 4 past their date" [ref=e586]:
                      - text: "9"
                      - generic [ref=e587]: 4 past their date
                  - row "2 Tina Shah 1h 52m 30s of 3h 0m 0s 255 143 answered 56% 28h 52m 30s 23 4 excellent · 12 good · 3 bad 12 0 past their date" [ref=e588]:
                    - cell "2 Tina Shah" [ref=e589]:
                      - button "2 Tina Shah" [ref=e590] [cursor=pointer]:
                        - generic [ref=e591]: "2"
                        - text: Tina Shah
                    - cell "1h 52m 30s of 3h 0m 0s" [ref=e592]:
                      - text: 1h 52m 30s
                      - generic [ref=e593]: of 3h 0m 0s
                    - cell "255 143 answered" [ref=e594]:
                      - text: "255"
                      - generic [ref=e595]: 143 answered
                    - cell "56%" [ref=e596]
                    - cell "28h 52m 30s" [ref=e597]
                    - cell "23" [ref=e598]
                    - cell "4 excellent · 12 good · 3 bad" [ref=e599]:
                      - generic "4 excellent, 12 good, 3 bad" [ref=e600]:
                        - generic [ref=e605]:
                          - text: 4 excellent · 12 good ·
                          - generic [ref=e606]: 3 bad
                    - cell "12 0 past their date" [ref=e607]:
                      - text: "12"
                      - generic [ref=e608]: 0 past their date
                  - row "3 Omar Patel 1h 15m 0s of 3h 0m 0s 171 95 answered 56% 19h 15m 0s 15 2 excellent · 6 good · 0 bad 9 0 past their date" [ref=e609]:
                    - cell "3 Omar Patel" [ref=e610]:
                      - button "3 Omar Patel" [ref=e611] [cursor=pointer]:
                        - generic [ref=e612]: "3"
                        - text: Omar Patel
                    - cell "1h 15m 0s of 3h 0m 0s" [ref=e613]:
                      - text: 1h 15m 0s
                      - generic [ref=e614]: of 3h 0m 0s
                    - cell "171 95 answered" [ref=e615]:
                      - text: "171"
                      - generic [ref=e616]: 95 answered
                    - cell "56%" [ref=e617]
                    - cell "19h 15m 0s" [ref=e618]
                    - cell "15" [ref=e619]
                    - cell "2 excellent · 6 good · 0 bad" [ref=e620]:
                      - generic "2 excellent, 6 good, 0 bad" [ref=e621]:
                        - generic [ref=e625]:
                          - text: 2 excellent · 6 good ·
                          - generic [ref=e626]: 0 bad
                    - cell "9 0 past their date" [ref=e627]:
                      - text: "9"
                      - generic [ref=e628]: 0 past their date
                  - row "4 Grace Lee 0h 45m 0s of 3h 0m 0s 98 53 answered 54% 11h 33m 0s 9 No rated calls 11 0 past their date" [ref=e629]:
                    - cell "4 Grace Lee" [ref=e630]:
                      - button "4 Grace Lee" [ref=e631] [cursor=pointer]:
                        - generic [ref=e632]: "4"
                        - text: Grace Lee
                    - cell "0h 45m 0s of 3h 0m 0s" [ref=e633]:
                      - text: 0h 45m 0s
                      - generic [ref=e634]: of 3h 0m 0s
                    - cell "98 53 answered" [ref=e635]:
                      - text: "98"
                      - generic [ref=e636]: 53 answered
                    - cell "54%" [ref=e637]
                    - cell "11h 33m 0s" [ref=e638]
                    - cell "9" [ref=e639]
                    - cell "No rated calls" [ref=e640]
                    - cell "11 0 past their date" [ref=e641]:
                      - text: "11"
                      - generic [ref=e642]: 0 past their date
  - generic [ref=e643]: "0"
```

# Test source

```ts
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
  123 |   // Director and calling desk navigation stay together in the same sidebar.
  124 |   const nav = page.getByRole('navigation').first();
  125 |   for (const name of ['Overview', 'Scorecards', 'Calls', 'Today', 'My calls', 'Zoom Phone', 'Learner allocation', 'Settings']) {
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
  172 | test('the director can move between the calling desk and overview without switching navigation', async ({ page }) => {
  173 |   await page.setViewportSize({ width: 1440, height: 1000 });
  174 |   await open(page);
  175 |   const nav = page.getByRole('navigation').first();
  176 |   await nav.getByRole('button', { name: 'Today', exact: true }).click();
  177 |   await expect(page.getByRole('heading', { name: 'Today', level: 1 })).toBeVisible();
  178 |   await expect(nav.getByRole('button', { name: 'Today', exact: true })).toHaveAttribute('aria-current', 'page');
  179 |   await expect(nav.getByRole('button', { name: 'Overview', exact: true })).toBeVisible();
  180 |   await nav.getByRole('button', { name: 'My calls', exact: true }).click();
  181 |   await expect(page.getByRole('heading', { name: 'My calls', level: 1 })).toBeVisible();
  182 |   await nav.getByRole('button', { name: 'Overview', exact: true }).click();
  183 |   await expect(page.getByRole('heading', { name: 'Overview', level: 1 })).toBeVisible();
  184 |   await expect(nav.getByRole('button', { name: 'Today', exact: true })).toBeVisible();
  185 | });
  186 | 
  187 | for (const width of [1440, 390]) {
  188 |   test(`overview banner actions align at ${width}px`, async ({ page }) => {
  189 |     await page.setViewportSize({ width, height: 900 });
  190 |     await open(page);
  191 |     const request = await page.getByRole('button', { name: /Request a call/ }).boundingBox();
  192 |     const priorities = await page.getByLabel(/Needs you, \d+ items?/).boundingBox();
  193 |     const refresh = await page.getByRole('button', { name: 'Refresh', exact: true }).boundingBox();
  194 |     expect(request && priorities && refresh).toBeTruthy();
  195 |     expect(Math.abs((request!.y + request!.height / 2) - (priorities!.y + priorities!.height / 2))).toBeLessThan(2);
  196 |     expect(Math.abs((refresh!.y + refresh!.height / 2) - (priorities!.y + priorities!.height / 2))).toBeLessThan(2);
  197 |     expect(request!.height).toBeLessThan(55);
  198 |     const requestButton = page.getByRole('button', { name: /Request a call/ });
  199 |     await requestButton.hover();
  200 |     await expect.poll(() => requestButton.evaluate(element => {
  201 |       const wave = getComputedStyle(element, '::after');
  202 |       return Math.round(parseFloat(wave.top) / element.clientHeight * 100);
> 203 |     })).toBe(-175);
      |         ^ Error: expect(received).toBe(expected) // Object.is equality
  204 |     const prioritiesButton = page.getByLabel(/Needs you, \d+ items?/);
  205 |     await prioritiesButton.click();
  206 |     await expect(page.getByRole('region', { name: 'Needs you' })).toBeVisible();
  207 |     const opened = await prioritiesButton.boundingBox();
  208 |     expect(Math.abs(opened!.y - priorities!.y)).toBeLessThan(1);
  209 |     await expect(prioritiesButton).toHaveCSS('outline-style', 'none');
  210 |   });
  211 | }
  212 | 
  213 | test('month picker limits future months and selects an earlier month', async ({ page }) => {
  214 |   const { asked } = await open(page);
  215 |   const trigger = page.getByRole('button', { name: 'Month: October 2026' });
  216 |   await trigger.click();
  217 |   const picker = page.getByRole('group', { name: 'Choose month' });
  218 |   await expect(picker.getByRole('button', { name: 'Nov' })).toBeDisabled();
  219 |   await expect(picker.getByRole('button', { name: 'Oct' })).toHaveAttribute('aria-pressed', 'true');
  220 |   await picker.getByRole('button', { name: 'Previous year' }).click();
  221 |   await expect(picker.getByText('2025')).toBeVisible();
  222 |   await picker.getByRole('button', { name: 'Dec' }).click();
  223 |   await expect(picker).toBeHidden();
  224 |   await expect.poll(() => asked.some(url => url.pathname === '/api/callcentre/overview/' && url.searchParams.get('month') === '2025-12')).toBe(true);
  225 |   await trigger.click();
  226 |   await page.keyboard.press('Escape');
  227 |   await expect(picker).toBeHidden();
  228 |   await expect(trigger).toBeFocused();
  229 | });
  230 | 
```