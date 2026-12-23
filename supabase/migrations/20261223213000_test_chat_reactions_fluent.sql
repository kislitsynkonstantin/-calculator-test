-- Keep nullable reaction removal, existing identifiers and RLS unchanged.
alter table public.test_chat_reactions
  drop constraint test_chat_reactions_reaction_check,
  add constraint test_chat_reactions_reaction_check check (reaction in (
    'ok', 'like', 'check', 'right', 'laugh', 'smile', '📐', '🛠️', '🏠', '🧱', '🪵', '📏', '📝', '📅', '📎', '📷', '🔍', '💡', '⚠️', '❌', '❓', '❗', '⏳', '📌', '🤝', '🏗️', '🏆', '🎯', '💰', '📞', '✍️', '🔑', '😄', '😁', '🤣', '😊', '😉', '😍', '🥰', '😎', '🤩', '🥳', '🤔', '🫡', '🤨', '😐', '🙄', '😬', '😅', '😴', '🤓', '🥴', '😮', '😱', '🤯', '😢', '😭', '😡', '🤬', '🤡', '👻', '👎', '👏', '🙌', '🙏', '💪', '👋', '✌️', '🤞', '👊', '🤟', '🫶', '👉', '👀', '❤️', '🧡', '💛', '💚', '💙', '💜', '🖤', '🤍', '❤️‍🔥', '💔', '💕', '💖', '💯', '🔥', '✨', '⚡', '☀️', '🌚', '🌈', '❄️', '🌲', '🌿', '🍀', '🕊️', '🐳', '🐈', '🐕', '🐝', '🦊', '🐻', '🌹', '🎉', '🎊', '🥇', '🎁', '🎈', '🍾', '🥂', '🍰', '☕', '🍓', '🌭', '🍕', '🚀', '💤', '⏰', '⭐'
  ));
