# ========== ОСНОВНОЙ КОД БОТА ==========

import logging
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ConversationHandler, \
    filters, ContextTypes
import config
from database import Database

# Настройка для Mac (чтобы графики работали)
import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
from io import BytesIO

# Состояния для диалогов
CATEGORY, AMOUNT = range(2)

# Настройка логирования
logging.basicConfig(level=logging.INFO)

# База данных
db = Database()


# ===== ФУНКЦИИ ДЛЯ ГРАФИКОВ =====
def create_pie_chart(categories_data):
    """Создает круговую диаграмму"""
    if not categories_data:
        return None

    categories = [c[0] for c in categories_data]
    amounts = [c[1] for c in categories_data]

    plt.figure(figsize=(6, 6))
    plt.pie(amounts, labels=categories, autopct='%1.1f%%')
    plt.title('Расходы по категориям')

    buf = BytesIO()
    plt.savefig(buf, format='png')
    buf.seek(0)
    plt.close()
    return buf


def create_bar_chart(income, expense):
    """Создает столбчатую диаграмму"""
    plt.figure(figsize=(6, 4))
    plt.bar(['Доходы', 'Расходы'], [income, expense], color=['green', 'red'])
    plt.title('Доходы и расходы')
    plt.ylabel('Сумма (руб)')

    buf = BytesIO()
    plt.savefig(buf, format='png')
    buf.seek(0)
    plt.close()
    return buf


# ===== КЛАВИАТУРЫ =====
def get_main_keyboard():
    """Главное меню"""
    keyboard = [
        [KeyboardButton("💰 Доход"), KeyboardButton("💸 Расход")],
        [KeyboardButton("📊 Статистика"), KeyboardButton("📈 Графики")],
        [KeyboardButton("💳 Баланс"), KeyboardButton("📋 История")],

    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


# ===== ОБРАБОТЧИКИ =====
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /start"""
    user = update.effective_user
    db.add_user(user.id, user.username, user.first_name)
    await update.message.reply_text(
        f"Привет, {user.first_name}!\n\n{config.WELCOME_TEXT}",
        reply_markup=get_main_keyboard()
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /help"""
    help_text = """
❓ **Как пользоваться:**

💰 **Доход** - добавить поступление денег
💸 **Расход** - записать трату
📊 **Статистика** - цифры за месяц
📈 **Графики** - визуальные отчеты
💳 **Баланс** - сколько денег
📋 **История** - последние операции
"""
    await update.message.reply_text(help_text, parse_mode='Markdown')


# ===== ДОБАВЛЕНИЕ ДОХОДА =====
async def income_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начало добавления дохода"""
    keyboard = []
    for cat in config.INCOME_CATEGORIES:
        keyboard.append([InlineKeyboardButton(cat, callback_data=f"inc_{cat}")])

    await update.message.reply_text(
        "Выберите категорию дохода:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return CATEGORY


async def income_category(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбрана категория дохода"""
    query = update.callback_query
    await query.answer()

    category = query.data[4:]  # убираем "inc_"
    context.user_data['category'] = category
    context.user_data['type'] = 'income'

    await query.edit_message_text(f"Категория: {category}\nВведите сумму:")
    return AMOUNT


# ===== ДОБАВЛЕНИЕ РАСХОДА =====
async def expense_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начало добавления расхода"""
    keyboard = []
    for cat in config.EXPENSE_CATEGORIES:
        keyboard.append([InlineKeyboardButton(cat, callback_data=f"exp_{cat}")])

    await update.message.reply_text(
        "Выберите категорию расхода:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return CATEGORY


async def expense_category(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбрана категория расхода"""
    query = update.callback_query
    await query.answer()

    category = query.data[4:]  # убираем "exp_"
    context.user_data['category'] = category
    context.user_data['type'] = 'expense'

    await query.edit_message_text(f"Категория: {category}\nВведите сумму:")
    return AMOUNT


# ===== ОБЩИЙ ОБРАБОТЧИК СУММЫ =====
async def process_amount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка введенной суммы"""
    try:
        amount = float(update.message.text.replace(',', '.'))

        if amount <= 0:
            await update.message.reply_text("Сумма должна быть больше 0!")
            return AMOUNT

        user_id = update.effective_user.id
        trans_type = context.user_data['type']
        category = context.user_data['category']

        # Сохраняем
        db.add_transaction(user_id, trans_type, category, amount)

        emoji = "💰" if trans_type == 'income' else "💸"
        await update.message.reply_text(
            f"{emoji} Готово!\n{category}: {amount} руб",
            reply_markup=get_main_keyboard()
        )

        # Очищаем данные
        context.user_data.clear()
        return ConversationHandler.END

    except ValueError:
        await update.message.reply_text("Пожалуйста, введите число (например: 1000)")
        return AMOUNT


# ===== ОТОБРАЖЕНИЕ ИНФОРМАЦИИ =====
async def show_balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать баланс"""
    balance = db.get_balance(update.effective_user.id)
    await update.message.reply_text(f"💳 **Баланс:** {balance:,.0f} руб".replace(',', ' '))


async def show_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать статистику"""
    stats = db.get_stats(update.effective_user.id)

    text = f"""
📊 **Статистика за месяц:**

💰 Доходы: {stats['income']:,.0f} руб
💸 Расходы: {stats['expense']:,.0f} руб
📈 Остаток: {stats['income'] - stats['expense']:,.0f} руб

Количество операций:
• Доходов: {stats['income_count']}
• Расходов: {stats['expense_count']}
"""
    await update.message.reply_text(text.replace(',', ' '), parse_mode='Markdown')


async def show_charts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать графики"""
    user_id = update.effective_user.id

    # Данные для графиков
    categories = db.get_categories(user_id)
    stats = db.get_stats(user_id)

    if categories:
        chart = create_pie_chart(categories)
        if chart:
            await update.message.reply_photo(photo=chart, caption="📊 Расходы по категориям")

    if stats['income'] > 0 or stats['expense'] > 0:
        chart = create_bar_chart(stats['income'], stats['expense'])
        if chart:
            await update.message.reply_photo(photo=chart, caption="📈 Доходы и расходы")


async def show_history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать историю"""
    transactions = db.get_recent(update.effective_user.id)

    if not transactions:
        await update.message.reply_text("Пока нет операций")
        return

    text = "📋 **Последние операции:**\n\n"
    for t in transactions:
        emoji = "💰" if t[0] == 'income' else "💸"
        text += f"{emoji} {t[1]}: {t[2]:,.0f} руб\n"
        text += f"   {t[4]}\n\n"

    await update.message.reply_text(text.replace(',', ' '), parse_mode='Markdown')


# ===== ОТМЕНА =====
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена операции"""
    context.user_data.clear()
    await update.message.reply_text("❌ Отменено", reply_markup=get_main_keyboard())
    return ConversationHandler.END


# ===== ГЛАВНАЯ ФУНКЦИЯ =====
def main():
    # Проверка токена
    if config.TOKEN == "ЗДЕСЬ_ДОЛЖЕН_БЫТЬ_ТОКЕН":
        print("❌ ОШИБКА: Вставьте токен в файл config.py!")
        return

    # Создаем бота
    app = Application.builder().token(config.TOKEN).build()

    # Диалог для дохода
    income_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex('^💰 Доход$'), income_start)],
        states={
            CATEGORY: [CallbackQueryHandler(income_category, pattern='^inc_')],
            AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_amount)]
        },
        fallbacks=[CommandHandler('cancel', cancel)]
    )

    # Диалог для расхода
    expense_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex('^💸 Расход$'), expense_start)],
        states={
            CATEGORY: [CallbackQueryHandler(expense_category, pattern='^exp_')],
            AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_amount)]
        },
        fallbacks=[CommandHandler('cancel', cancel)]
    )

    # Добавляем обработчики
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(income_conv)
    app.add_handler(expense_conv)
    app.add_handler(MessageHandler(filters.Regex('^💳 Баланс$'), show_balance))
    app.add_handler(MessageHandler(filters.Regex('^📊 Статистика$'), show_stats))
    app.add_handler(MessageHandler(filters.Regex('^📈 Графики$'), show_charts))
    app.add_handler(MessageHandler(filters.Regex('^📋 История$'), show_history))

    print("✅ Бот запущен! Нажмите Ctrl+C для остановки")
    app.run_polling()


if __name__ == '__main__':
    main()