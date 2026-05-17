import os
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    Application, 
    CommandHandler, 
    ConversationHandler,
    MessageHandler, 
    CallbackQueryHandler,
    filters,
    ContextTypes, Defaults
)
from sqlite3 import Error
from db import Database
from add_handler import AddConversation
from update_handler import UpdateConversation
from notify_handler import NotificationConversation

load_dotenv()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
DB = Database('deadline')

async def start(update: Update, _: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Welcome to the Deadline Manager Bot!\n You can get available commands by using /help")

async def help(update: Update, _: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Commands:\n"
        "/add - Create a new deadline\n"
        "/view_all - View all deadlines\n"
        "/delete [ID] - Delete a deadline\n"
        "/update [ID] - Update a deadline\n"
        "/notify [ID] - Set notification\n"
        "/stop_notify [ID] - Stop notification\n"
        "/help - Get help")

async def unknown(update: Update, _: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('Unknown command')

async def view_deadlines(update: Update, _: ContextTypes.DEFAULT_TYPE):
    telegram_id = update.effective_user.id
    deadlines = DB.get_all(telegram_id)

    if not deadlines:
        await update.message.reply_text("✅ No upcoming deadlines. You're all caught up!")
        return

    messages = []
    for d in deadlines:
        messages.append(f"📌 *{d.get('title')}*\n"
                        f"🆔 ID: `{d.get('id')}`\n"
                        f"📅 Date: `{d.get('date')}`\n"
                        f"✅ Status: `{d.get('status')}`\n")
        
    chunk_size = 10
    for i in range(0, len(messages), chunk_size):
        await update.message.reply_text("\n".join(messages[i:i + chunk_size]), parse_mode="Markdown")


async def delete_deadline(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if not args or not args[0].isdigit():
        await update.message.reply_text("Invalid usage. Use: /delete [ID]")
        return
    
    deadline_id = int(args[0])
    if not DB.deadline_exists(deadline_id):
        await update.message.reply_text("No deadline found with this ID.")
        return
    
    deadline = DB.get_deadline(deadline_id)

    if deadline['telegram_id'] != update.effective_user.id:
        await update.message.reply_text('You have persmission to delete')
        return
    
    jobs = context.job_queue.get_jobs_by_name(f"{update._effective_chat.id}_{deadline_id}")
    if jobs:
        jobs[0].schedule_removal()
    try:
        DB.delete(deadline_id)
        await update.message.reply_text(f"✅ Deadline has been deleted.")
    except Error as e:
        await update.message.reply_text(f"❌ Failed to delete your deadline. Details: {e}")

def main():
    app = Application.builder().token(TOKEN).defaults(Defaults(tzinfo=ZoneInfo("Europe/Moscow"))).build()
    add_convo = AddConversation(database=DB)
    update_convo = UpdateConversation(database=DB)
    notify_convo = NotificationConversation(database=DB)

    app.add_handler(CommandHandler('start', start))
    app.add_handler(CommandHandler('help', help))
    app.add_handler(CommandHandler('view_all', view_deadlines))
    app.add_handler(CommandHandler('delete', delete_deadline))
    app.add_handler(CommandHandler('stop_notify', notify_convo.stop_notify))

    app.add_handler(ConversationHandler(
        entry_points=[CommandHandler('add', add_convo.entry_point)],
        states={
            add_convo.TITLE: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_convo.get_title)],
            add_convo.DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_convo.get_date)],
            add_convo.DESC: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, add_convo.get_desc),
                CommandHandler('skip_desc', add_convo.skip_desc)
            ],
            add_convo.STATUS: [CallbackQueryHandler(add_convo.query_handler)]
        },
        fallbacks=[CommandHandler('cancel', add_convo.cancel)],
    ))

    app.add_handler(ConversationHandler(
        entry_points=[CommandHandler('update', update_convo.entry_points)],
        states={
            update_convo.EDIT: [CallbackQueryHandler(update_convo.query_handler)],
            update_convo.VALUE: [MessageHandler(filters.TEXT & ~filters.COMMAND, update_convo.update_deadline)]
        },
        fallbacks=[CommandHandler('cancel', update_convo.cancel)],
    ))

    app.add_handler(ConversationHandler(
        entry_points=[CommandHandler('notify', notify_convo.entry_point)],
        states={
            notify_convo.DAYS: [CallbackQueryHandler(notify_convo.query_handler)],
            notify_convo.TIME: [MessageHandler(filters.TEXT & ~filters.COMMAND, notify_convo.get_time)]
        },
        fallbacks=[CommandHandler('cancel', notify_convo.cancel)],
    ))
    app.add_handler(MessageHandler(filters.COMMAND, unknown))
    try:
        app.run_polling(allowed_updates=Update.ALL_TYPES)
    finally:
        DB.close()

if __name__ == "__main__":
    main()