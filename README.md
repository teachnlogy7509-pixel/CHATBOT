# NEET Gemini Study Bot

Commands use the `ee` suffix as requested.

- /startee
- /helpee
- /quizee
- /assertionee
- /scoreee
- /leaderboardee
- /toptodayee
- /resettee
- /chatee
- /motivationee
- /winneree
- /mistakeee
- /mistakequizee
- /teachee
- /vivaee
- /planee
- /remindee
- /eli10ee
- /panicee
- /flashcardsee
- /survivalee
- /pdfsee
- /scheduleee
- /unscheduleee

Environment variables:
- TELEGRAM_BOT_TOKEN (or TELEGRAM_TOKEN)
- GEMINI_API_KEY
- ADMIN_IDS

Run:
python3 main.py

## Study features
Run python main.py. Back up DB_FILE before updating. Keep the same database path.
- /attendance records one check-in per day (IST). /level shows existing XP, 10 per correct answer and 100 per level.
- /weekly lists this chat’s scores from Monday IST, ten per page.
- /vip shows status. ADMIN_IDS can use /vip add 123456 or /vip remove 123456. Admins always have access. /proquiz Genetics sends five advanced assertion-reason polls in private chat. No payments.
- /daily on or /daily off controls 7 AM IST motivation independently. Groups require a configured admin. Existing schedules retain morning messages unless disabled.
- Optional secrets GEMINI_API_KEY_2 through _5, GROQ_API_KEY and OPENROUTER_API_KEY. Extra numbered keys also supported for the latter two. Text and quiz prompts may be shared with enabled fallback providers in that order. Images use only Gemini keys. Override GROQ_MODEL or OPENROUTER_MODEL as needed. Check provider quotas before enabling.
- Run python -m unittest for offline checks.

## Classroom update
- /ncert Genetics 5 and /ncert high Genetics 10 generate AI practice based on the requested NCERT topic, without textbook retrieval.
- /explain 8 looks up Q8 in the latest set in this chat. Reply to an older poll with /explain for that exact poll. In groups reply to the bot with "8 num ka que samjha do". The first successful detailed answer is cached. Voting never sends an explanation DM. Telegram quiz feedback still shows the correct answer.
- /leaderboard 2, /weekly and /toptodayee use per-chat results recorded after this update. Each bar shows accuracy. Older cumulative scores remain under /scoreee.
- Configured ADMIN_IDS receive a private Billing reminder every 72 hours from first startup, saved across restarts. Start the bot privately once so it can DM you. /renew shows status, /renew off disables and /renew on or /renew done restarts the cycle. An optional /renew DD-MM-YYYY HH:MM (IST) overrides the regular cycle with 24h, 2h and deadline alerts, then the cycle resumes. This does not check or renew hosting.
- Keep DB_FILE and its .backup on private persistent storage. A daily SQLite snapshot is replaced after a quick check. This is not encryption or off-host disaster recovery. Save an independent copy before deployment. Restore only with the bot stopped.
