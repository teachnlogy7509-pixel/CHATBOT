import io
import os
import unittest
from unittest.mock import AsyncMock,patch
from PIL import Image
import test_study
import bot,commands,winner,classroom
from telegram.ext import Application,CommandHandler


class WinnerTests(unittest.IsolatedAsyncioTestCase):
    setUp = test_study.StudyTests.setUp

    async def test_menu(self):
        with patch.dict(os.environ,{},clear=True):
            app=Application.builder().token("123:fake").build()
            bot.register_handlers(app)
        handlers={key for h in app.handlers[0] if isinstance(h,CommandHandler) for key in h.commands}
        self.assertEqual(handlers,{c.command for c in commands.MENU})
        self.assertFalse(any(key.endswith("ee") for key in handlers))
        self.assertTrue(all(len(c.description)<=256 for c in commands.MENU))
        stub=AsyncMock()
        await commands.publish(stub)
        stub.bot.set_my_commands.assert_awaited_once_with(commands.MENU)

    async def test_card(self):
        winner.install(AsyncMockApp())
        classroom.setup()
        self.ctx.bot=AsyncMock()
        user=self.u.effective_user
        bot.update_score(user,4,True,"pid",12)
        with patch.object(bot,"ADMIN_IDS",{12}):
            await bot.winner_command(self.u,self.ctx)
        self.ctx.bot.get_user_profile_photos.assert_not_called()
        args=self.u.message.reply_photo.call_args.kwargs
        self.assertIn("Test",args["caption"])
        with Image.open(io.BytesIO(args["photo"])) as image:
            self.assertEqual(image.size,(1120,680))
        self.ctx.args=["on"]
        await winner.cardphoto(self.u,self.ctx)
        self.ctx.bot.get_user_profile_photos.side_effect=RuntimeError()
        self.assertIsNone(await winner.portrait(self.ctx.bot,12,user.id))
        self.assertIsNone(await winner.portrait(self.ctx.bot,14,user.id))
        self.ctx.bot.get_user_profile_photos.assert_awaited_once()
        self.ctx.args=["off"]
        await winner.cardphoto(self.u,self.ctx)
        self.assertIsNone(await winner.portrait(self.ctx.bot,12,user.id))
        self.ctx.bot.get_user_profile_photos.assert_awaited_once()

    async def test_admin_only(self):
        with patch.object(bot,"ADMIN_IDS",set()):
            await bot.winner_command(self.u,self.ctx)
        self.u.message.reply_photo.assert_not_called()

class AsyncMockApp:
    def add_handler(self,handler):
        pass
