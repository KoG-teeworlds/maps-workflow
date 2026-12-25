import re
from typing import List, Optional

from pydantic import BaseModel

from maps_workflow.baserule import BaseRule
from maps_workflow.exceptions import RuleViolationError


class ValidParams(BaseModel):
    field: str
    type: str
    regex: Optional[str] = None
    values: Optional[List[str]] = []


class Valid(BaseRule):
    params: ValidParams

    def get_params_model(self):
        return ValidParams

    def __settings(self) -> dict[str, list[str]]:
        found: dict[str, list[str]] = {}
        for line in self.map_file.info.settings:
            name, _, value = line.strip().partition(" ")
            if value.strip():
                found.setdefault(name, []).append(value.strip())
        return found

    def __handle_noop(self, value: str):
        return RuleViolationError(message="Type not implemented!", errors=[])

    def __handle_regex(self, value: str):
        if self.params.regex and re.match(self.params.regex, value):
            return None
        return RuleViolationError(
            message=f'"{value}" does not match "{self.params.regex}".',
            errors=[value, "!=", self.params.regex],
        )

    def __handle_list(self, value: str):
        for val in value.split(","):
            if val.strip() not in self.params.values:
                return RuleViolationError(
                    message=f'"{val.strip()}" in "{self.params.field}" is not in {self.params.values}',
                    errors=[val.strip(), "in", self.params.values],
                )
        return None

    def evaluate(self):
        handler = {"list": self.__handle_list, "regex": self.__handle_regex}.get(self.params.type, self.__handle_noop)
        results = [handler(value) for value in self.__settings().get(self.params.field, [])]
        return [violation for violation in results if violation is not None]

    def explain(self):
        if self.map_file is not None and self.params.field in self.__settings():
            return f"A value in '{self.params.field}' is not a valid option"
        return f"Setting '{self.params.field}' must only contain allowed values when present"
