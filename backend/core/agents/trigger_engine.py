from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import wraps
import logging
from typing import Any


@dataclass
class UserSignals:
    cart_value: float = 0.0
    cart_items: int = 0
    last_order_at: datetime | None = None
    last_task_at: datetime | None = None
    last_event_at: datetime | None = None
    recent_actions: list[str] = field(default_factory=list)
    items_in_cart:list[str]=field(default_factory=list)

logger = logging.getLogger(__name__)


def logger_decorator(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        result = func(*args, **kwargs)

        # process_event(self, event)
        if len(args) >= 2 and isinstance(args[1], dict):
            event = args[1]
            event_type = event.get("event_type") or event.get("event") or "unknown"
            user_id = event.get("user_id", 0)
            logger.info(
                "Event received: event_type=%s user_id=%s triggered=%s",
                event_type,
                user_id,
                bool(result),
            )

        # _should_trigger(self, state, now)
        elif len(args) >= 3 and isinstance(args[1], UserSignals):
            self_ref = args[0]
            state = args[1]
            logger.info(
                "Trigger check: items=%s/%s value=%.2f/%.2f cooldown_ok=%s decision=%s",
                state.cart_items,
                self_ref._min_cart_items,
                state.cart_value,
                self_ref._min_cart_value,
                state.last_task_at is None
                or (args[2] - state.last_task_at).total_seconds() >= self_ref._cooldown_seconds,
                result,
            )

        return result

    return wrapper

class TriggerEngine:
    def __init__(
        self,
        *,
        min_cart_value: float = 100.0,
        min_cart_items: int = 2,
        cooldown_seconds: int = 900,
    ) -> None:
        self._state: dict[int, UserSignals] = {}
        self._min_cart_value = min_cart_value
        self._min_cart_items = min_cart_items
        self._cooldown_seconds = cooldown_seconds

    @logger_decorator
    def process_event(self, event: dict[str, Any]) -> dict[str, Any] | None:
        user_id = int(event.get("user_id", 0))
        if user_id <= 0:
            return None

        event_type = str(event.get("event_type") or event.get("event") or "unknown")
        payload = event.get("payload") or {}
        if not isinstance(payload, dict):
            payload = {}

        state = self._state.setdefault(user_id, UserSignals())
        now = datetime.now(timezone.utc)
        state.last_event_at = now

        if event_type in {"cart.item.added", "cart-events"}:
            quantity = int(payload.get("quantity", event.get("quantity", 1)) or 1)
            line_total = float(payload.get("line_total", 0.0) or 0.0)
            unit_price = float(payload.get("unit_price", 0.0) or 0.0)
            if line_total <= 0 and unit_price > 0:
                line_total = unit_price * quantity
            state.cart_items += max(quantity, 0)
            state.cart_value += max(line_total, 0.0)
            state.recent_actions.append("cart_add")
            state.items_in_cart.append(str(payload.get("product_name", "unknown")))

        elif event_type in {"order.placed", "order-events"}:
            state.last_order_at = now
            state.cart_items = 0
            state.cart_value = 0.0
            state.recent_actions.append("order")
            state.items_in_cart.append(str(payload.get("product_name", "unknown")))

        elif event_type in {"user.activity", "user-events"}:
            action = str(payload.get("action", event.get("action", "activity")))
            state.recent_actions.append(action)
            state.items_in_cart.append(str(payload.get("product_name", "unknown")))

        if len(state.recent_actions) > 20:
            state.recent_actions = state.recent_actions[-20:]
        if len(state.items_in_cart) > 20:
            state.items_in_cart = state.items_in_cart[-20:]

        if not self._should_trigger(state, now):
            return None

        state.last_task_at = now
        print(f"Cart items:{state.items_in_cart}")
        return {
            "task_type": "recommendation",
            "user_id": user_id,
            "reason": "cart_high_intent",
            "priority": "high",
            "context": {
                "cart_items": state.cart_items,
                "cart_value": round(state.cart_value, 2),
                "recent_actions": state.recent_actions[-5:],
                "items_in_cart": state.items_in_cart[-5:],
            },
        }

    @logger_decorator
    def _should_trigger(self, state: UserSignals, now: datetime) -> bool:
        if state.cart_items < self._min_cart_items:
            return False
        if state.cart_value < self._min_cart_value:
            return False
        if state.last_task_at is None:
            return True
        return (now - state.last_task_at).total_seconds() >= self._cooldown_seconds
