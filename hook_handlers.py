"""拟人回复速度 Hook 处理器"""

from typing import Any

import asyncio
import random

from maibot_sdk import HookHandler
from maibot_sdk.types import HookMode, HookOrder

from .message_utils import extract_message_text, has_non_text_component, is_pure_emoji_message, message_session_id
from .speed_calculator import calculate_reply_delay


class HumanReplySpeedHookMixin:
    """声明拟人回复速度 Hook 入口"""

    @HookHandler(
        "send_service.before_send",
        name="human_reply_speed_before_send",
        description="根据回复文本长度模拟真人打字耗时",
        mode=HookMode.BLOCKING,
        order=HookOrder.LATE,
        timeout_ms=60000,
    )
    async def handle_before_send(self, message: dict[str, Any], **kwargs: Any) -> dict[str, Any] | None:
        """在消息真正发出前按拟人打字速度等待"""

        del kwargs

        if not self.config.plugin.enabled:
            return None
        session_id = message_session_id(message)
        if self.config.speed.skip_emoji_messages and is_pure_emoji_message(message):
            await self._wait_for_chat_queue_turn(session_id)
            return None

        text = extract_message_text(message)
        if self.config.speed.skip_non_text_messages and has_non_text_component(message) and not text:
            await self._wait_for_chat_queue_turn(session_id)
            return None
        if not text:
            return None

        jitter_ratio = max(0.0, float(self.config.speed.random_jitter_ratio))
        random_factor = random.uniform(max(0.0, 1.0 - jitter_ratio), 1.0 + jitter_ratio)
        delay_seconds = calculate_reply_delay(text, self.config.speed, random_factor=random_factor)
        if delay_seconds <= 0:
            return None

        if self.config.speed.show_simulation_log:
            self.ctx.logger.info(
                f"正在模拟拟人打字速度: delay={delay_seconds:.2f}s chars={len(text)} "
                f"session={session_id or 'unknown'}"
            )
        if self.config.speed.queue_by_chat and session_id:
            await self._wait_in_chat_queue(session_id, delay_seconds)
        else:
            await asyncio.sleep(delay_seconds)
        return None
