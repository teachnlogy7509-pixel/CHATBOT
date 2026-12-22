import test_study, unittest
from unittest.mock import patch, AsyncMock
import bot

class TimerTests(unittest.IsolatedAsyncioTestCase):
    setUp = test_study.StudyTests.setUp
    async def test_timer(self):
        bot.setup_timers()
        bot.classroom.setup()
        self.ctx.bot=AsyncMock()
        self.ctx.application=type("App",(),{"bot_data":{"gemini_client":None}})()
        q=dict(question="Q",assertion="A",reason="R",options=list("abcd"),correct_option=0,explanation="E")
        with patch.object(bot,"create_question",return_value=q), patch.object(bot,"save_poll"):
            self.ctx.bot.send_poll.side_effect=[type("Msg",(),{"poll":type("Poll",(),{"id":str(i)})()})() for i in range(12)]
            for args,want in [(["on","15"],15),(["on"],60),(["on","30"],30),(["off"],None)]:
                self.ctx.args=args
                await bot.timer_command(self.u,self.ctx)
                bot.setup_timers()
                self.assertEqual(bot.poll_seconds(99,15),15)
                for mode in ("mcq","assertion-reason"):
                    await bot.send_poll_logic(self.u,self.ctx,"Bio",mode,60)
                    self.assertEqual(self.ctx.bot.send_poll.call_args.kwargs.get("open_period"),want)
                self.ctx.job=type("Job",(),{"data":dict(chat_id=12,count=1,topic="Bio",timer=15,admin_id=1)})()
                await bot.scheduled_quiz_job(self.ctx)
                self.assertEqual(self.ctx.bot.send_poll.call_args.kwargs.get("open_period"),want)
        self.u.effective_chat.type="group"
        self.ctx.args=["on"]
        with patch.object(bot,"ADMIN_IDS",set()):
            await bot.timer_command(self.u,self.ctx)
            self.assertIsNone(bot.poll_seconds(12,15))

    async def test_long_sets(self):
        from types import SimpleNamespace as NS
        bot.setup_timers()
        bot.classroom.setup()
        self.ctx.bot=AsyncMock()
        self.ctx.application=NS(bot_data={"gemini_client":None})
        self.ctx.args=["15"]
        await bot.timer_command(self.u,self.ctx)
        counter=iter(range(200))
        async def send(**kwargs):
            return NS(poll=NS(id=str(next(counter))))
        self.ctx.bot.send_poll.side_effect=send
        q=dict(question="Q",assertion="A",reason="R",options=list("abcd"),correct_option=0,explanation="E")
        with patch.object(bot,"create_question",return_value=q), patch.object(bot.study,"allowed",return_value=True):
            for fun,n in [(bot.quiz,30),(bot.classroom.ncert,40),(bot.study.proquiz,40),(bot.assertion_reason,50)]:
                self.ctx.args=["Biology",str(n)]
                self.ctx.bot.send_poll.reset_mock()
                await fun(self.u,self.ctx)
                self.assertEqual(self.ctx.bot.send_poll.await_count,n)
                last=self.ctx.bot.send_poll.call_args.kwargs
                self.assertEqual(last["open_period"],15)
                self.assertTrue(last["question"].startswith(f"Q{n}."))

    async def test_flood_wait(self):
        sender=AsyncMock()
        sender.send_poll.side_effect=[bot.RetryAfter(2),"ok"]
        with patch.object(bot.asyncio,"sleep",new=AsyncMock()) as sleep:
            self.assertEqual(await bot.deliver_poll(sender,{}),"ok")
            sleep.assert_awaited_once_with(3)
