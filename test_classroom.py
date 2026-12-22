import test_study
import classroom as room
import bot
import database as db
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock,patch
from datetime import datetime,timedelta


class ClassroomTests(IsolatedAsyncioTestCase):
    def setUp(self):
        test_study.StudyTests.setUp(self)
        room.setup()
        bot.setup_timers()
        self.u.effective_message=self.u.message
        self.u.message.reply_to_message=None
        self.ctx.bot=AsyncMock()
        self.ctx.application=NS(bot_data={"gemini_client":[]})

    async def test_no_dm_no_duplicate_isolation(self):
        db.save_poll("p",-1,1,"Test",0,"why")
        self.u.poll_answer=NS(poll_id="p",user=self.u.effective_user,option_ids=[0])
        for _ in range(2):
            await bot.poll_answer(self.u,self.ctx)
        self.ctx.bot.send_message.assert_not_called()
        self.assertEqual(room.ranking(-1)[0]["total_score"],4)
        self.assertFalse(room.ranking(-2))
        room.backup()
        with room.sqlite3.connect(db.DB_FILE+".backup") as copy:
            self.assertEqual(copy.execute("SELECT count(*) FROM results").fetchone()[0],1)

    async def test_explain(self):
        db.save_poll("eight",12,1,"Cell",1,"why")
        room.remember(12,"eight",8,["A","B","C","D"])
        self.u.message.text="8 num ka que samjha do"
        with patch.object(room,"ask_gemini",return_value="detail") as ai:
            for _ in range(2):
                await bot.text_message(self.u,self.ctx)
            ai.assert_called_once()
            self.assertIn("detail",self.u.message.reply_text.call_args.args[0])
            self.u.effective_chat.id=13
            await room.explain(self.u,self.ctx,8)
            ai.assert_called_once()
            self.assertNotIn("detail",self.u.message.reply_text.call_args.args[0])

    async def test_ncert(self):
        self.ctx.args=["high","Genetics","1"]
        self.ctx.bot.send_poll.return_value=NS(poll=NS(id="abc"))
        q=dict(question="Q",options=list("abcd"),correct_option=0,explanation="E")
        with patch.object(bot,"create_question",return_value=q) as create:
            self.ctx.application.job_queue=NS(run_once=lambda fn, **kw: setattr(self.ctx,"job",NS(data=kw["data"])))
            await room.ncert(self.u,self.ctx)
            await bot.quiz_step(self.ctx)
            self.assertIn("High-level",create.call_args.args[1])
            sent=self.ctx.bot.send_poll.call_args.kwargs
            self.assertTrue(sent["question"].startswith("Q1."))
            self.assertNotIn("explanation",sent)

    @patch.object(room,"ADMIN_IDS",{12})
    async def test_renew(self):
        due=datetime.now(room.IST)+timedelta(hours=8)
        self.ctx.args=due.strftime("%d-%m-%Y %H:%M").split()
        await room.renew(self.u,self.ctx)
        for _ in range(2):
            await room.remind(self.ctx)
        self.ctx.bot.send_message.assert_awaited_once()
        self.ctx.args=["off"]
        await room.renew(self.u,self.ctx)
        self.assertFalse(room.run("SELECT * FROM renewal"))

    @patch.object(room,"ADMIN_IDS",{12})
    async def test_auto_renew(self):
        with patch.object(room,"datetime",wraps=datetime) as clock:
            start=datetime.now(room.IST)
            clock.now.return_value=start
            await room.remind(self.ctx)
            room.setup()
            clock.now.return_value=start+timedelta(hours=71)
            await room.remind(self.ctx)
            self.ctx.bot.send_message.assert_not_awaited()
            for days in (3,3,6):
                clock.now.return_value=start+timedelta(days=days)
                await room.remind(self.ctx)
            send=self.ctx.bot.send_message
            self.assertEqual(send.await_count,2)
            self.assertEqual(send.call_args.args[0],12)
            self.assertEqual(send.call_args.kwargs["reply_markup"].inline_keyboard[0][0].url,room.BILLING)
            self.ctx.args=["off"]
            await room.renew(self.u,self.ctx)
            room.setup()
            clock.now.return_value=start+timedelta(days=10)
            await room.remind(self.ctx)
            self.assertEqual(send.await_count,2)
