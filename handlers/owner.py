import json
import asyncio
import logging
from vkbottle.bot import BotLabeler, Message, MessageEvent
from vkbottle import Keyboard, KeyboardButtonColor, Callback, Text, GroupEventType
from config import Role, DEV_IDS
from database.repository import Repository
from utils.rules import CommandRule
from utils.resolver import resolve_target_and_args
from utils.formatters import get_user_mention
from utils.permissions import check_user_role, is_user_in_chat

logger = logging.getLogger(__name__)
labeler = BotLabeler()


@labeler.message(CommandRule(["start", "старт"]))
async def cmd_start(message: Message):
    """Инициализация беседы и назначение главного администратора (срабатывает только 1 раз)"""
    if message.peer_id < 2000000000:
        return await message.reply("❌ Команда /start должна вызываться внутри беседы ВКонтакте!")

    peer_id = message.peer_id
    chat = await Repository.get_chat(peer_id)

    # Если беседа уже инициализирована, бот больше не реагирует на /start
    if chat and chat.get("owner_id"):
        return

    # Инлайн-клавиатура с кнопкой 'Настроить запреты' строго под сообщением
    rules_inline_kb = (
        Keyboard(inline=True)
        .add(
            Callback("Настроить запреты", payload=json.dumps({"cmd": "sec_cats"})),
            color=KeyboardButtonColor.SECONDARY
        )
    ).get_json()

    await Repository.set_chat_owner(peer_id, message.from_id)
    owner_mention = await get_user_mention(message.from_id, message.ctx_api)

    return await message.answer(
        f"🎉 Беседа успешно инициализирована!\n\n"
        f"👑 Спец администратор: {owner_mention}\n"
        f"🛡️ Чат-менеджер готов к работе.\n\n"
        f"💡 Введите /команды, чтобы ознакомиться со всеми возможностями бота.\n"
        f"⚙️ Не забудьте выдать боту права Администратора в настройках беседы!",
        keyboard=rules_inline_kb
    )


@labeler.message(CommandRule(["+admin", "+админ", "admin", "админ"], prefixes=("", "/")))
async def cmd_promote_admin(message: Message):
    """Назначение администратора беседы (доступно Спец админу)"""
    if message.peer_id < 2000000000:
        return await message.reply("❌ Команда доступна только в беседах!")

    caller_role = await check_user_role(message.peer_id, message.from_id)
    if caller_role < Role.OWNER:
        return

    target_id, _ = await resolve_target_and_args(message, message.ctx_api, command_name="+admin")
    if not target_id:
        return await message.reply("❌ Укажите ID пользователя для назначения администратором (ответом на сообщение, ссылкой или @упоминанием).")

    if not await is_user_in_chat(message.peer_id, target_id, message.ctx_api):
        return await message.reply("❌ Данного пользователя нет в этой беседе!")

    if target_id == message.from_id:
        return await message.reply("❌ Вы уже являетесь Главным администратором!")

    await Repository.set_member_role(message.peer_id, target_id, Role.ADMIN)

    target_mention = await get_user_mention(target_id, message.ctx_api)
    owner_mention = await get_user_mention(message.from_id, message.ctx_api)

    await message.answer(
        f"⭐ Пользователь {target_mention} назначен Администратором беседы!\n"
        f"👑 Назначил: {owner_mention}"
    )


@labeler.message(CommandRule(["-admin", "-админ", "unadmin", "разадмин"], prefixes=("", "/")))
async def cmd_demote_admin(message: Message):
    """Снятие прав администратора (доступно Спец админу)"""
    if message.peer_id < 2000000000:
        return await message.reply("❌ Команда доступна только в беседах!")

    caller_role = await check_user_role(message.peer_id, message.from_id)
    if caller_role < Role.OWNER:
        return

    target_id, _ = await resolve_target_and_args(message, message.ctx_api, command_name="-admin")
    if not target_id:
        return await message.reply("❌ Укажите ID пользователя для снятия прав администратора (ответом, ссылкой или @упоминанием).")

    if not await is_user_in_chat(message.peer_id, target_id, message.ctx_api):
        return await message.reply("❌ Данного пользователя нет в этой беседе!")

    target_role = await check_user_role(message.peer_id, target_id)
    if target_role != Role.ADMIN:
        return await message.reply("❌ Данный пользователь не является администратором!")

    await Repository.set_member_role(message.peer_id, target_id, Role.USER)

    target_mention = await get_user_mention(target_id, message.ctx_api)
    owner_mention = await get_user_mention(message.from_id, message.ctx_api)

    await message.answer(
        f"👤 С пользователя {target_mention} сняты полномочия Администратора.\n"
        f"👑 Действие выполнил: {owner_mention}"
    )


@labeler.message(CommandRule(["приветствие", "welcome"], prefixes=("/",)))
async def cmd_welcome(message: Message):
    """Настройка приветственного сообщения для новых участников"""
    if message.peer_id < 2000000000:
        return await message.reply("❌ Команда доступна только в беседах!")

    caller_role = await check_user_role(message.peer_id, message.from_id)
    if caller_role < Role.OWNER:
        return

    _, text_arg = await resolve_target_and_args(message, message.ctx_api, command_name="приветствие")
    arg = text_arg.strip()

    chat = await Repository.get_or_create_chat(message.peer_id)

    if not arg or arg.lower() in ("показать", "show", "инфо"):
        cur_text = chat.get("welcome_text") or "По умолчанию (Добро пожаловать в беседу!)"
        status = "Включено ✅" if chat.get("welcome_enabled", 1) else "Выключено ❌"
        return await message.reply(
            f"👋 Настройки приветствия:\n"
            f"Статус: {status}\n\n"
            f"Текст приветствия:\n{cur_text}\n\n"
            f"💡 Доступные теги в тексте:\n"
            f"• {{user}} — кликабельное имя вступившего\n"
            f"• {{chat}} — название беседы\n\n"
            f"Команды:\n"
            f"• /приветствие [текст] — установить новый текст\n"
            f"• /приветствие выкл — отключить приветствие\n"
            f"• /приветствие вкл — включить приветствие"
        )

    if arg.lower() in ("выкл", "откл", "off", "disable"):
        await Repository.set_welcome(message.peer_id, chat.get("welcome_text"), enabled=False)
        return await message.reply("❌ Приветствие новых участников отключено.")

    if arg.lower() in ("вкл", "on", "enable"):
        await Repository.set_welcome(message.peer_id, chat.get("welcome_text"), enabled=True)
        return await message.reply("✅ Приветствие новых участников включено.")

    # Установка нового текста
    await Repository.set_welcome(message.peer_id, text=arg, enabled=True)
    await message.reply(
        f"✅ Новое приветствие успешно установлено!\n\n"
        f"Предпросмотр:\n{arg}\n\n"
        f"💡 Теги {{user}} и {{chat}} будут автоматически заменяться при входе нового участника."
    )


@labeler.message(CommandRule(["demote подтвердить", "расформировать подтвердить"]))
async def cmd_demote_confirm_text(message: Message):
    """Текстовое подтверждение расформирования беседы"""
    caller_role = await check_user_role(message.peer_id, message.from_id)
    if caller_role < Role.OWNER:
        return

    await execute_demote(message.peer_id, message.from_id, message.ctx_api)


@labeler.message(CommandRule(["demote", "расформировать"]))
async def cmd_demote(message: Message):
    """Инициализация процесса расформирования беседы с подтверждением"""
    if message.peer_id < 2000000000:
        return await message.reply("❌ Команда доступна только в беседах!")

    caller_role = await check_user_role(message.peer_id, message.from_id)
    if caller_role < Role.OWNER:
        return

    # Интерактивная инлайн-клавиатура с подтверждением
    kb = (
        Keyboard(inline=True)
        .add(
            Callback("✅ Да, расформировать", payload=json.dumps({"cmd": "confirm_demote", "owner_id": message.from_id})),
            color=KeyboardButtonColor.NEGATIVE
        )
        .add(
            Callback("❌ Отмена", payload=json.dumps({"cmd": "cancel_demote", "owner_id": message.from_id})),
            color=KeyboardButtonColor.SECONDARY
        )
    ).get_json()

    await message.answer(
        "⚠️ ВНИМАНИЕ! Вы собираетесь расформировать беседу!\n\n"
        "Бот исключит ВСЕХ обычных участников, не имеющих роли (модераторы и администраторы останутся).\n"
        "Это действие необратимо!\n\n"
        "Для подтверждения нажмите кнопку ниже или напишите: /demote подтвердить",
        keyboard=kb
    )


async def execute_demote(peer_id: int, admin_id: int, api):
    """Выполняет исключение всех обычных участников беседы"""
    chat_id = peer_id - 2000000000
    try:
        members_resp = await api.messages.get_conversation_members(peer_id=peer_id)
        items = members_resp.items
    except Exception as e:
        await api.messages.send(
            peer_id=peer_id,
            random_id=0,
            message=f"❌ Ошибка получения участников беседы. Убедитесь, что у бота есть права администратора!\nОшибка: {e}"
        )
        return

    kicked_count = 0

    await api.messages.send(
        peer_id=peer_id,
        random_id=0,
        message="⏳ Расформирование началось... Исключаю пользователей без ролей."
    )

    for item in items:
        uid = item.member_id
        if uid <= 0:
            continue

        role = await Repository.get_member_role(peer_id, uid)
        # Исключаем только тех, у кого роль 0 (обычный участник)
        if role == Role.USER:
            try:
                await api.messages.remove_chat_user(chat_id=chat_id, member_id=uid)
                kicked_count += 1
            except Exception:
                pass

    admin_mention = await get_user_mention(admin_id, api)
    await api.messages.send(
        peer_id=peer_id,
        random_id=0,
        message=(
            f"🧹 Расформирование беседы завершено!\n\n"
            f"👑 Инициатор: {admin_mention}\n"
            f"🚪 Исключено обычных участников: {kicked_count}\n"
            f"🛡️ Модераторы и администраторы сохранены в беседе."
        )
    )


@labeler.message(CommandRule(["рассылка", "broadcast"], prefixes=("/",)))
async def cmd_broadcast(message: Message):
    """
    Глобальная рассылка сообщений по всем зарегистрированным беседам бота.
    Доступна исключительно разработчикам/создателям бота (DEV_IDS).
    """
    if message.from_id not in DEV_IDS:
        return

    # Извлекаем текст после команды
    text = (message.text or "").strip()
    parts = text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        return await message.reply(
            "❌ Укажите текст для рассылки!\n"
            "Пример: /рассылка Внимание! Вышло обновление 2.0. Добавлены новые команды."
        )

    broadcast_text = parts[1].strip()

    # Извлекаем вложения (фото, документы и т.д.), если они были прикреплены к сообщению
    attachment_str = None
    try:
        attachments = message.get_attachment_strings()
        if attachments:
            attachment_str = ",".join(attachments)
    except Exception:
        attachment_str = None

    chat_ids = await Repository.get_all_chat_ids()
    if not chat_ids:
        return await message.reply("❌ В базе данных пока нет зарегистрированных бесед для рассылки.")

    await message.reply(f"⏳ Начинаю рассылку обновления... Найдено бесед: {len(chat_ids)}")

    success_count = 0
    fail_count = 0

    for peer_id in chat_ids:
        try:
            send_kwargs = {
                "peer_id": peer_id,
                "message": broadcast_text,
                "random_id": 0,
            }
            if attachment_str:
                send_kwargs["attachment"] = attachment_str

            await message.ctx_api.messages.send(**send_kwargs)
            success_count += 1
        except Exception as e:
            fail_count += 1
            logger.warning(f"Не удалось доставить рассылку в беседу {peer_id}: {e}")

        # Безопасная пауза 0.1с между сообщениями (не превышает 10 запросов в секунду)
        await asyncio.sleep(0.1)

    author_mention = await get_user_mention(message.from_id, message.ctx_api)
    await message.reply(
        f"📢 Рассылка обновления успешно завершена!\n\n"
        f"👤 Инициатор: {author_mention}\n"
        f"✅ Доставлено в бесед: {success_count}\n"
        f"⚠️ Ошибок отправки: {fail_count}\n"
        f"💬 Всего бесед в базе: {len(chat_ids)}"
    )


@labeler.message(CommandRule(["связать", "link"]))
async def cmd_link_chat(message: Message):
    """
    Привязка текущей беседы к Спец администратору для глобальных операций (/акик и т.д.).
    Доступно только Спец администраторам (создателям) беседы.
    """
    if message.peer_id < 2000000000:
        return await message.reply("❌ Команда доступна только в беседах!")

    caller_role = await check_user_role(message.peer_id, message.from_id)
    if caller_role < Role.OWNER:
        return await message.reply("❌ Только Спец администратор (создатель) беседы может связывать беседы!")

    # Проверяем, что вызывающий действительно owner этой беседы в таблице chats
    chat = await Repository.get_chat(message.peer_id)
    if chat and chat.get("owner_id") and chat["owner_id"] != message.from_id:
        return await message.reply("❌ Только создатель (инициализатор) беседы может связывать её с другими!")

    success = await Repository.link_chat(message.from_id, message.peer_id)
    if success:
        linked = await Repository.get_linked_chats(message.from_id)
        await message.answer(
            f"🔗 Беседа успешно привязана!\n\n"
            f"📋 Всего связанных бесед: {len(linked)}\n"
            f"💡 Теперь глобальные команды (/акик) будут действовать в этой беседе.\n"
            f"Для просмотра всех связей: /связи"
        )
    else:
        await message.reply("ℹ️ Эта беседа уже привязана к вашему аккаунту.")


@labeler.message(CommandRule(["отвязать", "unlink"]))
async def cmd_unlink_chat(message: Message):
    """
    Отвязка текущей беседы от Спец администратора.
    """
    if message.peer_id < 2000000000:
        return await message.reply("❌ Команда доступна только в беседах!")

    caller_role = await check_user_role(message.peer_id, message.from_id)
    if caller_role < Role.OWNER:
        return await message.reply("❌ Только Спец администратор может отвязывать беседы!")

    success = await Repository.unlink_chat(message.from_id, message.peer_id)
    if success:
        linked = await Repository.get_linked_chats(message.from_id)
        await message.answer(
            f"🔓 Беседа успешно отвязана!\n\n"
            f"📋 Осталось связанных бесед: {len(linked)}\n"
            f"💡 Глобальные команды (/акик) больше не будут действовать в этой беседе."
        )
    else:
        await message.reply("ℹ️ Эта беседа не привязана к вашему аккаунту.")


@labeler.message(CommandRule(["связи", "links"]))
async def cmd_show_links(message: Message):
    """
    Показывает список всех связанных бесед текущего Спец администратора.
    """
    if message.peer_id < 2000000000:
        return await message.reply("❌ Команда доступна только в беседах!")

    caller_role = await check_user_role(message.peer_id, message.from_id)
    if caller_role < Role.OWNER:
        return

    linked = await Repository.get_linked_chats(message.from_id)
    if not linked:
        return await message.reply(
            "📋 У вас нет связанных бесед.\n\n"
            "💡 Используйте /связать в каждой беседе, которую хотите объединить для глобальных команд (/акик)."
        )

    lines = [f"🔗 Ваши связанные беседы ({len(linked)}):\n"]

    for idx, peer_id in enumerate(linked, 1):
        chat_title = f"Беседа #{peer_id - 2000000000}"
        try:
            conv_info = await message.ctx_api.messages.get_conversations_by_id(peer_ids=[peer_id])
            if conv_info.items and conv_info.items[0].chat_settings:
                chat_title = conv_info.items[0].chat_settings.title
        except Exception:
            pass

        is_current = " ← текущая" if peer_id == message.peer_id else ""
        lines.append(f"{idx}. {chat_title} (ID: {peer_id - 2000000000}){is_current}")

    lines.append(
        "\n💡 Команды:\n"
        "• /связать — привязать текущую беседу\n"
        "• /отвязать — отвязать текущую беседу"
    )
    await message.reply("\n".join(lines))


@labeler.message(CommandRule(["передать", "transfer"]))
async def cmd_transfer_ownership(message: Message):
    """Передача прав Спец администратора другому участнику беседы"""
    if message.peer_id < 2000000000:
        return await message.reply("❌ Команда доступна только в беседах!")

    caller_role = await check_user_role(message.peer_id, message.from_id)
    if caller_role < Role.OWNER:
        return

    # Проверяем, что вызывающий действительно owner этой беседы
    chat = await Repository.get_chat(message.peer_id)
    if not chat or chat.get("owner_id") != message.from_id:
        return await message.reply("❌ Только текущий Спец администратор (создатель) беседы может передавать права!")

    target_id, _ = await resolve_target_and_args(message, message.ctx_api, command_name="передать")
    if not target_id:
        return await message.reply(
            "❌ Укажите пользователя, которому хотите передать права Спец администратора "
            "(ответом на сообщение, ссылкой или @упоминанием).\n\n"
            "Пример: /передать @user"
        )

    if target_id == message.from_id:
        return await message.reply("❌ Вы уже являетесь Спец администратором этой беседы!")

    if not await is_user_in_chat(message.peer_id, target_id, message.ctx_api):
        return await message.reply("❌ Данного пользователя нет в этой беседе!")

    # Выполняем передачу
    await Repository.transfer_ownership(message.peer_id, message.from_id, target_id)

    old_owner_mention = await get_user_mention(message.from_id, message.ctx_api)
    new_owner_mention = await get_user_mention(target_id, message.ctx_api)

    await message.answer(
        f"👑 Права Спец администратора успешно переданы!\n\n"
        f"📤 Передал: {old_owner_mention} (теперь Администратор)\n"
        f"📥 Получил: {new_owner_mention} (теперь Спец администратор)\n\n"
        f"💡 Новый Спец администратор теперь имеет полный контроль над беседой."
    )


@labeler.message(CommandRule(["акик", "allkick"]))
async def cmd_allkick(message: Message):
    """
    Исключение нарушителя из ВСЕХ связанных бесед (/связать).
    Доступно только Спец администраторам (3 ур.) и разработчикам.
    Действует ТОЛЬКО по беседам, которые явно привязаны через /связать.
    """
    caller_role = await check_user_role(message.peer_id, message.from_id)
    if caller_role < Role.OWNER and message.from_id not in DEV_IDS:
        return

    target_id, reason = await resolve_target_and_args(message, message.ctx_api, command_name="акик")
    if not target_id:
        return await message.reply("❌ Укажите ID пользователя для глобального исключения (ответом на сообщение, ссылкой или @упоминанием).")

    if target_id == message.from_id:
        return await message.reply("❌ Вы не можете исключить самого себя!")

    target_chats = await Repository.get_linked_chats(message.from_id)

    if not target_chats:
        return await message.reply(
            "❌ У вас нет связанных бесед!\n\n"
            "💡 Используйте команду /связать в каждой беседе, которую хотите объединить для глобального исключения (/акик)."
        )

    # Если текущая беседа не связана
    if message.peer_id >= 2000000000 and message.peer_id not in target_chats:
        return await message.reply(
            "❌ Текущая беседа не привязана к вашей сети!\n\n"
            "💡 Напишите /связать в этой беседе, чтобы включить её в сеть.\n"
            "📋 Список связанных бесед: /связи"
        )

    reason = reason.strip() or "Глобальное исключение администратором сети бесед"
    target_mention = await get_user_mention(target_id, message.ctx_api)
    admin_mention = await get_user_mention(message.from_id, message.ctx_api)

    await message.reply(f"⏳ Выполняю исключение {target_mention} из связанных бесед ({len(target_chats)})...")

    kicked_count = 0

    for peer_id in target_chats:
        # Проверяем, не является ли цель создателем в этом чате
        t_role = await Repository.get_member_role(peer_id, target_id)
        if t_role >= Role.OWNER:
            continue

        # Пытаемся исключить (кикнуть) из чата без блокировки
        chat_id = peer_id - 2000000000
        try:
            await message.ctx_api.messages.remove_chat_user(chat_id=chat_id, member_id=target_id)
            kicked_count += 1
        except Exception:
            pass
        await asyncio.sleep(0.05)

    await message.reply(
        f"🚪 Глобальное исключение (/акик) завершено!\n\n"
        f"👤 Нарушитель: {target_mention}\n"
        f"👑 Спец администратор: {admin_mention}\n"
        f"📝 Причина: {reason}\n\n"
        f"✅ Исключен из бесед: {kicked_count} из {len(target_chats)}\n"
        f"🔗 Список связанных бесед: /связи"
    )

