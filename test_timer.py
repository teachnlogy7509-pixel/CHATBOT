import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch
import test_study
import bot


class TimerTests(unittest.IsolatedAsyncioTestCase):
    setUp = test_study.StudyTests.setUp

    def prepare(self):
        bot.setup_timers()
        bot.classroom.setup()
        self.ctx.bot=AsyncMock()
        self.pending=[]
        self.clock=0
        self.times=[]
        def enqueue(fn,when,data,**kwargs):
            self.pending.append((when,fn,data))
        self.ctx.application=NS(bot_data={"gemini_client":None},job_queue=NS(run_once=enqueue))
        async def send(**kwargs):
            self.times.append(self.clock)
            return NS(poll=NS(id=str(len(self.times))))
        self.ctx.bot.send_poll.side_effect=send
        self.q=dict(question="Q",assertion="A",reason="R",options=list("abcd"),correct_option=0,explanation="E")

    async def step(self):
        delay,fn,state=self.pending.pop(0)
        self.clock+=delay
        self.ctx.job=NS(data=state)
        await fn(self.ctx)

    async def drain(self):
        while self.pending:
            await self.step()

    async def test_timer(self):
        self.prepare()
        with patch.object(bot,"create_question",return_value=self.q):
            for args,want in [(["on","15"],15),(["on"],60),(["on","30"],30),(["off"],None)]:
                self.ctx.args=args
                await bot.timer_command(self.u,self.ctx)
                bot.setup_timers()
                self.assertEqual(bot.poll_seconds(99,15),15)
                self.ctx.job=NS(data=dict(chat_id=12,count=2,topic="Bio",timer=15,admin_id=1))
                await bot.scheduled_quiz_job(self.ctx)
                await self.drain()
                self.assertEqual(self.ctx.bot.send_poll.call_args.kwargs.get("open_period"),want)
                self.assertAlmostEqual(self.times[-1]-self.times[-2],want or 30)
        self.u.effective_chat.type="group"
        self.ctx.args=["on"]
        with patch.object(bot,"ADMIN_IDS",set()):
            await bot.timer_command(self.u,self.ctx)
            self.assertIsNone(bot.poll_seconds(12,15))

    async def test_long_sets(self):
        self.prepare()
        self.ctx.args=["15"]
        await bot.timer_command(self.u,self.ctx)
        with patch.object(bot,"create_question",return_value=self.q),patch.object(bot.study,"allowed",return_value=True):
            for fun,n in [(bot.quiz,30),(bot.classroom.ncert,40),(bot.study.proquiz,40),(bot.assertion_reason,50)]:
                self.ctx.args=["Biology",str(n)]
                self.times_before=len(self.times)
                await fun(self.u,self.ctx)
                await self.drain()
                times=self.times[self.times_before:]
                self.assertEqual(len(times),n)
                for a,b in zip(times,times[1:]):
                    self.assertAlmostEqual(b-a,15)
                self.assertTrue(self.ctx.bot.send_poll.call_args.kwargs["question"].startswith(f"Q{n}."))

    async def test_fifth_question_retry(self):
        self.prepare()
        self.ctx.args=["Biology","5","15"]
        with patch.object(bot,"create_question",side_effect=[self.q]*4+[RuntimeError(),self.q]):
            await bot.quiz(self.u,self.ctx)
            await self.step()
            await bot.quiz(self.u,self.ctx)
            self.assertEqual(len(self.pending),1)
            await self.drain()
        self.assertEqual(len(self.times),5)
        self.assertAlmostEqual(self.times[-1]-self.times[-2],20)
        self.assertTrue(self.ctx.bot.send_poll.call_args.kwargs["question"].startswith("Q5."))
        self.assertFalse(self.ctx.application.bot_data["active_quizzes"])

    async def test_failed_generation(self):
        self.prepare()
        self.ctx.args=["Biology","5"]
        with patch.object(bot,"create_question",side_effect=[self.q]*4+[RuntimeError()]*3):
            await bot.quiz(self.u,self.ctx)
            await self.drain()
        self.assertIn("4/5",self.ctx.bot.send_message.call_args.args[1])
        self.assertFalse(self.ctx.application.bot_data["active_quizzes"])

    async def test_flood_wait(self):
        sender=AsyncMock()
        sender.send_poll.side_effect=[bot.RetryAfter(2),"ok"]
        with patch.object(bot.asyncio,"sleep",new=AsyncMock()) as sleep:
            self.assertEqual(await bot.deliver_poll(sender,{}),"ok")
            sleep.assert_awaited_once_with(3)
