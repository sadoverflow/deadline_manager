from sqlite3 import Error
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ConversationHandler, ContextTypes
from db import Database
from date_validation import validate_date
from typing import Optional

class UpdateConversation:
    EDIT, VALUE = range(2)
    
    _DEADLINE_FIELDS = [
        [
            InlineKeyboardButton(text, callback_data=data)
            for text, data in [
                ("Title", "title"),
                ("Date", "date"),
                ("Description", "description"),
                ("Status", "status"),
            ]
        ]
    ]

    def __init__(self, database: Database) -> None:
        self.__database = database

    async def entry_points(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        args = context.args
        
        if not self.__is_valid_args_format(args):
            await update.message.reply_text("❗ You must provide the ID of the deadline you want to update.\nExample: /update 1")
            return ConversationHandler.END

        deadline_id = int(args[0])

        if not self.__database.deadline_exists(deadline_id):
            await update.message.reply_text("No deadline with this ID.")
            return ConversationHandler.END
        
        deadline = self.__database.get_deadline(deadline_id)
        if deadline['telegram_id'] != update.effective_user.id:
            await update.message.reply_text("You have no permission to update")
            return ConversationHandler.END

        context.user_data['deadline_id'] = deadline_id
        await update.message.reply_text(
            "🔄 Choose the field you want to update:",
            reply_markup=InlineKeyboardMarkup(self._DEADLINE_FIELDS)
        )
        return self.EDIT

    async def query_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        query = update.callback_query
        await query.answer()
        
        field = query.data
        context.user_data["field"] = field
        
        await query.edit_message_text(
            text=f"✏️ You chose to update **{field}**.\nPlease provide the new value.",
            reply_markup=None,
        )
        return self.VALUE

    async def update_deadline(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        new_value = update.message.text
        field = context.user_data["field"]
        if field == "date" and not await self.__validate_date(new_value, update):
            return self.VALUE
        if field == "status" and not await self.__validate_status(new_value, update):
            return self.VALUE
        
        try:
            deadline_id = context.user_data['deadline_id']
            self.__database.update(deadline_id, field, new_value)
            await update.message.reply_text(f"✅ Success! The deadline has been updated.\nNew {field}: {new_value}")
            context.user_data.clear()
            return ConversationHandler.END
        except Error as e:
            await update.message.reply_text(f"❌ Oops! Something went wrong while updating the deadline.\nDetails: {e}\nPlease try again later.")
            return ConversationHandler.END

    async def cancel(self, update: Update, _: ContextTypes.DEFAULT_TYPE) -> int:
        await update.message.reply_text("❌ Action canceled.\nIf you need help or want to start again, type /help.")
        return ConversationHandler.END

    # Helper functions
    def __is_valid_args_format(self, args: Optional[list]) -> bool:
        return args and len(args) == 1 and args[0].isdigit()

    async def __validate_date(self, date_str: str, update: Update) -> bool:
        if validate_date(date_str) == "ok":
            return True
        await update.message.reply_text("📅 Invalid date format.\nPlease use the format: day-month-year hour:minute\nExample: 27-02-2025 23:59")
        return False

    async def __validate_status(self, status: str, update: Update) -> bool:
        if status in ('Pending', 'Completed'):
            return True
        await update.message.reply_text("Invalid status.\n You can only set status to 'Pending' or 'Completed'")
        return False