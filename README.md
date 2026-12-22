# NEET Gemini Study Bot

Send a photo privately and choose Gold Card or AI Doubt. /changephoto shows how to replace your card picture. Only the AI Doubt option submits the image for AI analysis. SQLite stores the Telegram file ID. Send /mycard or /my card in DM to set up or preview your personal card. Type /cardprofile in a group to post your own photo and overall stats once. No admin status or winner rank required. In each group, /cardphoto upload selects your current and future uploads for /winner. /cardphoto profile switches to the Telegram profile picture. Previously posted cards remain unchanged.

RATHOD  •  NEET STUDY BOT

📚 Quiz
/start — बॉट शुरू करें
/help — सभी कमांड और उदाहरण
/quiz — Biology 40 • सामान्य क्विज़
/ncert — Genetics 10 या high Genetics 40
/assertion — Genetics 10 • कथन और कारण
/timer — on 15, on 30, on 60 या off
/explain — 8 • सवाल समझें या पोल पर Reply करें

🏆 Progress
/score — अपने अंक और एक्युरेसी
/level — XP और लेवल
/attendance — आज की हाज़िरी
/leaderboard — इस चैट की रैंकिंग • अगले पेज के लिए 2
/toptoday — आज की रैंकिंग
/weekly — इस हफ़्ते की रैंकिंग
/mycard — DM में अपना गोल्ड कार्ड देखें या फोटो भेजें
/cardprofile — ग्रुप में अपनी फोटो और स्कोर वाला कार्ड दिखाएँ
/changephoto — DM में नई फोटो भेजें और मेरा Gold Card चुनें
/cardphoto — ग्रुप में upload या profile से फोटो चुनें
/mistake — अपनी गलतियाँ
/mistakequiz — गलतियों का अभ्यास
/reset — सावधान • अपने अंक, XP और गलतियाँ मिटाएँ

🧠 Study
/chat — सवाल लिखें • AI से पूछें
/audio — सवाल लिखें • आवाज़ में जवाब
/teach — विषय लिखें और खुद समझाएँ
/viva — विषय लिखें • मौखिक परीक्षा
/eli10 — विषय लिखें • आसान भाषा में समझें
/motivation — प्रेरणा संदेश
/daily — on या off • सुबह 7 बजे IST, ग्रुप में केवल एडमिन
/pdfs — सेव किए हुए PDF
/song — ऑडियो पर Reply करके उसे फिर भेजें
/vip — VIP स्टेटस • एडमिन के लिए add या remove और ID
/proquiz — Genetics 40 • VIP निजी क्विज़

🔑 Admin
/winner — गोल्ड विजेता कार्ड और टॉप 3
/schedule — Biology 30 21:00 15 • रोज़ क्विज़ IST
/unschedule — क्विज़ शेड्यूल हटाएँ
/renew — निजी चैट में होस्टिंग रिमाइंडर

उदाहरण
/timer on 15
/ncert high Genetics 40
/explain 8
/quiz Cell 30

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
- /leaderboard 2, /weekly and /toptoday use per-chat results recorded after this update. Each bar shows accuracy. Older cumulative scores remain under /score.
- Configured ADMIN_IDS receive a private Billing reminder every 72 hours from first startup, saved across restarts. Start the bot privately once so it can DM you. /renew shows status, /renew off disables and /renew on or /renew done restarts the cycle. An optional /renew DD-MM-YYYY HH:MM (IST) overrides the regular cycle with 24h, 2h and deadline alerts, then the cycle resumes. This does not check or renew hosting.
- Keep DB_FILE and its .backup on private persistent storage. A daily SQLite snapshot is replaced after a quick check. This is not encryption or off-host disaster recovery. Save an independent copy before deployment. Restore only with the bot stopped.

### Quiz pacing
Timed quizzes wait for the full poll duration before generating the next question. With the timer disabled, polls stay open and new questions are spaced at least 30 seconds apart. Only one series runs per chat. A temporary generation failure retries the same number after 5 and 10 seconds. Repeated failures report progress. Running sets are held in memory and stop on restart.
