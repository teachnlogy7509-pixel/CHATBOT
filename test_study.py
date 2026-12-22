import os
import tempfile
import unittest
from datetime import date
from types import SimpleNamespace as NS
from unittest.mock import patch, Mock, AsyncMock

os.environ.setdefault("TELEGRAM_TOKEN", "123:fake")
os.environ.setdefault("GEMINI_API_KEY", "fake")
import main, study, providers, database, bot


class StudyTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db = patch.object(database, "DB_FILE", tmp.name+"/test.db")
        db.start()
        self.addCleanup(db.stop)
        database.setup_database()
        study.setup()
        self.u = NS(effective_user=NS(id=12, full_name="Test", username="test"),
                    effective_chat=NS(type="private", id=12), message=AsyncMock())
        self.ctx = NS(args=[])

    async def test_attendance_and_level(self):
        for _ in range(2):
            await study.attendance(self.u, self.ctx)
        self.assertEqual(len(study.run("SELECT * FROM attendance")), 1)
        for _ in range(10):
            database.update_score(self.u.effective_user, 4, True)
        await study.level(self.u, self.ctx)
        self.assertIn("Level 2", self.u.message.reply_text.call_args.args[0])

    async def test_week(self):
        database.save_user(self.u.effective_user)
        for d in ("2026-12-20", "2026-12-21", "2026-12-22"):
            study.run("INSERT INTO daily_scores VALUES(12,?,4,1,1)", (d,))
        self.assertEqual(study.rankings(date(2026,12,22))[0]["points"],8)

    @patch.object(study, "ADMIN_IDS", {1})
    async def test_vip(self):
        self.ctx.args=["add","12"]
        await study.membership(self.u,self.ctx)
        self.assertFalse(study.allowed(12))
        self.u.effective_user.id=1
        await study.membership(self.u,self.ctx)
        self.u.effective_user.id=12
        self.ctx.args=["Genetics"]
        with patch.object(bot,"start_set",new=AsyncMock(return_value=True)) as send:
            await study.proquiz(self.u,self.ctx)
            send.assert_awaited_once()
            self.assertEqual(send.await_args.args[-2],5)
        self.u.effective_user.id=1
        self.ctx.args=["remove","12"]
        await study.membership(self.u,self.ctx)
        self.assertFalse(study.allowed(12))

    async def test_schedule(self):
        with patch.dict(os.environ, {}, clear=True):
            def build():
                app=main.Application.builder().token("123:fake").build()
                bot.register_handlers(app)
                bot.restore_schedules(app)
                return app
            self.ctx.application=build()
            for action in ("on","on","off"):
                self.ctx.args=[action]
                await study.daily(self.u,self.ctx)
                jobs=build().job_queue.get_jobs_by_name("motivation_12")
                self.assertEqual(len(jobs),int(action=="on"))

    def test_fallback(self):
        bad,good=Mock(),Mock()
        bad.models.generate_content.side_effect=ValueError()
        good.models.generate_content.return_value.text="second"
        self.assertEqual(providers.generate([bad,good],"hello"),"second")
        with patch.dict(os.environ,{"GROQ_API_KEY":"g","OPENROUTER_API_KEY":"o"},clear=True), patch.object(providers.httpx,"post") as post:
            ok=Mock()
            ok.json.return_value={"choices":[{"message":{"content":"ok"}}]}
            post.side_effect=[providers.httpx.TimeoutException("timeout"),ok]
            self.assertEqual(providers.generate([bad],"hello"),"ok")
            self.assertEqual(post.call_count,2)
            with self.assertRaises(RuntimeError):
                providers.generate([bad],["photo"])
            self.assertEqual(post.call_count,2)
