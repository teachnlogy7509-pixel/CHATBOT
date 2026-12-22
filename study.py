from contextlib import closing
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from telegram.ext import CommandHandler
from config import ADMIN_IDS
from database import database, save_user

IST = ZoneInfo("Asia/Kolkata")


def run(sql, args=()):
    with closing(database()) as db, db:
        return db.execute(sql, args).fetchall()


def setup():
    run("CREATE TABLE IF NOT EXISTS attendance(uid INTEGER, day TEXT, PRIMARY KEY(uid,day))")
    run("CREATE TABLE IF NOT EXISTS vip(uid INTEGER PRIMARY KEY)")
    run("CREATE TABLE IF NOT EXISTS morning(chat INTEGER PRIMARY KEY, enabled INTEGER)")


def morning_enabled(chat, default=True):
    rows = run("SELECT enabled FROM morning WHERE chat=?", (chat,))
    return bool(rows[0][0]) if rows else default


async def attendance(update, context):
    uid = update.effective_user.id
    today = datetime.now(IST).date().isoformat()
    rows = run("INSERT OR IGNORE INTO attendance VALUES(?,?) RETURNING day", (uid, today))
    count = run("SELECT COUNT(*) FROM attendance WHERE uid=?", (uid,))[0][0]
    msg = "✅ हाज़िरी दर्ज हुई" if rows else "आज की हाज़िरी पहले ही लग चुकी है"
    await update.message.reply_text(f"{msg}। कुल दिन: {count}")


async def level(update, context):
    user = update.effective_user
    save_user(user)
    xp = run("SELECT xp FROM users WHERE user_id=?", (user.id,))[0][0]
    await update.message.reply_text(f"⭐ {xp} XP • Level {1+xp//100}\nअगले Level तक {100-xp%100} XP")


def rankings(day):
    start = day - timedelta(days=day.weekday())
    return run("""SELECT u.name, SUM(d.score) AS points, SUM(d.correct) AS hits
        FROM daily_scores d JOIN users u ON u.user_id=d.user_id
        WHERE d.score_date BETWEEN ? AND ? AND d.attempted>0
        GROUP BY d.user_id ORDER BY points DESC, hits DESC, d.user_id LIMIT 10""",
        (start.isoformat(), day.isoformat()))


async def weekly(update, context):
    rows = rankings(datetime.now(IST).date())
    lines = [f"{i}. {name} — {points} अंक • {hits} सही"
             for i, (name, points, hits) in enumerate(rows, 1)]
    await update.message.reply_text("🏆 साप्ताहिक Top 10 • सोमवार से आज तक (IST)\n"+
                                    ("\n".join(lines) or "अभी कोई जवाब नहीं मिला।"))


def allowed(uid):
    return uid in ADMIN_IDS or bool(run("SELECT 1 FROM vip WHERE uid=?", (uid,)))


async def membership(update, context):
    uid = update.effective_user.id
    if not context.args:
        return await update.message.reply_text("👑 VIP सक्रिय • /proquiz Genetics" if allowed(uid)
                                               else "VIP के लिए एडमिन से संपर्क करें।")
    if uid not in ADMIN_IDS:
        return await update.message.reply_text("केवल एडमिन VIP बदल सकते हैं।")
    args = context.args
    if (len(args)!=2 or args[0] not in ("add","remove") or
            not args[1].isdecimal() or len(args[1])>18 or not int(args[1])):
        return await update.message.reply_text("/vip add 123456 या /vip remove 123456")
    sql = "INSERT OR IGNORE INTO vip VALUES(?)" if args[0]=="add" else "DELETE FROM vip WHERE uid=?"
    run(sql, (int(args[1]),))
    await update.message.reply_text(f"VIP {args[0]} ✅ {args[1]}")


async def proquiz(update, context):
    from bot import send_poll_logic
    if not allowed(update.effective_user.id):
        return await update.message.reply_text("यह क्विज़ केवल VIP के लिए है। /vip")
    if update.effective_chat.type != "private":
        return await update.message.reply_text("VIP क्विज़ बॉट की निजी चैट में शुरू करें।")
    args = list(context.args)
    count = 5
    if args and args[-1].isdecimal() and len(args[-1]) <= 4:
        count = max(1, min(50, int(args.pop())))
    topic = " ".join(args) or "Biology"
    seen = []
    for _ in range(count):
        if not await send_poll_logic(update, context, "Advanced NEET: "+topic, "assertion-reason", 60, seen):
            break


async def daily(update, context):
    from bot import add_motivation_job
    chat = update.effective_chat
    if chat.type != "private" and update.effective_user.id not in ADMIN_IDS:
        return await update.message.reply_text("ग्रुप में केवल एडमिन सेट कर सकते हैं।")
    if context.args not in (["on"], ["off"]):
        return await update.message.reply_text("/daily on या /daily off • सुबह 7 बजे IST")
    active = context.args == ["on"]
    run("INSERT OR REPLACE INTO morning VALUES(?,?)", (chat.id, int(active)))
    queue = context.application.job_queue
    jobs = queue.get_jobs_by_name(f"motivation_{chat.id}")
    if active and not jobs:
        add_motivation_job(context.application, chat.id)
    elif not active:
        for job in jobs:
            job.schedule_removal()
    await update.message.reply_text("🌅 रोज़ सुबह 7 बजे IST संदेश आएगा।" if active else "सुबह के संदेश बंद हैं।")


def install(app):
    setup()
    for command, handler in (("vip",membership), ("proquiz",proquiz), ("level",level),
                             ("attendance",attendance), ("daily",daily)):
        app.add_handler(CommandHandler(command, handler))
