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
- /weekly lists the top 10 across chats from Monday IST using daily quiz scores. Older daily records retain their original UTC dates.
- /vip shows status. ADMIN_IDS can use /vip add 123456 or /vip remove 123456. Admins always have access. /proquiz Genetics sends five advanced assertion-reason polls in private chat. No payments.
- /daily on or /daily off controls 7 AM IST motivation independently. Groups require a configured admin. Existing schedules retain morning messages unless disabled.
- Optional secrets GEMINI_API_KEY_2 through _5, GROQ_API_KEY and OPENROUTER_API_KEY. Extra numbered keys also supported for the latter two. Text and quiz prompts may be shared with enabled fallback providers in that order. Images use only Gemini keys. Override GROQ_MODEL or OPENROUTER_MODEL as needed. Check provider quotas before enabling.
- Run python -m unittest for offline checks.
