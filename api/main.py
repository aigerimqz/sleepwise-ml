"""SleepWise API. It loads the saved models and never trains them."""

import mimetypes
import sys
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic_core import PydanticCustomError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sleepwise.predict import explain, predict, tips, to_hours

TIME = r"^([01]\d|2[0-3]):[0-5]\d$"


def check_meal_order(first_meal, last_meal):
    if to_hours(last_meal) <= to_hours(first_meal):
        raise PydanticCustomError("meal_order", "The last meal must be later than the first meal")


class Person(BaseModel):
    model_config = ConfigDict(extra="forbid")

    first_meal: str = Field(pattern=TIME)
    last_meal: str = Field(pattern=TIME)
    meals_per_day: int = Field(ge=1, le=15)
    coffee_cups: float = Field(ge=0, le=10)
    tea_cups: float = Field(ge=0, le=10)
    last_caffeine: str = Field(default="12:00", pattern=TIME)
    alcohol_drinks: float = Field(ge=0, le=10)
    moderate_min_week: float = Field(ge=0, le=2000)
    vigorous_min_week: float = Field(ge=0, le=1000)
    sitting_hours_day: float = Field(ge=0, le=18)
    age: int = Field(ge=18, le=60)
    sex: Literal["female", "male"]
    height_cm: float = Field(ge=130, le=220)
    weight_kg: float = Field(ge=35, le=250)

    @model_validator(mode="after")
    def check_meals(self):
        check_meal_order(self.first_meal, self.last_meal)
        return self


class Changes(BaseModel):
    """Only habits can be changed. Age, sex, height and weight are not allowed here."""

    model_config = ConfigDict(extra="forbid")

    first_meal: str | None = Field(default=None, pattern=TIME)
    last_meal: str | None = Field(default=None, pattern=TIME)
    coffee_cups: float | None = Field(default=None, ge=0, le=10)
    tea_cups: float | None = Field(default=None, ge=0, le=10)
    last_caffeine: str | None = Field(default=None, pattern=TIME)
    alcohol_drinks: float | None = Field(default=None, ge=0, le=10)
    moderate_min_week: float | None = Field(default=None, ge=0, le=2000)


class WhatIf(BaseModel):
    person: Person
    changes: Changes

    def changed_person(self):
        return {**self.person.model_dump(), **self.changes.model_dump(exclude_none=True)}

    @model_validator(mode="after")
    def check_changed_person(self):
        person = self.changed_person()
        check_meal_order(person["first_meal"], person["last_meal"])
        return self


app = FastAPI(title="SleepWise API")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/predict")
def predict_person(person: Person):
    data = person.model_dump()
    result = predict(data)
    for task in ["T1", "T3"]:
        result[task]["factors"] = explain(data, task)
    result["tips"] = tips(data)
    return result


@app.post("/whatif")
def what_if(request: WhatIf):
    return {
        "before": predict(request.person.model_dump()),
        "after": predict(request.changed_person()),
    }


mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")

DIST = ROOT / "frontend" / "dist"
if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True))
