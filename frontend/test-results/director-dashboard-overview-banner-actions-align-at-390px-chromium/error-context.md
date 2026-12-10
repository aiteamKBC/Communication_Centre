# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: director-dashboard.spec.ts >> overview banner actions align at 390px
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
        - generic [ref=e64]:
          - paragraph [ref=e65]: Calling desk
          - button "Today" [ref=e66] [cursor=pointer]:
            - img [ref=e67]
            - generic [ref=e69]: Today
          - button "My lists (13)" [ref=e70] [cursor=pointer]:
            - img [ref=e71]
            - generic [ref=e73]: My lists (13)
          - button "Missed calls" [ref=e74] [cursor=pointer]:
            - img [ref=e75]
            - generic [ref=e77]: Missed calls
          - button "My calls" [ref=e78] [cursor=pointer]:
            - img [ref=e79]
            - generic [ref=e81]: My calls
          - button "How I’m doing" [ref=e82] [cursor=pointer]:
            - img [ref=e83]
            - generic [ref=e85]: How I’m doing
          - button "Booking links" [ref=e86] [cursor=pointer]:
            - img [ref=e87]
            - generic [ref=e89]: Booking links
        - generic [ref=e90]:
          - paragraph [ref=e91]: Setup
          - button "Zoom Phone" [ref=e92] [cursor=pointer]:
            - img [ref=e93]
            - generic [ref=e95]: Zoom Phone
          - button "Learner allocation" [ref=e96] [cursor=pointer]:
            - img [ref=e97]
            - generic [ref=e99]: Learner allocation
          - button "Event allocation" [ref=e100] [cursor=pointer]:
            - img [ref=e101]
            - generic [ref=e103]: Event allocation
          - button "Coach booking links" [ref=e104] [cursor=pointer]:
            - img [ref=e105]
            - generic [ref=e107]: Coach booking links
          - button "Settings" [ref=e108] [cursor=pointer]:
            - img [ref=e109]
            - generic [ref=e111]: Settings
      - generic [ref=e112]:
        - text: Signed in as
        - strong [ref=e113]: director@example.org
    - generic [ref=e114]:
      - banner [ref=e115]:
        - button "Open navigation" [ref=e116] [cursor=pointer]:
          - img [ref=e117]
        - link "Back to Communication Centre Leave this dashboard" [ref=e119] [cursor=pointer]:
          - /url: /dashboard
          - img [ref=e120]
          - generic [ref=e122]:
            - text: Back to Communication Centre
            - generic [ref=e123]: Leave this dashboard
        - button "Sign out" [ref=e125] [cursor=pointer]:
          - img [ref=e126]
      - main [ref=e128]:
        - generic [ref=e131]:
          - status [ref=e132]
          - generic [ref=e134]:
            - region "Overview" [ref=e135]:
              - generic [ref=e136]:
                - paragraph [ref=e137]: Kent Business College · Engagement · Director
                - heading "Overview" [level=1] [ref=e138]
                - paragraph [ref=e139]: 20 Oct 2026 · Director
                - paragraph [ref=e140]: See your team’s live call activity, the actions that need attention, and performance across calls and events.
              - generic [ref=e141]:
                - button "+ Request a call" [ref=e142] [cursor=pointer]
                - group [ref=e143]:
                  - generic "Needs you, 6 items" [ref=e144] [cursor=pointer]:
                    - img [ref=e145]
                    - generic [ref=e147]: "6"
                - button "Refresh" [ref=e148] [cursor=pointer]:
                  - img [ref=e149]
            - region "The board today" [ref=e154]:
              - generic [ref=e155]:
                - generic [ref=e156]:
                  - heading "The board today" [level=2] [ref=e157]
                  - paragraph [ref=e158]: 1 on a call now · live from Zoom
                - list "Key" [ref=e159]:
                  - listitem [ref=e160]: On a call
                  - listitem [ref=e162]: Ringing
                  - listitem [ref=e164]: Available
                  - listitem [ref=e166]: Away or offline
                  - listitem [ref=e168]: Learner calls
                  - listitem [ref=e170]: Event calls
              - list [ref=e172]:
                - listitem [ref=e173]:
                  - 'button "Alice Brown: open their page" [ref=e174] [cursor=pointer]':
                    - generic [ref=e176]:
                      - strong [ref=e177]: Alice Brown
                      - generic [ref=e178]: On a call · 4:07 · Ann Smith
                    - generic [ref=e179]:
                      - generic [ref=e180]: 20 calls
                      - generic [ref=e181]: 11 answered
                    - 'meter "Alice Brown: talk time today" [ref=e182]'
                    - generic [ref=e183]:
                      - generic [ref=e184]: 2h 34m 7s
                      - generic [ref=e185]: of 3h 0m 0s
                - listitem [ref=e186]:
                  - 'button "Tina Shah: open their page" [ref=e187] [cursor=pointer]':
                    - generic [ref=e189]:
                      - strong [ref=e190]: Tina Shah
                      - generic [ref=e191]: Being rung · Ben Ray (line manager)
                    - generic [ref=e192]:
                      - generic [ref=e193]: 15 calls
                      - generic [ref=e194]: 8 answered
                    - 'meter "Tina Shah: talk time today" [ref=e195]'
                    - generic [ref=e196]:
                      - generic [ref=e197]: 1h 52m 30s
                      - generic [ref=e198]: of 3h 0m 0s
                - listitem [ref=e199]:
                  - 'button "Omar Patel: open their page" [ref=e200] [cursor=pointer]':
                    - generic [ref=e202]:
                      - strong [ref=e203]: Omar Patel
                      - generic [ref=e204]: Available
                    - generic [ref=e205]:
                      - generic [ref=e206]: 10 calls
                      - generic [ref=e207]: 6 answered
                    - 'meter "Omar Patel: talk time today" [ref=e208]'
                    - generic [ref=e209]:
                      - generic [ref=e210]: 1h 15m 0s
                      - generic [ref=e211]: of 3h 0m 0s
                - listitem [ref=e212]:
                  - 'button "Grace Lee: open their page" [ref=e213] [cursor=pointer]':
                    - generic [ref=e215]:
                      - strong [ref=e216]: Grace Lee
                      - generic [ref=e217]: Away
                    - generic [ref=e218]:
                      - generic [ref=e219]: 6 calls
                      - generic [ref=e220]: 3 answered
                    - 'meter "Grace Lee: talk time today" [ref=e221]'
                    - generic [ref=e222]:
                      - generic [ref=e223]: 0h 45m 0s
                      - generic [ref=e224]: of 3h 0m 0s
            - region "October 2026" [ref=e225]:
              - generic [ref=e226]:
                - generic [ref=e227]:
                  - paragraph [ref=e228]: The month in calls so far
                  - heading "October 2026" [level=2] [ref=e229]
                - generic [ref=e230]:
                  - generic [ref=e231]: Month
                  - 'button "Month: October 2026" [ref=e232] [cursor=pointer]':
                    - text: October 2026
                    - img [ref=e233]
              - generic [ref=e236]:
                - generic [ref=e237]:
                  - generic [ref=e238]: Calls made
                  - strong [ref=e239]: "860"
                  - generic [ref=e240]: 479 answered
                - generic [ref=e241]:
                  - generic [ref=e242]: Answer rate
                  - strong [ref=e243]: 56%
                  - generic [ref=e244]: Answered of calls made
                - generic [ref=e245]:
                  - generic [ref=e246]: Talk time
                  - strong [ref=e247]: 98h 10m 30s
                  - generic [ref=e248]: Confirmed by Zoom
                - generic [ref=e249]:
                  - generic [ref=e250]: Learners reached
                  - strong [ref=e251]: "153"
                  - generic [ref=e252]: Added up per specialist
                - generic [ref=e253]:
                  - generic [ref=e254]: Cases resolved
                  - strong [ref=e255]: "77"
                  - generic [ref=e256]: 9 by AI review · 14 by evidence
                - generic [ref=e257]:
                  - generic [ref=e258]: Cases gone late
                  - strong [ref=e259]: "2"
                  - generic [ref=e260]: Passed their call date this month
              - generic [ref=e261]:
                - article [ref=e262]:
                  - heading "Talk time per day" [level=3] [ref=e263]
                  - paragraph [ref=e264]: Each colour is a specialist; the gold line is the team’s daily target.
                  - img "Talk time per working day against a daily target of 12h 0m 0s" [ref=e265]:
                    - generic [ref=e267]:
                      - list [ref=e269]:
                        - listitem [ref=e270]:
                          - img "Alice Brown legend icon" [ref=e271]
                          - text: Alice Brown
                        - listitem [ref=e273]:
                          - img "Tina Shah legend icon" [ref=e274]
                          - text: Tina Shah
                        - listitem [ref=e276]:
                          - img "Omar Patel legend icon" [ref=e277]
                          - text: Omar Patel
                        - listitem [ref=e279]:
                          - img "Grace Lee legend icon" [ref=e280]
                          - text: Grace Lee
                      - application [ref=e282]:
                        - generic [ref=e286]:
                          - generic [ref=e288]: 1 Oct
                          - generic [ref=e290]: 6 Oct
                          - generic [ref=e292]: 9 Oct
                          - generic [ref=e294]: 14 Oct
                          - generic [ref=e296]: 20 Oct
                        - generic [ref=e298]:
                          - generic [ref=e300]: 0h
                          - generic [ref=e302]: 3h
                          - generic [ref=e304]: 6h
                          - generic [ref=e306]: 9h
                          - generic [ref=e308]: 12h
                        - generic [ref=e310]: Target 12h 0m 0s
                - article [ref=e435]:
                  - heading "Calls per day" [level=3] [ref=e436]
                  - paragraph [ref=e437]: Answered, and not answered (voicemail, no answer, busy).
                  - img "Calls made per working day, answered and not answered" [ref=e438]:
                    - generic [ref=e440]:
                      - list [ref=e442]:
                        - listitem [ref=e443]:
                          - img "Answered legend icon" [ref=e444]
                          - text: Answered
                        - listitem [ref=e446]:
                          - img "Not answered legend icon" [ref=e447]
                          - text: Not answered
                      - application [ref=e449]:
                        - generic [ref=e453]:
                          - generic [ref=e455]: 1 Oct
                          - generic [ref=e457]: 6 Oct
                          - generic [ref=e459]: 9 Oct
                          - generic [ref=e461]: 14 Oct
                          - generic [ref=e463]: 20 Oct
                        - generic [ref=e465]:
                          - generic [ref=e467]: "0"
                          - generic [ref=e469]: "20"
                          - generic [ref=e471]: "40"
                          - generic [ref=e473]: "60"
                          - generic [ref=e475]: "80"
            - region "The team" [ref=e538]:
              - generic [ref=e539]:
                - generic [ref=e540]:
                  - paragraph [ref=e541]: Ranked by talk time this month
                  - heading "The team" [level=2] [ref=e542]
                - button "Weekly scorecards" [ref=e543] [cursor=pointer]
              - table [ref=e546]:
                - rowgroup [ref=e547]:
                  - row "Specialist Today Calls Answer rate Talk time Resolved Call quality Their open cases" [ref=e548]:
                    - columnheader "Specialist" [ref=e549]
                    - columnheader "Today" [ref=e550]
                    - columnheader "Calls" [ref=e551]
                    - columnheader "Answer rate" [ref=e552]
                    - columnheader "Talk time" [ref=e553]
                    - columnheader "Resolved" [ref=e554]
                    - columnheader "Call quality" [ref=e555]
                    - columnheader "Their open cases" [ref=e556]
                - rowgroup [ref=e557]:
                  - row "1 Alice Brown 2h 34m 7s of 3h 0m 0s 336 188 answered 56% 38h 30m 0s 30 9 excellent · 14 good · 1 bad 9 4 past their date" [ref=e558]:
                    - cell "1 Alice Brown" [ref=e559]:
                      - button "1 Alice Brown" [ref=e560] [cursor=pointer]:
                        - generic [ref=e561]: "1"
                        - text: Alice Brown
                    - cell "2h 34m 7s of 3h 0m 0s" [ref=e562]:
                      - text: 2h 34m 7s
                      - generic [ref=e563]: of 3h 0m 0s
                    - cell "336 188 answered" [ref=e564]:
                      - text: "336"
                      - generic [ref=e565]: 188 answered
                    - cell "56%" [ref=e566]
                    - cell "38h 30m 0s" [ref=e567]
                    - cell "30" [ref=e568]
                    - cell "9 excellent · 14 good · 1 bad" [ref=e569]:
                      - generic "9 excellent, 14 good, 1 bad" [ref=e570]:
                        - generic [ref=e575]:
                          - text: 9 excellent · 14 good ·
                          - generic [ref=e576]: 1 bad
                    - cell "9 4 past their date" [ref=e577]:
                      - text: "9"
                      - generic [ref=e578]: 4 past their date
                  - row "2 Tina Shah 1h 52m 30s of 3h 0m 0s 255 143 answered 56% 28h 52m 30s 23 4 excellent · 12 good · 3 bad 12 0 past their date" [ref=e579]:
                    - cell "2 Tina Shah" [ref=e580]:
                      - button "2 Tina Shah" [ref=e581] [cursor=pointer]:
                        - generic [ref=e582]: "2"
                        - text: Tina Shah
                    - cell "1h 52m 30s of 3h 0m 0s" [ref=e583]:
                      - text: 1h 52m 30s
                      - generic [ref=e584]: of 3h 0m 0s
                    - cell "255 143 answered" [ref=e585]:
                      - text: "255"
                      - generic [ref=e586]: 143 answered
                    - cell "56%" [ref=e587]
                    - cell "28h 52m 30s" [ref=e588]
                    - cell "23" [ref=e589]
                    - cell "4 excellent · 12 good · 3 bad" [ref=e590]:
                      - generic "4 excellent, 12 good, 3 bad" [ref=e591]:
                        - generic [ref=e596]:
                          - text: 4 excellent · 12 good ·
                          - generic [ref=e597]: 3 bad
                    - cell "12 0 past their date" [ref=e598]:
                      - text: "12"
                      - generic [ref=e599]: 0 past their date
                  - row "3 Omar Patel 1h 15m 0s of 3h 0m 0s 171 95 answered 56% 19h 15m 0s 15 2 excellent · 6 good · 0 bad 9 0 past their date" [ref=e600]:
                    - cell "3 Omar Patel" [ref=e601]:
                      - button "3 Omar Patel" [ref=e602] [cursor=pointer]:
                        - generic [ref=e603]: "3"
                        - text: Omar Patel
                    - cell "1h 15m 0s of 3h 0m 0s" [ref=e604]:
                      - text: 1h 15m 0s
                      - generic [ref=e605]: of 3h 0m 0s
                    - cell "171 95 answered" [ref=e606]:
                      - text: "171"
                      - generic [ref=e607]: 95 answered
                    - cell "56%" [ref=e608]
                    - cell "19h 15m 0s" [ref=e609]
                    - cell "15" [ref=e610]
                    - cell "2 excellent · 6 good · 0 bad" [ref=e611]:
                      - generic "2 excellent, 6 good, 0 bad" [ref=e612]:
                        - generic [ref=e616]:
                          - text: 2 excellent · 6 good ·
                          - generic [ref=e617]: 0 bad
                    - cell "9 0 past their date" [ref=e618]:
                      - text: "9"
                      - generic [ref=e619]: 0 past their date
                  - row "4 Grace Lee 0h 45m 0s of 3h 0m 0s 98 53 answered 54% 11h 33m 0s 9 No rated calls 11 0 past their date" [ref=e620]:
                    - cell "4 Grace Lee" [ref=e621]:
                      - button "4 Grace Lee" [ref=e622] [cursor=pointer]:
                        - generic [ref=e623]: "4"
                        - text: Grace Lee
                    - cell "0h 45m 0s of 3h 0m 0s" [ref=e624]:
                      - text: 0h 45m 0s
                      - generic [ref=e625]: of 3h 0m 0s
                    - cell "98 53 answered" [ref=e626]:
                      - text: "98"
                      - generic [ref=e627]: 53 answered
                    - cell "54%" [ref=e628]
                    - cell "11h 33m 0s" [ref=e629]
                    - cell "9" [ref=e630]
                    - cell "No rated calls" [ref=e631]
                    - cell "11 0 past their date" [ref=e632]:
                      - text: "11"
                      - generic [ref=e633]: 0 past their date
  - generic [ref=e634]: "0"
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