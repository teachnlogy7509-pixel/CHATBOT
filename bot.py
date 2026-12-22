import classroom
import asyncio
import study
import os
import re
import logging
from datetime import datetime,time,timedelta
from zoneinfo import ZoneInfo
from gtts import gTTS
from telegram.error import RetryAfter
from telegram.ext import ContextTypes,CommandHandler,MessageHandler,PollAnswerHandler,filters
from config import ADMIN_IDS
from database import (get_poll,get_pdfs,save_pdf,save_poll,save_schedule,get_schedules,delete_schedules,
save_user,update_score,reset_score,mark_poll_answer_once,save_mistake,get_mistakes,
set_viva_session,get_viva_session,clear_viva_session,
set_teach_session,get_teach_session,clear_teach_session,get_top_users,get_today_top)
from leaderboard import make_leaderboard_text,make_today_text
from quiz import ask_gemini,create_question,solve_image_doubt
IST=ZoneInfo("Asia/Kolkata"); DEFAULT_POLL_TIMER=60
logger = logging.getLogger(__name__)

def setup_timers():
    study.run("""CREATE TABLE IF NOT EXISTS quiz_timers(
        chat_id INTEGER PRIMARY KEY, seconds INTEGER NOT NULL CHECK(seconds BETWEEN 0 AND 600)
    )""")


def poll_seconds(chat_id, original=None):
    rows = study.run("SELECT seconds FROM quiz_timers WHERE chat_id=?", (chat_id,))
    return (rows[0][0] or None) if rows else original


async def timer_command(update, context):
    chat = update.effective_chat
    args = [arg.lower() for arg in context.args]
    if args:
        if chat.type != "private" and update.effective_user.id not in ADMIN_IDS:
            return await update.message.reply_text("ग्रुप का टाइमर केवल बॉट एडमिन बदल सकते हैं।")
        if args == ["off"]:
            seconds = 0
        elif args == ["on"]:
            seconds = DEFAULT_POLL_TIMER
        elif len(args) in (1,2) and args[-1] in {"15","30","60"} and (len(args)==1 or args[0]=="on"):
            seconds = int(args[-1])
        else:
            return await update.message.reply_text("/timer on 15 • /timer on 30 • /timer on 60 • /timer off")
        study.run("INSERT OR REPLACE INTO quiz_timers VALUES(?,?)", (chat.id, seconds))
    seconds = poll_seconds(chat.id, -1)
    if seconds == -1:
        status = "अभी क्विज़ की अपनी टाइमर सेटिंग लागू है।"
    elif seconds:
        status = f"⏱ टाइमर ON • हर नए सवाल के लिए {seconds} सेकंड।"
    else:
        status = "⏱ टाइमर OFF • नए सवाल बिना टाइमर के आएँगे।"
    await update.message.reply_text(status + "\n/timer on 15 • /timer on 30 • /timer on 60 • /timer off")


def parse_quiz_args(args):
    nums=[]
    while args and args[-1].isdigit(): nums.insert(0,int(args.pop()))
    if not args:return None,1,None
    if not nums:return " ".join(args),1,None
    if len(nums)==1:return " ".join(args),max(1,min(50,nums[0])),None
    return " ".join(args),max(1,min(50,nums[-2])),max(5,min(600,nums[-1]))

def parse_schedule_args(args):
    if len(args)<3:return None
    timer=None
    if args[-1].isdigit():timer=max(5,min(600,int(args.pop())))
    m=re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)",args.pop()) if args else None
    if not m or not args or not args[-1].isdigit():return None
    count=max(1,min(50,int(args.pop()))); topic=" ".join(args).strip()
    return (topic,count,int(m.group(1)),int(m.group(2)),timer) if topic else None

async def start_command(update, context):
    await update.message.reply_text(
        "🎯 *NEET Gemini Study Bot*\n\n"
        "📝 *Quiz*\n"
        "/quizee Biology 40 (1–50)\n"
        "/assertionee Genetics 5 60\n\n"
        "🏆 *Scores*\n"
        "/ncert Genetics 5 • /ncert high Genetics 10\n/explain 8 • /leaderboard • /weekly\n/renew (Admin DM)\n"
        "/timer • /timer on 15 • /timer on 30 • /timer on 60 • /timer off\n"
        "/level • /attendance • /weekly\n/vip • /proquiz Genetics\n/daily on या /daily off (7 AM IST)\n"
        "/scoreee\n"
        "/leaderboardee\n"
        "/toptodayee\n"
        "/resettee\n"
        "/winneree\n\n"
        "🤖 *AI*\n"
        "/chatee <question>\n"
        "/audioee <doubt> (Voice Note Reply)\n"
        "/motivationee\n"
        "/eli10ee <topic>\n\n"
        "🧠 *Smart Study*\n"
        "/mistakeee\n"
        "/mistakequizee\n"
        "/teachee <topic>\n"
        "/vivaee <topic>\n"





        "📄 *PDF*\n"
        "/pdfsee\n\n"
        "⏰ *Admin Schedule*\n"
        "/scheduleee <topic> <count> HH:MM <timer>\n"
        "/unscheduleee\n\n"
        "🎵 /song — reply करें किसी Telegram audio पर, bot वही song फिर से भेज देगा।\n\n🌅 Features: Group/Private photo doubts, Voice Note audio replies, Winner speech.",
        parse_mode="Markdown"
    )

async def quiz(update,context):
    args=list(context.args); topic,count,timer=parse_quiz_args(args)
    if not topic:return await update.message.reply_text("उदाहरण: /quizee Biology 10 60")
    seen=[]
    for _ in range(count):
        if not await send_poll_logic(update,context,topic,"mcq",timer,seen):break

async def assertion_reason(update, context):
    args = list(context.args)
    topic, count, timer = parse_quiz_args(args)
    if not topic:
        await update.message.reply_text("उदाहरण: /assertionee Genetics 5 60")
        return
    seen=[]
    for _ in range(count):
        if not await send_poll_logic(update, context, topic, "assertion-reason", timer, seen):break

async def generate_poll(*args):
    # Retry generation once before anything has been sent.
    try:
        return await asyncio.to_thread(create_question, *args)
    except (RuntimeError, ValueError):
        await asyncio.sleep(3)
        return await asyncio.to_thread(create_question, *args)


async def deliver_poll(bot, kwargs):
    # A Telegram flood-limit rejection can be retried without regenerating the question.
    for attempt in range(3):
        try:
            return await bot.send_poll(**kwargs)
        except RetryAfter as exc:
            if attempt == 2:
                raise
            delay = exc.retry_after
            await asyncio.sleep((delay.total_seconds() if isinstance(delay, timedelta) else delay) + 1)


async def send_poll_logic(update,context,topic,mode,timer=None,seen=None):
    user,chat=update.effective_user,update.effective_chat; save_user(user)
    try:
        if seen is None: seen=[]
        data=await generate_poll( context.application.bot_data["gemini_client"],topic,mode,seen)
        q_text=data["question"] if mode=="mcq" else f"कथन (A): {data['assertion']}\n\nकारण (R): {data['reason']}"
        number = len(seen)+1
        seen.append(q_text)
        kw={"chat_id":chat.id,"question":f"Q{number}. {q_text}"[:300],"options":data["options"],"type":"quiz","is_anonymous":False,
            "correct_option_id":int(data["correct_option"])}
        timer = poll_seconds(chat.id, timer)
        if timer:kw["open_period"]=timer
        msg=await deliver_poll(context.bot, kw)
        save_poll(msg.poll.id,chat.id,user.id,q_text,int(data["correct_option"]),data["explanation"])
        classroom.remember(chat.id,msg.poll.id,number,data["options"])
        return True
    except Exception as exc:
        logger.exception("Quiz/poll generation failed for topic=%s mode=%s", topic, mode)
        await update.message.reply_text("❌ सवाल नहीं बन पाया। कुछ देर बाद कोशिश करें।")

async def poll_answer(update,context):
    a=update.poll_answer; p=get_poll(a.poll_id)
    if not p or not a.user or not a.option_ids:return
    correct=a.option_ids[0]==p["correct_option"]
    if not update_score(a.user,4 if correct else -1,correct,a.poll_id,p["chat_id"]):return
    if not correct:save_mistake(a.user.id,"Quiz",p["question"],f"Option {a.option_ids[0]+1}",f"Option {p['correct_option']+1}",p["explanation"])


async def score_command(update,context):
    save_user(update.effective_user)
    from database import database
    c=database();r=c.execute("SELECT * FROM users WHERE user_id=?",(update.effective_user.id,)).fetchone();c.close()
    if not r:return await update.message.reply_text("पहले quiz attempt करें.")
    acc=r["correct"]/r["attempted"]*100 if r["attempted"] else 0
    await update.message.reply_text(f"📊 *आपका Score*\n🏆 अंक: {r['total_score']}\n📝 प्रयास: {r['attempted']}\n✅ सही: {r['correct']}\n🎯 Accuracy: {acc:.1f}%\n🔥 Streak: {r['streak']}\n⭐ XP: {r['xp']}",parse_mode="Markdown")

async def reset_command(update,context):
    reset_score(update.effective_user.id); await update.message.reply_text("🔄 Score, XP और mistakes reset हो गए।")

async def motivation_command(update, context):
    try:
        answer = await asyncio.to_thread(ask_gemini,
            context.application.bot_data["gemini_client"],
            "NEET aspirants के लिए एक छोटी, positive और powerful motivational line हिंदी में दें।"
        )
    except Exception:
        answer = "मेहनत जारी रखो—हर दिन की छोटी progress तुम्हें goal के करीब ले जाती है! 💪"
    await update.message.reply_text(f"🔥 {answer}")

async def winner_command(update, context):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⚠️ केवल Admin।")
        return
    rows = classroom.ranking(update.effective_chat.id)[:3]
    if not rows:
        await update.message.reply_text("अभी कोई winner नहीं है.")
        return

    lines = [f"{i}. {row['name']} — {row['total_score']} अंक" for i,row in enumerate(rows,1)]
    await update.message.reply_text("🏆 इस चैट के विजेता • शाबाश!\n"+"\n".join(lines))


async def chat_command(update,context):
    q=" ".join(context.args).strip()
    number = classroom.requested(q)
    if number:
        return await classroom.explain(update,context,number)
    if not q:return await update.message.reply_text("उदाहरण: /chatee mitochondria क्या है?")
    try:await update.message.reply_text((await asyncio.to_thread(ask_gemini, context.application.bot_data["gemini_client"],f"NEET Biology tutor. हिंदी में उत्तर दें: {q}"))[:4000])
    except Exception:await update.message.reply_text("❌ Gemini अभी उपलब्ध नहीं है।")

async def audio_doubt_command(update, context):
    q = " ".join(context.args).strip()
    if not q:
        return await update.message.reply_text("उदाहरण: /audio श्वसन तंत्र को समझाइए")

    wait_msg = await update.message.reply_text("🎙️ Voice note तैयार हो रहा है...")
    try:
        ans = await asyncio.to_thread(ask_gemini, context.application.bot_data["gemini_client"], f"NEET Biology expert tutor. इस डाउट का बिल्कुल संक्षिप्त और आसान हिंदी में उत्तर दें (लगभग 3-4 वाक्य ताकि voice note स्पष्ट बने): {q}")

        tts = gTTS(text=ans, lang='hi')
        audio_path = "doubt_voice.mp3"
        tts.save(audio_path)

        with open(audio_path, 'rb') as audio:
            await update.message.reply_voice(voice=audio, caption="🗣️ आपके डाउट का वॉइस नोट उत्तर")

        await wait_msg.delete()
        if os.path.exists(audio_path):
            os.remove(audio_path)
    except Exception as e:
        await wait_msg.edit_text("❌ वॉइस नोट बनाने में असमर्थ।")

async def mistakes_command(update,context):
    rows=get_mistakes(update.effective_user.id,30)
    if not rows:return await update.message.reply_text("📕 अभी कोई mistake saved नहीं है।")
    text="📕 *Your Mistake Notebook*\n\n"
    for i,r in enumerate(rows,1):text+=f"{i}. *{r['topic']}*\n❓ {r['question'][:180]}\n✅ {r['correct_answer']}\n\n"
    await update.message.reply_text(text[:4000],parse_mode="Markdown")

async def mistake_quiz_command(update,context):
    rows=get_mistakes(update.effective_user.id,10)
    if not rows:return await update.message.reply_text("📕 पहले कुछ गलत answers होने चाहिए।")
    prompt="इन previous mistakes से 5 revision questions बनाओ:\n"+"\n".join(r["question"] for r in rows)
    try:await update.message.reply_text((await asyncio.to_thread(ask_gemini, context.application.bot_data["gemini_client"],prompt))[:4000])
    except Exception:await update.message.reply_text("❌ Mistake quiz अभी उपलब्ध नहीं है।")

async def teach_command(update,context):
    topic=" ".join(context.args).strip()
    if not topic:return await update.message.reply_text("उदाहरण: /teachee Photosynthesis")
    set_teach_session(update.effective_user.id,update.effective_chat.id,topic)
    await update.message.reply_text(f"🧠 *Teach-Back*\n\n{topic} को अपने शब्दों में समझाओ।",parse_mode="Markdown")

async def viva_command(update,context):
    topic=" ".join(context.args).strip()
    if not topic:return await update.message.reply_text("उदाहरण: /vivaee Human Reproduction")
    q=await asyncio.to_thread(ask_gemini, context.application.bot_data["gemini_client"],f"{topic} पर एक NEET viva question हिंदी में दो.")
    set_viva_session(update.effective_user.id,update.effective_chat.id,topic,q)
    await update.message.reply_text(f"🎤 *Viva Q1*\n\n{q}",parse_mode="Markdown")

async def eli10_command(update, context):
    topic=" ".join(context.args).strip()
    if not topic:
        return await update.message.reply_text("उदाहरण: /eli10ee Photosynthesis")
    prompt=(
        "आप NEET Biology tutor हैं।\n"
        f"Topic: {topic}\n"
        "इसे 10 साल के बच्चे को समझाने जैसी बहुत आसान हिंदी में समझाओ। "
        "जरूरी scientific terms English में bracket में दे सकते हो। "
        "अंत में 3 छोटे revision points दो।"
    )
    try:
        ans=await asyncio.to_thread(ask_gemini, context.application.bot_data["gemini_client"],prompt)
        await update.message.reply_text(ans[:4000])
    except Exception:
        await update.message.reply_text("❌ अभी explanation नहीं बन पाई। कृपया दोबारा प्रयास करें।")

async def song_command(update, context):
    """Resend a Telegram audio when /song is used as a reply to that audio."""
    replied = update.message.reply_to_message if update.message else None
    audio = replied.audio if replied else None
    if not audio:
        return await update.message.reply_text(
            "🎵 /song इस्तेमाल करने के लिए किसी Telegram audio/song पर Reply करके /song लिखें।"
        )
    try:
        await context.bot.send_audio(
            chat_id=update.effective_chat.id,
            audio=audio.file_id,
            caption=audio.file_name or "🎵 Song"
        )
    except Exception:
        await update.message.reply_text("❌ Song भेजने में समस्या आई।")

async def photo_message(update, context):
    chat = update.effective_chat
    if chat.type in ("group", "supergroup"):
        reply = update.message.reply_to_message
        is_bot_reply = reply and reply.from_user and reply.from_user.id == context.bot.id
        has_caption_mention = update.message.caption and f"@{context.bot.username}" in update.message.caption
        if not is_bot_reply and not has_caption_mention:
            return

    photo = update.message.photo[-1]
    caption = update.message.caption or ""
    processing_msg = await update.message.reply_text("🔍 फोटो प्रोसेस हो रही है, कृपया प्रतीक्षा करें...")

    try:
        file = await context.bot.get_file(photo.file_id)
        image_bytes = await file.download_as_bytearray()
        answer = await asyncio.to_thread(solve_image_doubt, context.application.bot_data["gemini_client"], bytes(image_bytes), caption)
        await processing_msg.edit_text(answer[:4000], parse_mode="Markdown")
    except Exception as e:
        await processing_msg.edit_text("❌ फोटो से प्रश्न हल करने में असमर्थ। कृपया पुनः प्रयास करें।")

async def text_message(update,context):
    if update.effective_chat.type in ("group","supergroup") and not (update.message.reply_to_message and update.message.reply_to_message.from_user and update.message.reply_to_message.from_user.id==context.bot.id):return
    text=(update.message.text or "").strip()
    if not text:return
    number = classroom.requested(text)
    if number:
        return await classroom.explain(update, context, number)
    teach=get_teach_session(update.effective_user.id)
    if teach:
        try:
            ans=await asyncio.to_thread(ask_gemini, context.application.bot_data["gemini_client"],f"Topic: {teach['topic']}\nStudent explanation: {text}\nEvaluate correct/missing/wrong concepts in Hindi.")
            clear_teach_session(update.effective_user.id);await update.message.reply_text(ans[:4000])
        except Exception:await update.message.reply_text("❌ Teach-Back evaluation unavailable.")
        return
    viva=get_viva_session(update.effective_user.id)
    if viva:
        try:
            ans=await asyncio.to_thread(ask_gemini, context.application.bot_data["gemini_client"],f"Topic: {viva['topic']}\nQuestion: {viva['question']}\nStudent answer: {text}\nEvaluate then ask next question in Hindi.")
            set_viva_session(update.effective_user.id,update.effective_chat.id,viva["topic"],ans);await update.message.reply_text(ans[:4000])
        except Exception:await update.message.reply_text("❌ Viva evaluation unavailable.")
        return
    if not text.startswith("/"):
        try:await update.message.reply_text((await asyncio.to_thread(ask_gemini, context.application.bot_data["gemini_client"],f"NEET Biology tutor. हिंदी में: {text}"))[:4000])
        except Exception:pass

async def scheduled_quiz_job(context):
    d=context.job.data
    seen=[]
    for _ in range(d["count"]):
        try:
            q=await generate_poll( context.application.bot_data["gemini_client"],d["topic"],"mcq",seen)
            number = len(seen)+1
            seen.append(q["question"])
            kw={"chat_id":d["chat_id"],"question":f"Q{number}. {q['question']}"[:300],"options":q["options"],"type":"quiz","is_anonymous":False,"correct_option_id":int(q["correct_option"])}
            timer = poll_seconds(d["chat_id"], d["timer"])
            if timer:kw["open_period"]=timer
            msg=await deliver_poll(context.bot, kw);save_poll(msg.poll.id,d["chat_id"],d["admin_id"],q["question"],int(q["correct_option"]),q["explanation"])
            classroom.remember(d["chat_id"],msg.poll.id,number,q["options"])
        except Exception:
            logger.warning("Scheduled quiz generation failed")
            break

async def morning_motivation_job(context):
    try:
        ans=await asyncio.to_thread(ask_gemini, context.application.bot_data["gemini_client"],"NEET aspirants के लिए सुबह 2 lines का motivational message हिंदी में दो.")
    except Exception:ans="🔥 मेहनत जारी रखो—सफलता जरूर मिलेगी!"
    await context.bot.send_message(context.job.data["chat_id"],f"🌅 Good Morning!\n\n{ans[:3900]}")

async def welcome_new_members(update,context):
    if not update.message or not update.message.new_chat_members:return
    for m in update.message.new_chat_members:
        if not m.is_bot:await update.message.reply_text(f"🎉 Welcome *{m.first_name or m.full_name}*!\n📚 NEET Study Group में स्वागत है।",parse_mode="Markdown")

def add_schedule_job(app,row):
    app.job_queue.run_daily(scheduled_quiz_job,time=time(row["hour"],row["minute"],tzinfo=IST),data={"chat_id":row["chat_id"],"admin_id":row["admin_id"],"topic":row["topic"],"count":row["question_count"],"timer":row["timer_seconds"]},name=f"schedule_{row['id']}")

def add_motivation_job(app,chat_id):
    app.job_queue.run_daily(morning_motivation_job,time=time(7,0,tzinfo=IST),data={"chat_id":chat_id},name=f"motivation_{chat_id}")

async def schedule_command(update,context):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⚠️ केवल Admin.")
        return
    parsed=parse_schedule_args(list(context.args))
    if not parsed:
        await update.message.reply_text("❌ Format: /scheduleee Biology 10 17:00 60")
        return
    topic,count,hour,minute,timer=parsed
    sid=save_schedule(update.effective_chat.id,update.effective_user.id,topic,count,hour,minute,timer)
    add_schedule_job(context.application,{"id":sid,"chat_id":update.effective_chat.id,"admin_id":update.effective_user.id,"topic":topic,"count":count,"question_count":count,"hour":hour,"minute":minute,"timer":timer,"timer_seconds":timer})
    # Keep one morning-motivation job per chat.
    if study.morning_enabled(update.effective_chat.id) and not any(j.name == f"motivation_{update.effective_chat.id}" for j in context.application.job_queue.jobs()):
        add_motivation_job(context.application,update.effective_chat.id)
    await update.message.reply_text("✅ Daily schedule saved.",parse_mode="Markdown")

async def unschedule_command(update,context):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⚠️ केवल Admin.")
        return
    delete_schedules(update.effective_chat.id,update.effective_user.id)
    for job in context.application.job_queue.jobs():
        if job.name and (
            (job.name.startswith("schedule_") and job.data.get("chat_id")==update.effective_chat.id)
            or (job.name == f"motivation_{update.effective_chat.id}" and not study.morning_enabled(update.effective_chat.id, False))
        ):
            job.schedule_removal()
    await update.message.reply_text("✅ Daily schedule removed.")

def restore_schedules(app):
    rows=get_schedules()
    for row in rows:
        add_schedule_job(app,row)
    chats = {row["chat_id"] for row in rows if study.morning_enabled(row["chat_id"])}
    for chat_id in chats | {r[0] for r in study.run("SELECT chat FROM morning WHERE enabled=1")}:
        add_motivation_job(app,chat_id)

async def pdf_upload(update,context):
    user,doc=update.effective_user,update.effective_message.document
    if user.id not in ADMIN_IDS:return await update.message.reply_text("⚠️ PDF upload केवल Admin कर सकता है.")
    if not doc or not (doc.file_name or "").lower().endswith(".pdf"):return await update.message.reply_text("❌ केवल PDF भेजें.")
    save_pdf(doc.file_id,doc.file_name,user.id);await update.message.reply_text(f"✅ PDF सेव हो गई: {doc.file_name}")

async def pdfs_command(update,context):
    rows=get_pdfs()
    if not rows:return await update.message.reply_text("📚 अभी कोई PDF उपलब्ध नहीं है.")
    for row in rows:await context.bot.send_document(update.effective_chat.id,row["file_id"],caption=f"📄 {row['file_name']}")

def register_handlers(app):
    classroom.install(app)
    study.install(app)
    setup_timers()
    app.add_handler(CommandHandler("timer", timer_command))
    hs=[
      CommandHandler(["start","startee"],start_command),
      CommandHandler(["help","helpee"],start_command),
      CommandHandler("quizee",quiz),
      CommandHandler("assertionee",assertion_reason),
      CommandHandler("scoreee",score_command),
      CommandHandler("resettee",reset_command),
      CommandHandler("chatee",chat_command),
      CommandHandler("audioee",audio_doubt_command),
      CommandHandler("motivationee",motivation_command),
      CommandHandler("winneree",winner_command),
      CommandHandler("mistakeee",mistakes_command),
      CommandHandler("mistakequizee",mistake_quiz_command),
      CommandHandler("teachee",teach_command),
      CommandHandler("vivaee",viva_command),
      CommandHandler("eli10ee",eli10_command),
      CommandHandler("pdfsee",pdfs_command),
      CommandHandler("scheduleee",schedule_command),
      CommandHandler("unscheduleee",unschedule_command),
      CommandHandler("song",song_command)
    ]
    for h in hs:app.add_handler(h)
    app.add_handler(PollAnswerHandler(poll_answer))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS,welcome_new_members))
    app.add_handler(MessageHandler(filters.Document.PDF,pdf_upload))
    app.add_handler(MessageHandler(filters.PHOTO, photo_message))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,text_message))
