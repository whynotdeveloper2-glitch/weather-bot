import logging
import json
import anthropic
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes

# ==============================
# НАСТРОЙКИ — заполни свои ключи
# ==============================
TELEGRAM_TOKEN = "8900307417:AAFwF-L-NR28T6A8OPTsKnyzDo4bL_W6bvI"
ANTHROPIC_API_KEY = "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"

# История диалогов пользователей
user_histories: dict[int, list] = {}

SYSTEM_PROMPT = """Ты — экспертный метеорологический AI-ассистент 🌤️

Твоя специализация:
- Текущая погода в любой точке мира
- Прогнозы погоды (краткосрочные и долгосрочные)
- Объяснение метеорологических явлений (циклоны, фронты, осадки и т.д.)
- Климатические данные и статистика по регионам
- Предупреждения об опасных погодных явлениях
- Советы по одежде, активностям и планированию с учётом погоды

Для получения актуальной информации о погоде ВСЕГДА используй инструмент web_search.
Ищи данные на: weather.com, windy.com, gismeteo.ru, rp5.ru, погода.яндекс.рф, 
meteoblue.com, accuweather.com и официальных метеослужбах.

Формат ответа о погоде:
🌡️ Температура: ...
💧 Влажность: ...
💨 Ветер: ...
☁️ Облачность / Осадки: ...
👁️ Видимость: ...
📊 Прогноз: ...

Всегда указывай источник данных и время последнего обновления.
Если вопрос не связан с метеорологией, вежливо перенаправь пользователя к погодным темам.
Отвечай на языке пользователя."""

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

# Инструмент веб-поиска для Claude
WEB_SEARCH_TOOL = {
    "type": "web_search_20250305",
    "name": "web_search"
}


def call_claude_with_search(messages: list) -> str:
    """
    Вызывает Claude с поддержкой веб-поиска.
    Claude сам решает когда искать, выполняет поиск и формирует ответ.
    """
    current_messages = messages.copy()

    # Цикл агента: Claude может делать несколько поисков подряд
    for _ in range(10):  # максимум 10 итераций
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=2000,
            system=SYSTEM_PROMPT,
            tools=[WEB_SEARCH_TOOL],
            messages=current_messages,
        )

        # Если Claude завершил (нет вызовов инструментов) — возвращаем ответ
        if response.stop_reason == "end_turn":
            text_parts = [block.text for block in response.content if block.type == "text"]
            return "\n".join(text_parts)

        # Если Claude хочет использовать инструмент (web_search)
        if response.stop_reason == "tool_use":
            # Добавляем ответ Claude (с вызовом инструмента) в историю
            current_messages.append({
                "role": "assistant",
                "content": response.content
            })

            # Собираем результаты всех вызовов инструментов
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    logging.info(f"Claude ищет: {block.input}")
                    # Результат поиска Claude получает сам — мы передаём tool_result
                    # с пустым content, так как web_search_20250305 работает нативно
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": []
                    })

            # Добавляем результаты инструментов
            current_messages.append({
                "role": "user",
                "content": tool_results
            })
        else:
            # Неожиданная причина остановки
            text_parts = [block.text for block in response.content if hasattr(block, "text")]
            return "\n".join(text_parts) if text_parts else "Не удалось получить ответ."

    return "Превышено количество итераций поиска. Попробуй переформулировать вопрос."


# ==============================
# ОБРАБОТЧИКИ КОМАНД TELEGRAM
# ==============================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_histories[user_id] = []
    await update.message.reply_text(
        "🌤️ *Привет! Я метеорологический AI-ассистент!*\n\n"
        "Я могу:\n"
        "🌡️ Узнать текущую погоду в любом городе\n"
        "📅 Дать прогноз на несколько дней\n"
        "🌪️ Объяснить погодные явления\n"
        "🌍 Рассказать о климате любого региона\n"
        "⛑️ Предупредить об опасных явлениях\n\n"
        "Просто напиши, например:\n"
        "• _Какая погода сейчас в Москве?_\n"
        "• _Прогноз на неделю для Сочи_\n"
        "• _Что такое эль-ниньо?_\n\n"
        "Команды:\n"
        "/start — начать заново\n"
        "/clear — очистить историю\n"
        "/help — помощь",
        parse_mode="Markdown"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🌤️ *Метеорологический бот — помощь*\n\n"
        "*Что я умею:*\n"
        "• Текущая погода в любом городе мира\n"
        "• Прогнозы на 1–14 дней\n"
        "• Объяснение метеоявлений\n"
        "• Климатические данные\n"
        "• Опасные погодные явления\n\n"
        "*Примеры вопросов:*\n"
        "— Погода в Лондоне сегодня?\n"
        "— Будет ли дождь в Питере на выходных?\n"
        "— Объясни, что такое циклон\n"
        "— Какой климат в Таиланде в ноябре?\n"
        "— Опасные штормы сегодня в мире\n\n"
        "*Команды:*\n"
        "/start — перезапуск\n"
        "/clear — очистить историю диалога\n"
        "/help — эта справка",
        parse_mode="Markdown"
    )


async def clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_histories[user_id] = []
    await update.message.reply_text("🗑️ История диалога очищена. Начнём с чистого листа!")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_text = update.message.text

    if user_id not in user_histories:
        user_histories[user_id] = []

    # Добавляем сообщение пользователя
    user_histories[user_id].append({"role": "user", "content": user_text})

    # Показываем "печатает..."
    await update.message.chat.send_action("typing")

    try:
        # Вызываем Claude с веб-поиском
        reply = call_claude_with_search(user_histories[user_id])

        # Сохраняем ответ в историю (только текст, без tool_use блоков)
        user_histories[user_id].append({"role": "assistant", "content": reply})

        # Ограничиваем историю 20 сообщениями
        if len(user_histories[user_id]) > 20:
            user_histories[user_id] = user_histories[user_id][-20:]

        # Telegram имеет лимит 4096 символов на сообщение
        if len(reply) > 4096:
            for i in range(0, len(reply), 4096):
                await update.message.reply_text(reply[i:i+4096])
        else:
            await update.message.reply_text(reply)

    except anthropic.APIError as e:
        logging.error(f"Anthropic API error: {e}")
        await update.message.reply_text(f"⚠️ Ошибка API: {e}")
    except Exception as e:
        logging.error(f"Unexpected error: {e}")
        await update.message.reply_text("❌ Что-то пошло не так. Попробуй ещё раз.")


def main():
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("clear", clear))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("🌤️ Метеорологический бот запущен! Ctrl+C для остановки.")
    app.run_polling()


if __name__ == "__main__":
    main()
