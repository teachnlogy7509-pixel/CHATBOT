"""Render the current chat's first-place card in memory."""
from io import BytesIO
import asyncio
import logging
import unicodedata
from datetime import datetime

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import CommandHandler, CallbackQueryHandler, MessageHandler, filters
from study import IST, run

log = logging.getLogger(__name__)


def install(app):
    run("""CREATE TABLE IF NOT EXISTS card_consent(
        chat INTEGER, uid INTEGER, PRIMARY KEY(chat,uid))""")
    run("CREATE TABLE IF NOT EXISTS student_photos(uid INTEGER PRIMARY KEY,file_id TEXT NOT NULL)")
    run("CREATE TABLE IF NOT EXISTS shared_photos(chat INTEGER,uid INTEGER,PRIMARY KEY(chat,uid))")
    app.add_handler(CommandHandler("mycard",mycard))
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & filters.Regex(r"(?i)^/my\s+card\s*$"),mycard))
    app.add_handler(CommandHandler("cardprofile",cardprofile))
    app.add_handler(CommandHandler("changephoto",changephoto))
    app.add_handler(CallbackQueryHandler(photo_choice,pattern=r"^student:(card|doubt)$"))
    app.add_handler(CommandHandler("cardphoto", cardphoto))


async def choose_photo(message):
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("👑 मेरा Gold Card", callback_data="student:card"),
        InlineKeyboardButton("📚 AI Doubt", callback_data="student:doubt")
    ]])
    await message.reply_text(
        "इस फोटो से क्या करना है? Gold Card के लिए सिर्फ अपनी फोटो चुनें। "
        "नई फोटो पुरानी की जगह लेगी। जिन ग्रुप में आपने अपलोड वाली फोटो चुनी है, वहाँ अगले विजेता कार्ड पर भी यही फोटो आएगी।",
        reply_markup=keyboard, do_quote=True)


async def photo_choice(update, context):
    query = update.callback_query
    prompt = query.message
    original = getattr(prompt,"reply_to_message",None)
    user = query.from_user
    if (not original or prompt.chat.type!="private" or not original.photo
            or not original.from_user or original.from_user.id != user.id):
        return await query.answer("कृपया अपनी फोटो दोबारा DM करें।",show_alert=True)
    await query.answer()
    await query.edit_message_text("⏳ तैयार हो रहा है…")
    try:
        if query.data == "student:doubt":
            from bot import solve_photo
            await solve_photo(original,context,prompt)
            return
        size = min(original.photo,key=lambda p:abs(p.width-480))
        if (size.file_size or 0)>2_000_000:
            return await prompt.edit_text("कृपया छोटी फोटो भेजें।")
        data = await download(context.bot,size.file_id)
        card = await student_image(user,data)
        run("INSERT OR REPLACE INTO student_photos VALUES(?,?)",(user.id,size.file_id))
        await prompt.edit_text("✅ फोटो सेव हुई। /mycard से फिर देखें। /changephoto से बदलें। "
                               "अपना फोटो कार्ड ग्रुप में दिखाने के लिए वहाँ /cardprofile भेजें।")
        await prompt.reply_photo(photo=card,caption="👑 "+display_name(user.full_name)+" • NEET Student")
    except Exception:
        log.warning("Unable to deliver private card")
        await prompt.edit_text("कार्ड नहीं भेज पाया। /mycard आज़माएँ या फोटो दोबारा भेजें।")


async def download(bot, file_id):
    file = await bot.get_file(file_id)
    return await file.download_as_bytearray()


async def student_image(user,data):
    from database import save_user
    save_user(user)
    row=dict(run("SELECT name,total_score,correct,attempted,xp FROM users WHERE user_id=?",(user.id,))[0])
    return await asyncio.to_thread(render,row,data,True)


async def mycard(update,context):
    if update.effective_chat.type != "private":
        return await update.message.reply_text("फोटो के लिए बॉट को DM में /mycard भेजें। अपना कार्ड यहाँ दिखाने के लिए /cardprofile भेजें।")
    await show_student_card(update,context,private=True)


async def cardprofile(update,context):
    if update.effective_chat.type not in ("group","supergroup"):
        return await update.message.reply_text("अपना कार्ड यहाँ /mycard से देखें। ग्रुप में दिखाने के लिए वहाँ /cardprofile भेजें।")
    if not update.effective_user or update.message.sender_chat or update.effective_user.is_bot:
        return await update.message.reply_text("अपनी निजी Telegram प्रोफ़ाइल से /cardprofile भेजें।")
    if context.args:
        return await update.message.reply_text("अपना कार्ड दिखाने के लिए सिर्फ /cardprofile भेजें।")
    await show_student_card(update,context,private=False)


async def show_student_card(update,context,private):
    user=update.effective_user
    rows=run("SELECT file_id FROM student_photos WHERE uid=?",(user.id,))
    if not rows:
        if private:
            return await update.message.reply_text(
                "📸 इसी चैट में अपनी फोटो भेजें और 👑 मेरा Gold Card चुनें। "
                "फिर जिस ग्रुप में अपनी फोटो, नाम और कुल स्कोर दिखाना हो, वहाँ /cardprofile भेजें।")
        return await update.message.reply_text(
            "पहले बॉट के DM में /mycard भेजकर फोटो लगाएँ। फिर यहाँ /cardprofile भेजें।")
    try:
        data=await download(context.bot,rows[0][0])
        card=await student_image(user,data)
        caption="👑 "+display_name(user.full_name)+" • NEET Student"
        if private:
            caption+="\nनई फोटो के लिए /changephoto भेजें। ग्रुप में अपना कार्ड दिखाने के लिए /cardprofile भेजें।"
        await update.message.reply_photo(photo=card,caption=caption)
    except Exception:
        await update.message.reply_text("कार्ड नहीं बन पाया। बॉट के DM में /mycard भेजकर फोटो फिर से लगाएँ।")


async def changephoto(update,context):
    await update.message.reply_text(
        "बॉट की निजी चैट में नई फोटो भेजकर 👑 मेरा Gold Card चुनें। "
        "तब तक पुरानी फोटो रहेगी। /mycard से अपना कार्ड देखें।")


async def cardphoto(update, context):
    if context.args == ["change"] or update.effective_chat.type == "private":
        return await changephoto(update,context)
    args = (update.effective_chat.id, update.effective_user.id)
    if context.args == ["upload"]:
        if not run("SELECT 1 FROM student_photos WHERE uid=?", (args[1],)):
            return await changephoto(update,context)
        run("DELETE FROM card_consent WHERE chat=? AND uid=?",args)
        run("INSERT OR IGNORE INTO shared_photos VALUES(?,?)",args)
    elif context.args in (["on"],["profile"]):
        run("DELETE FROM shared_photos WHERE chat=? AND uid=?",args)
        run("INSERT OR IGNORE INTO card_consent VALUES(?,?)",args)
    shared = run("SELECT 1 FROM shared_photos WHERE chat=? AND uid=?",args)
    profile = run("SELECT 1 FROM card_consent WHERE chat=? AND uid=?",args)
    status = "अपलोड की गई फोटो" if shared else "Telegram प्रोफ़ाइल" if profile else "अभी फोटो नहीं चुनी है"
    await update.message.reply_text("इस ग्रुप के विजेता कार्ड की फोटो: "+status+
        "\n/cardphoto upload • DM वाली फोटो और आगे उसके बदलाव"+
        "\n/cardphoto profile • Telegram प्रोफ़ाइल\n/changephoto • फोटो बदलें")


async def portrait(bot, chat, uid):
    shared = run("""SELECT file_id FROM student_photos JOIN shared_photos USING(uid)
                    WHERE chat=? AND uid=?""",(chat,uid))
    if shared:
        try:
            return await download(bot,shared[0][0])
        except Exception:
            return None
    if not run("SELECT 1 FROM card_consent WHERE chat=? AND uid=?",(chat,uid)):
        return None
    try:
        photos = await bot.get_user_profile_photos(uid,limit=1)
        if photos.photos:
            size = min(photos.photos[0],key=lambda p:abs(p.width-320))
            if (size.file_size or 0) <= 2_000_000:
                file = await bot.get_file(size.file_id)
                return await file.download_as_bytearray()
    except Exception:
        log.info("Profile photo unavailable, using monogram.")
    return None


def display_name(value):
    return " ".join("".join(ch for ch in value if not unicodedata.category(ch).startswith("C")).split())[:65] or "Winner"


def render(row, photo=None, student=False):
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    image = Image.new("RGB",(1120,680),"#090e15")
    d = ImageDraw.Draw(image)
    gold, ivory, muted = "#efc676","#fff2cf","#b7bcc6"
    def font(size,hindi=False):
        paths = (["/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"] if hindi else
                 ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf","DejaVuSans-Bold.ttf"])
        for path in paths:
            try:
                return ImageFont.truetype(path,size)
            except OSError:
                pass
        return ImageFont.load_default(size=size)

    def label(x,y,s,size,color=ivory,anchor="lm",width=1000,hindi=False):
        f=font(size,hindi)
        while d.textlength(s,font=f)>width and size>20:
            size-=2
            f=font(size,hindi)
        if d.textlength(s,font=f)>width:
            while s and d.textlength(s+"...",font=f)>width:
                s=s[:-1]
            s+="..."
        d.text((x,y),s,font=f,fill=color,anchor=anchor)

    for y in range(680):
        v=round(12*(1-y/680))
        d.line((0,y,1120,y),fill=(9+v,14+v,21+v))
    for r in range(147,350,6):
        d.arc((219-r,297-r,219+r,297+r),-58,58,fill="#36322a")
    for pad,c,w in [(13,gold,3),(23,"#79633e",1)]:
        d.rounded_rectangle((pad,pad,1119-pad,679-pad),32,outline=c,width=w)
    for y in (115,476,598):
        d.line((58,y,1062,y),fill="#78623d",width=2)
    label(62,71,"R A T H O D   /   N E E T",28,gold)
    label(1058,71,"STUDENT   ID   •   GOLD" if student else "WINNER   ID   •   GOLD",23,ivory,"rm")
    for r,col in [(137,"#785528"),(132,ivory),(128,gold),(122,"#10171e")]:
        d.ellipse((218-r,296-r,218+r,296+r),fill=col)
    name=display_name(row["name"])
    hindi=any("\u0900"<=ch<="\u097f" for ch in name)
    if hindi and not isinstance(getattr(font(32,True),"path",None),str):
        name="NEET Student" if student else "NEET Champion"
    initials="".join(part[0] for part in name.split()[:2]).upper()
    label(218,293,initials,80,gold,"mm",170,hindi)
    if photo:
        try:
            with Image.open(BytesIO(photo)) as src:
                if student and src.width*src.height>4000000:
                    raise ValueError("Photo too large")
                if src.width*src.height<=4000000:
                    pic=ImageOps.fit(src.convert("RGB"),(242,242))
                    mask=Image.new("L",pic.size)
                    ImageDraw.Draw(mask).ellipse((0,0,241,241),fill=255)
                    image.paste(pic,(97,175),mask)
        except (OSError,ValueError,Image.DecompressionBombError):
            if student:
                raise
    d.polygon([(174,163),(166,125),(192,143),(218,113),(244,143),(270,125),(262,163)],fill=gold)
    d.rounded_rectangle((119,402,317,450),22,fill=gold)
    label(218,426,f"LVL {1+row['xp']//100}" if student else "RANK  01",25,"#131719","mm")
    label(435,181,"S T U D E N T   P R O F I L E" if student else "C H A T   C H A M P I O N",23,gold)
    label(435,259,name,60,ivory,width=612,hindi=hindi)
    label(435,363,str(row["total_score"]),76,gold,width=340)
    label(435,431,"TOTAL POINTS",19,muted)
    for x in (392,729):
        d.line((x,502,x,572),fill="#594c37",width=2)
    attempts=row["attempted"]
    hits=row["correct"]
    for x,metric,val in [(66,"CORRECT",str(hits)),(427,"ATTEMPTS",str(attempts)),(765,"ACCURACY",f"{100*hits/max(1,attempts):.1f}%")]:
        label(x,516,metric,18,muted)
        label(x,558,val,35,ivory)
    label(62,627,"NEET STUDY CLUB    /    ALL TIME",18,gold)
    label(1056,627,datetime.now(IST).strftime("%d %b %Y").upper(),19,muted,"rm")
    out=BytesIO()
    image.save(out,"JPEG",quality=94,subsampling=0)
    return out.getvalue()


async def announce(update,context,rows):
    lines=[f"{i}. {display_name(r['name'])} — {r['total_score']} अंक" for i,r in enumerate(rows,1)]
    caption="🏆 इस चैट के विजेता • शाबाश!\n"+"\n".join(lines)
    try:
        photo=await portrait(context.bot,update.effective_chat.id,rows[0]["uid"])
        card=await asyncio.to_thread(render,dict(rows[0]),photo)
        await update.message.reply_photo(photo=card,caption=caption)
    except Exception:
        log.warning("Winner card unavailable, sending scores.")
        await update.message.reply_text(caption)
