from sqlite3 import Error
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ConversationHandler, ContextTypes
from db import Database
from date_validation import validate_date

class AddConversation:
    TITLE, DATE, DESC, STATUS = range(4)
    __DEADLINE_STATUS = InlineKeyboardMarkup([
        [InlineKeyboardButton("Pending", callback_data='Pending'),
        InlineKeyboardButton("Completed", callback_data='Completed')]
    ])

    def __init__(self, database: Database):
        self.__database = database

    async def entry_point(self, update: Update, _: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text("Let's get started! Please provide a title for your deadline.")
        return self.TITLE

    async def get_title(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        context.user_data['title'] = update.message.text.strip()
        await update.message.reply_text(
            "Great! Now provide the deadline date in this format: 'day-month-year hour:minute' (e.g., 27-02-2025 23:59)."
        )
        return self.DATE

    async def get_date(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        date = update.message.text.strip()
        is_valid_date = validate_date(date)

        if is_valid_date != 'ok':
            await update.message.reply_text(f"Invalid date format. {is_valid_date} Please try again.")
            return self.DATE

        context.user_data['date'] = date
        await update.message.reply_text(
            "Perfect! Would you like to add a description? (optional)\n"
            "You can skip this step by typing /skip_desc."
        )
        return self.DESC

    async def get_desc(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        context.user_data['description'] = update.message.text.strip() or None
        return await self.ask_for_status(update)

    async def skip_desc(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        context.user_data["description"] = None
        return await self.ask_for_status(update)

    async def ask_for_status(self, update: Update):
        await update.message.reply_text("Almost done! Choose the status of your deadline:", reply_markup=self.__DEADLINE_STATUS)
        return self.STATUS

    async def query_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        telegram_id = update.effective_user.id
        await query.answer()
        context.user_data['status'] = query.data

        try:
            user = self.__database.save_user(telegram_id)
            context.user_data['telegram_id'] = int(user['user']['telegram_id'])
            self.__database.save_deadline(context.user_data)

            await query.edit_message_text(
            f"✅ Success! Your deadline '{context.user_data['title']}' with "
            f"description '{context.user_data.get('description', 'No description')}' "
            f"has been saved as '{context.user_data['status']}'."
            )

            context.user_data.clear()
            return ConversationHandler.END
        except Error as e:
            await query.edit_message_text(f"❌ Failed to save your deadline. Details: {e}")
            context.user_data.clear()
            return ConversationHandler.END

    async def cancel(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text("❌ Action canceled. Type /help if you need assistance.")
        context.user_data.clear()
        return ConversationHandler.END