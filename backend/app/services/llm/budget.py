"""The cost cap for one generation (D-028: $0.25 per plan, from LLM_MAX_COST_PER_PLAN_USD).

Checked before each LLM call; once the spend reaches the cap, no new call starts. Calls
already running in parallel still finish, so the total can end slightly above the cap.
"""

from decimal import Decimal


class CostCapExceededError(RuntimeError):
    def __init__(self, spent: Decimal, cap: Decimal) -> None:
        super().__init__(f"LLM spend ${spent:.4f} reached the ${cap:.2f} cap for this plan.")
        self.spent = spent
        self.cap = cap


class CostBudget:
    def __init__(self, cap_usd: Decimal) -> None:
        self.cap = cap_usd
        self.spent = Decimal(0)

    def ensure_room(self) -> None:
        if self.spent >= self.cap:
            raise CostCapExceededError(self.spent, self.cap)

    def add(self, cost_usd: Decimal) -> None:
        self.spent += cost_usd
