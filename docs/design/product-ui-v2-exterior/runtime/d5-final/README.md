# EXO-EXT-D5 final regression evidence (HEAD a53569f, no code change)
Isolated store (copy of ces2027-fixes + seed_qa), port 8793; original `workspace/` unchanged (5390 files, SHA-256 identical before/after).
- pytest 357 passed; check_ui_syntax OK; func.mjs 36/36; mobile.mjs 9/9; api-results.json 39/39; ui-results.json 16/17 (the one FAIL is a harness artefact: Tab wrap-around lands on BODY; kb re-run showed every element stop has an outline).
- PNG: 6 screens x 1440 and 390, stale-tabB-1440.png (second tab shows conflict banner).
- Not performed: real user UT, brand/site approval, hardware/AT testing. Known defect: plan SVG in-canvas portal labels overlap obstacles/pins (tried 12px CSS, reverted: too small on /spatial).
