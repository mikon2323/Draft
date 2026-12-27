# Rookie pace pipeline

Builds the two pace-tracker pages from ESPN data:

- `pages/rookie-wr-pace.html`: 2026 rookie receivers, the 2025 class in its second season, and the 2025 class's first two seasons combined
- `pages/rookie-rb-pace.html`: 2026 rookie running backs (scrimmage yards)

Each player gets a 17-game pace, a likely finish, a running yards-by-game line, and the closest historical match among players drafted since 2010.

## Weekly refresh

Run from this folder, after Monday night's game:

```
python3 -I fetch.py current      # re-pull the live season (2026 rookies, 2025 class year two)
python3 -I compute.py            # paces and comparisons -> data/out.json, prints a summary
# write this week's lead, facts and notes in data/text.json (week, prev, date, prev_date too)
python3 -I page.py ../pages/rookie-wr-pace.html ../pages/rookie-rb-pace.html ../pages/rookie-wr-pace.html ../pages/rookie-rb-pace.html
node test.js ../pages/rookie-wr-pace.html ../pages/rookie-rb-pace.html
```

Then publish the two pages to their artifacts.

## First run (empty `data/`)

```
python3 -I fetch.py        # draft lists, season tables and game logs back to 2010 (15-20 minutes)
python3 -I searchfix.py    # finds a few older draftees by ESPN player search
```

## Files

- `fetch.py`: ESPN draft results, season tables and game logs, cached in `data/`
- `searchfix.py`: one-time fallback match for older draftees
- `compute.py`: paces and closest comparisons
- `page.py`: writes the numbers and `data/text.json` into the pages
- `test.js`: loads both pages in Playwright at desktop and phone widths and reports errors

ESPN hosts the session must reach: `site.api.espn.com`, `site.web.api.espn.com`, `sports.core.api.espn.com`.
