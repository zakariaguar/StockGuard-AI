from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.evaluation.comparison import POLICIES
from src.explainability.counterfactual import ACTIONS
from src.inventory.projection import Policy
from src.optimization.objectives import Options
from src.optimization.preparation import cents

Horizon = Literal[7, 14, 30]
Weights = tuple[int, int, int]


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Settings(RequestModel):
    horizon: Horizon = 30
    critical: int = Field(2, ge=0, le=30)
    warning: int = Field(7, ge=0, le=90)
    cover: int = Field(0, ge=0, le=3650)
    wape: int = Field(50, ge=1, le=1000)
    weights: Weights = (40, 35, 25)
    review: int = Field(7, ge=1, le=30)
    high: float = Field(1.25, ge=1, le=20)
    severe: float = Field(2, ge=1, le=20)

    def policy(self):
        return Policy(self.critical, self.warning, self.review, self.cover or None,
                      self.high, self.severe, self.wape / 100)

    @model_validator(mode="after")
    def validate_settings(self):
        self.policy()
        Options(weights=self.weights)
        return self


class Stock(Settings):
    levels: list[str] = []
    suppliers: list[str] = []
    skus: list[str] = []
    search: str = ""
    record_alerts: bool = False


class ForecastRun(RequestModel):
    skus: list[str] | None = Field(None, min_length=1)
    validation_days: int = Field(30, ge=7, le=45)
    test_days: int = Field(30, ge=7, le=45)
    confirm: Literal[True]


class Budget(RequestModel):
    horizon: Horizon = 30
    budget: Decimal = Field(Decimal(3500), ge=0, le=999999999, decimal_places=2)
    strategy: Literal["A", "B", "C", "D"] = "D"
    weights: Weights = (40, 35, 25)
    priorities: tuple[int, int, int, int, int] = (1, 2, 3, 4, 5)
    reserve: int = Field(0, ge=0, le=100)

    def params(self):
        if max(self.priorities) > 100:
            raise ValueError("Priority")
        return cents(self.budget), Options(self.strategy, self.weights, self.priorities, self.reserve)


class Solve(Budget):
    timeout: int = Field(30, ge=1, le=120)


class Plan(Solve):
    persist: bool = False


class Shock(RequestModel):
    demand: int = Field(0, ge=-100, le=500)
    delay: int = Field(0, ge=0, le=365)
    budget: int = Field(0, ge=-100, le=500)
    cost: int = Field(0, ge=-99, le=500)
    existing: bool = True
    future: bool = True
    first: int = 1
    last: int | None = None
    skus: tuple[str, ...] = ()
    category: str | None = None
    supplier: int | None = None


class Simulation(Solve):
    scenario: Shock = Shock()
    factors: set[Literal["demand", "delay", "budget", "cost"]] = set()
    save_as: str | None = Field(None, min_length=1, max_length=150)


class Explanation(Budget):
    sku: str = Field(min_length=1)
    action: str | None = None

    @model_validator(mode="after")
    def check_action(self):
        if self.action is not None and self.action not in ACTIONS:
            raise ValueError("Action")
        return self


class Comparison(Budget):
    backtest: bool = False
    end: date | None = None
    count: int = Field(1, ge=1, le=3)
    policies: tuple[Literal["P1", "P2", "P3", "H"], ...] = POLICIES
    shock: Literal[0, 30] = 0
