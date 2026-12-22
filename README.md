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
- Each ADMIN_IDS member must start the bot privately and set /renew DD-MM-YYYY HH:MM in IST. After renewing, enter the next deadline or /renew done for four days from now. Alerts run 24h and 2h before and at the deadline while online. Missed stages are coalesced. /renew off disables alerts. This does not renew hosting.
- Keep DB_FILE and its .backup on private persistent storage. A daily SQLite snapshot is replaced after a quick check. This is not encryption or off-host disaster recovery. Save an independent copy before deployment. Restore only with the bot stopped.
