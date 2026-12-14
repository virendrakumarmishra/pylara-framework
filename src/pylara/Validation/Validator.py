# pylara-framework/src/pylara/Validation/Validator.py
import re


class ValidationException(Exception):
    """Raised when incoming request data fails validation rules."""

    def __init__(self, errors: dict[str, list[str]], message: str = "The given data was invalid."):
        super().__init__(message)
        self.message = message
        self.errors = errors


class Validator:
    EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

    def __init__(self, data: dict, rules: dict[str, str | list[str]]):
        self.data = data or {}
        self.rules = rules
        self._errors: dict[str, list[str]] = {}
        self._validated: dict = {}
        self._ran = False

    def validate(self) -> dict:
        """Run validation and raise ValidationException on failure, else return validated data."""
        if self.fails():
            raise ValidationException(self._errors)
        return self._validated

    def fails(self) -> bool:
        if not self._ran:
            self._run()
        return bool(self._errors)

    def errors(self) -> dict[str, list[str]]:
        if not self._ran:
            self._run()
        return self._errors

    def _run(self) -> None:
        self._ran = True
        self._errors = {}
        self._validated = {}

        for field, raw_rules in self.rules.items():
            rule_list = raw_rules.split("|") if isinstance(raw_rules, str) else list(raw_rules)
            value = self.data.get(field)
            is_nullable = "nullable" in rule_list

            if is_nullable and (value is None or value == ""):
                self._validated[field] = value
                continue

            field_failed = False
            for rule in rule_list:
                if rule == "nullable":
                    continue
                err = self._check_rule(field, value, rule, rule_list)
                if err:
                    self._errors.setdefault(field, []).append(err)
                    field_failed = True

            if not field_failed and field in self.data:
                self._validated[field] = value

    def _check_rule(self, field: str, value, rule: str, all_rules: list[str]) -> str | None:
        label = field.replace("_", " ")
        param = None
        if ":" in rule:
            rule_name, param = rule.split(":", 1)
        else:
            rule_name = rule

        if rule_name == "required":
            if value is None or (isinstance(value, str) and value.strip() == "") or value == []:
                return f"The {label} field is required."
            return None

        # Skip other rules if field is missing/empty and not required
        if value is None or value == "":
            return None

        if rule_name == "string":
            if not isinstance(value, str):
                return f"The {label} field must be a string."

        elif rule_name == "integer":
            if isinstance(value, bool) or not (isinstance(value, int) or (isinstance(value, str) and value.lstrip("-").isdigit())):
                return f"The {label} field must be an integer."

        elif rule_name == "boolean":
            if not isinstance(value, bool) and str(value).lower() not in ("0", "1", "true", "false"):
                return f"The {label} field must be true or false."

        elif rule_name == "email":
            if not isinstance(value, str) or not self.EMAIL_REGEX.match(value):
                return f"The {label} field must be a valid email address."

        elif rule_name == "min":
            limit = int(param)
            if "integer" in all_rules and isinstance(value, (int, str)):
                if int(value) < limit:
                    return f"The {label} field must be at least {limit}."
            elif hasattr(value, "__len__") and len(value) < limit:
                return f"The {label} field must be at least {limit} characters."

        elif rule_name == "max":
            limit = int(param)
            if "integer" in all_rules and isinstance(value, (int, str)):
                if int(value) > limit:
                    return f"The {label} field must not be greater than {limit}."
            elif hasattr(value, "__len__") and len(value) > limit:
                return f"The {label} field must not be greater than {limit} characters."

        elif rule_name == "confirmed":
            confirmation = self.data.get(f"{field}_confirmation")
            if value != confirmation:
                return f"The {label} field confirmation does not match."

        return None