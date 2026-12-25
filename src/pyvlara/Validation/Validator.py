# pyvlara-framework/src/pyvlara/Validation/Validator.py
import re
from pyvlara.Http.UploadedFile import UploadedFile


class ValidationException(Exception):
    """Raised when incoming request data fails validation rules."""

    def __init__(self, errors: dict[str, list[str]], message: str = "The given data was invalid."):
        super().__init__(message)
        self.message = message
        self.errors = errors


class Validator:
    EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "gif", "bmp", "svg", "webp"}
    IMAGE_MIMES = {
        "image/jpeg",
        "image/png",
        "image/gif",
        "image/bmp",
        "image/svg+xml",
        "image/webp",
    }

    def __init__(
        self,
        data: dict,
        rules: dict[str, str | list[str]],
        messages: dict[str, str] | None = None,
    ):
        self.data = data or {}
        self.rules = rules
        self.messages = messages or {}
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

    def _is_empty_file(self, value) -> bool:
        if isinstance(value, UploadedFile):
            return not value.is_valid()
        if isinstance(value, list) and value and all(isinstance(v, UploadedFile) for v in value):
            return not any(v.is_valid() for v in value)
        return False

    def _is_file_context(self, value, all_rules: list[str]) -> bool:
        if isinstance(value, UploadedFile):
            return True
        if isinstance(value, list) and value and all(isinstance(v, UploadedFile) for v in value):
            return True
        file_markers = ("file", "image", "mimes:", "mimetypes:")
        return any(r == marker or r.startswith(marker) for r in all_rules for marker in file_markers)

    def _run(self) -> None:
        self._ran = True
        self._errors = {}
        self._validated = {}

        for field, raw_rules in self.rules.items():
            rule_list = raw_rules.split("|") if isinstance(raw_rules, str) else list(raw_rules)
            value = self.data.get(field)
            is_nullable = "nullable" in rule_list

            if is_nullable and (value is None or value == "" or self._is_empty_file(value)):
                self._validated[field] = value
                continue

            field_failed = False
            for rule in rule_list:
                if rule == "nullable":
                    continue
                err = self._check_rule(field, value, rule, rule_list)
                if err:
                    rule_name = rule.split(":", 1)[0] if ":" in rule else rule
                    custom = self.messages.get(f"{field}.{rule_name}") or self.messages.get(field)
                    self._errors.setdefault(field, []).append(custom or err)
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
            if (
                value is None
                or (isinstance(value, str) and value.strip() == "")
                or value == []
                or self._is_empty_file(value)
            ):
                return f"The {label} field is required."
            return None

        # Skip other rules if field is missing/empty and not required
        if value is None or value == "" or value == [] or self._is_empty_file(value):
            return None

        if rule_name == "file":
            files = value if isinstance(value, list) else [value]
            if not files or not all(isinstance(f, UploadedFile) and f.is_valid() for f in files):
                return f"The {label} field must be a valid file."

        elif rule_name == "image":
            files = value if isinstance(value, list) else [value]
            for f in files:
                if (
                    not isinstance(f, UploadedFile)
                    or not f.is_valid()
                    or f.extension() not in self.IMAGE_EXTENSIONS
                    or f.mime_type().lower() not in self.IMAGE_MIMES
                ):
                    return f"The {label} field must be an image (jpg, jpeg, png, gif, bmp, svg, or webp)."

        elif rule_name == "mimes":
            allowed = {ext.strip().lower().lstrip(".") for ext in (param or "").split(",") if ext.strip()}
            files = value if isinstance(value, list) else [value]
            for f in files:
                if not isinstance(f, UploadedFile) or not f.is_valid() or f.extension() not in allowed:
                    allowed_str = ", ".join(sorted(allowed))
                    return f"The {label} field must be a file of type: {allowed_str}."

        elif rule_name == "mimetypes":
            allowed_mimes = {m.strip().lower() for m in (param or "").split(",") if m.strip()}
            files = value if isinstance(value, list) else [value]
            for f in files:
                if not isinstance(f, UploadedFile) or not f.is_valid() or f.mime_type().lower() not in allowed_mimes:
                    allowed_str = ", ".join(sorted(allowed_mimes))
                    return f"The {label} field must be a file of MIME type: {allowed_str}."

        elif rule_name == "string":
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
            if self._is_file_context(value, all_rules):
                files = value if isinstance(value, list) else [value]
                min_bytes = limit * 1024
                for f in files:
                    if isinstance(f, UploadedFile) and f.size() < min_bytes:
                        return f"The {label} field must be at least {limit} kilobytes."
            elif "integer" in all_rules and isinstance(value, (int, str)):
                if int(value) < limit:
                    return f"The {label} field must be at least {limit}."
            elif hasattr(value, "__len__") and len(value) < limit:
                return f"The {label} field must be at least {limit} characters."

        elif rule_name == "max":
            limit = int(param)
            if self._is_file_context(value, all_rules):
                files = value if isinstance(value, list) else [value]
                max_bytes = limit * 1024
                for f in files:
                    if isinstance(f, UploadedFile) and f.size() > max_bytes:
                        return f"The {label} field must not be greater than {limit} kilobytes."
            elif "integer" in all_rules and isinstance(value, (int, str)):
                if int(value) > limit:
                    return f"The {label} field must not be greater than {limit}."
            elif hasattr(value, "__len__") and len(value) > limit:
                return f"The {label} field must not be greater than {limit} characters."

        elif rule_name == "confirmed":
            confirmation = self.data.get(f"{field}_confirmation")
            if value != confirmation:
                return f"The {label} field confirmation does not match."

        return None