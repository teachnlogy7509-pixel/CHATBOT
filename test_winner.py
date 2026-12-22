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
        self.u.effective_chat.type="group"
        self.ctx.args=["on"]
        await winner.cardphoto(self.u,self.ctx)
        self.ctx.bot.get_user_profile_photos.side_effect=RuntimeError()
        self.assertIsNone(await winner.portrait(self.ctx.bot,12,user.id))
        self.assertIsNone(await winner.portrait(self.ctx.bot,14,user.id))
        self.ctx.bot.get_user_profile_photos.assert_awaited_once()
        self.ctx.args=["off"]
        await winner.cardphoto(self.u,self.ctx)
        self.assertIsNone(await winner.portrait(self.ctx.bot,12,user.id))
        self.assertEqual(self.ctx.bot.get_user_profile_photos.await_count,2)

    async def test_admin_only(self):
        with patch.object(bot,"ADMIN_IDS",set()):
            await bot.winner_command(self.u,self.ctx)
        self.u.message.reply_photo.assert_not_called()

    async def test_private_upload(self):
        from types import SimpleNamespace as NS
        winner.install(AsyncMockApp())
        user=self.u.effective_user
        source=io.BytesIO()
        Image.new("RGB",(320,440),"red").save(source,"JPEG")
        original=NS(photo=[NS(width=320,file_size=900,file_id="my-id")],from_user=user)
        prompt=AsyncMock()
        prompt.chat.type="private"
        prompt.reply_to_message=original
        query=AsyncMock()
        query.from_user=user
        query.message=prompt
        query.data="student:card"
        self.u.callback_query=query
        self.ctx.bot=AsyncMock()
        with patch.object(winner,"download",return_value=source.getvalue()),patch.object(bot,"solve_image_doubt") as ai:
            await winner.photo_choice(self.u,self.ctx)
            ai.assert_not_called()
            card=prompt.reply_photo.call_args.kwargs["photo"]
            with Image.open(io.BytesIO(card)) as picture:
                self.assertGreater(picture.getpixel((218,296))[0],230)
            self.assertIsNone(await winner.portrait(None,-10,user.id))
            self.u.effective_chat.type="group"
            self.u.effective_chat.id=-10
            self.ctx.args=["upload"]
            await winner.cardphoto(self.u,self.ctx)
            self.assertEqual(await winner.portrait(None,-10,user.id),source.getvalue())
            self.assertIsNone(await winner.portrait(None,-11,user.id))
            original.photo[0].file_id="replacement"
            await winner.photo_choice(self.u,self.ctx)
            self.assertEqual(await winner.portrait(None,-10,user.id),source.getvalue())
            self.assertIsNone(await winner.portrait(None,-11,user.id))
            self.assertEqual(winner.run("SELECT file_id FROM student_photos")[0][0],"replacement")
            self.ctx.args=["off"]
            await winner.cardphoto(self.u,self.ctx)
            self.assertEqual(await winner.portrait(None,-10,user.id),source.getvalue())
            original.photo[0].file_id="invalid"
            with patch.object(winner,"download",return_value=b"invalid"):
                await winner.photo_choice(self.u,self.ctx)
            self.assertEqual(winner.run("SELECT file_id FROM student_photos")[0][0],"replacement")

    async def test_photo_choice(self):
        self.u.message.photo=[1]
        await bot.photo_message(self.u,self.ctx)
        buttons=self.u.message.reply_text.call_args.kwargs["reply_markup"].inline_keyboard[0]
        self.assertEqual([b.callback_data for b in buttons],["student:card","student:doubt"])

    async def test_personal_group_card(self):
        winner.install(AsyncMockApp())
        self.ctx.bot=AsyncMock()
        self.u.effective_chat.type="supergroup"
        self.u.message.sender_chat=None
        self.u.message.reply_to_message.from_user.id=98
        self.u.effective_user.is_bot=False
        winner.run("INSERT INTO student_photos VALUES(98,'other')")
        await winner.cardprofile(self.u,self.ctx)
        self.u.message.reply_photo.assert_not_called()
        self.assertIn("/mycard",self.u.message.reply_text.call_args.args[0])
        winner.run("INSERT INTO student_photos VALUES(12,'self')")
        with patch.object(winner,"download",return_value=b"image") as download, patch.object(winner,"student_image",return_value=b"card"):
            await winner.cardprofile(self.u,self.ctx)
            download.assert_awaited_once_with(self.ctx.bot,"self")
            self.ctx.args=["98"]
            await winner.cardprofile(self.u,self.ctx)
            self.ctx.args=[]
            self.u.message.sender_chat=object()
            await winner.cardprofile(self.u,self.ctx)
            self.u.message.reply_photo.assert_awaited_once()
        self.assertFalse(winner.run("SELECT * FROM shared_photos"))

    async def test_spaced_my_card(self):
        from telegram import Update,Message,Chat,User
        from datetime import datetime
        with patch.dict(os.environ,{},clear=True):
            app=Application.builder().token("123:fake").build()
            bot.register_handlers(app)
        update=Update(1,message=Message(1,datetime.now(),Chat(12,"private"),from_user=User(12,"Student",False),text="/my card"))
        handler=next(h for h in app.handlers[0] if h.check_update(update))
        self.assertIs(handler.callback,winner.mycard)
        await winner.mycard(self.u,self.ctx)
        self.assertIn("Gold Card",self.u.message.reply_text.call_args.args[0])

class AsyncMockApp:
    def add_handler(self,handler):
        pass
