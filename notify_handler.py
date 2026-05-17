from sqlite3 import Error
import datetime
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ContextTypes, ConversationHandler
from db import Database
from date_validation import is_due, validate_date, validate_time

class NotificationConversation:
    DAYS, TIME = range(2)

    __TIME_BEFORE_DEADLINE = InlineKeyboardMarkup([
        [InlineKeyboardButton("1 day", callback_data='day_1'),
         InlineKeyboardButton("3 days", callback_data='day_3'),
         InlineKeyboardButton("1 week", callback_data='day_7')],
        [InlineKeyboardButton("12 hours", callback_data='hour_12'),
         InlineKeyboardButton("6 hours", callback_data='hour_6'),
         InlineKeyboardButton("1 hour", callback_data='hour_1')],
        [InlineKeyboardButton("30 minutes", callback_data='minute_30')]
    ])

    def __init__(self, database: Database):
        self.__database = database

    def remove_job_for_deadline(self, name: str, context: ContextTypes.DEFAULT_TYPE) -> bool:
        jobs = context.job_queue.get_jobs_by_name(name)
        if jobs:
            jobs[0].schedule_removal()
            return True
        return False


    async def stop_notify(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        args = context.args
        if not args or len(args) != 1 or not args[0].isdigit():
            await update.message.reply_text("❗ Please provide a valid ID. Example: /stop_notify 1")
            return
        
        deadline_id = int(args[0])
        if not self.__database.deadline_exists(deadline_id):
            await update.message.reply_text("No deadline found with this ID.")
            return
        
        deadline = self.__database.get_deadline(deadline_id)
        if deadline['telegram_id'] != update.effective_user.id:
            await update.message.reply_text('You have no permission')
            return

        job_removed = self.remove_job_for_deadline(f"{update.effective_chat.id}_{deadline_id}", context)
        
        if job_removed:
            self.__database.reset_notifications(deadline_id)
            await update.message.reply_text("✅ Notification successfully canceled!")
        else:
            await update.message.reply_text("ℹ️ No active notifications found for this deadline.")

    async def notify(self, context: ContextTypes.DEFAULT_TYPE):
        data = context.job.data  
        chat_id = context.job.chat_id
        deadline_id = data['deadline_id']
        deadline = self.__database.get_deadline(deadline_id)

        title = deadline['title']
        date = deadline['date']
        metric = deadline['before_deadline']
        is_notify = deadline["is_notify"]

        is_valid_date = validate_date(date)
        if is_valid_date != "ok":
            context.job.schedule_removal()
            await context.bot.send_message(chat_id=chat_id, text="Notification is removed because deadline is expired")
            return

        if is_notify and is_due(date=date, metric=metric):
            await context.bot.send_message(
                chat_id=chat_id, 
                text=f"⏰ Reminder: Your deadline for *{title}* is approaching! 📅"
                )

    async def entry_point(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        args = context.args
        if not args or len(args) != 1 or not args[0].isdigit():
            await update.message.reply_text("❗Please provide a valid deadline ID.\nExample: /notify 1")
            return ConversationHandler.END

        deadline_id = int(args[0])
        if not self.__database.deadline_exists(deadline_id):
            await update.message.reply_text("No deadline found with this ID.")
            return ConversationHandler.END
        
        deadline = self.__database.get_deadline(deadline_id)
        if deadline['telegram_id'] != update.effective_user.id:
            await update.message.reply_text('You have no permission')
            return ConversationHandler.END
        
        if deadline['status'] == "Completed":
            await update.message.reply_text('You cannot set notification for completed deadline.\n In order to set notification you need to update deadline status by using command /update [id]')
            return ConversationHandler.END

        is_valid_date = validate_date(deadline['date'])
        if is_valid_date != "ok":
            await update.message.reply_text(is_valid_date)
            return ConversationHandler.END
        

        context.user_data['deadline_id'] = deadline_id
        await update.message.reply_text(
            "🕒 Choose when you'd like to be notified before the deadline:",
            reply_markup=self.__TIME_BEFORE_DEADLINE
        )
        return self.DAYS

    async def query_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()

        before_deadline = query.data
        context.user_data["before_deadline"] = before_deadline
        time_unit, value = before_deadline.split('_')

        await query.edit_message_text(
            text=f"You've chosen to be notified *{value} {time_unit}* before the deadline.\n"
                 "⏳ Please specify the time of the day you'd like to receive the notification (HH:MM format)."
        )
        return self.TIME

    async def get_time(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        time = update.message.text.strip()
        if not validate_time(time):
            await update.message.reply_text("❌ Invalid time format. Please use 'HH:MM' (e.g., 23:59).")
            return self.TIME
        
        try:
            before_deadline = context.user_data["before_deadline"]
            deadline_id = context.user_data['deadline_id']
            self.__database.update(deadline_id, "is_notify", '1')
            self.__database.update(deadline_id, "before_deadline", before_deadline)

            await self.set_notification(update, context, deadline_id, time)
            context.user_data.clear()
            return ConversationHandler.END
        except Error as e:
            await update.message.reply_text(f"❌ Error saving notification. Details: {e}")
            return ConversationHandler.END

    async def set_notification(self, update: Update, context: ContextTypes.DEFAULT_TYPE, deadline_id: int, time: str):
        chat_id = update.effective_chat.id
        job_name = f"{chat_id}_{deadline_id}"
        hour, minute = map(int, time.split(':'))

        if context.job_queue.get_jobs_by_name(job_name):
            await update.message.reply_text("ℹ️ A notification is already set for this deadline.")
            return 
        
        hour = (hour + 1) % 24

        context.job_queue.run_daily(
            self.notify, 
            time=datetime.time(hour, minute),
            chat_id=chat_id, 
            name=job_name, 
            data={"deadline_id": deadline_id}
        )

        await update.message.reply_text(f"✅ Notification set for {time} every day")

    async def cancel(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text("❌ Action canceled. Type /help if you need assistance.")
        context.user_data.clear()
        return ConversationHandler.END