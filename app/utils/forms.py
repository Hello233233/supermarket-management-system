"""Shared WTForms helpers and common forms."""

from __future__ import annotations

from datetime import date

from flask_wtf import FlaskForm
from wtforms import PasswordField, SelectField, StringField, TelField
from wtforms.validators import DataRequired, Length, Optional, ValidationError

from app.models.enums import EmploymentStatus, StaffRole


def strip_filter(value: str | None) -> str | None:
    return value.strip() if isinstance(value, str) else value


def optional_password() -> list:
    return [Optional(), Length(min=8, max=128)]


def validate_phone(_form, field) -> None:
    value = field.data or ""
    allowed = set("0123456789+-() ")
    if any(character not in allowed for character in value):
        raise ValidationError("Phone numbers may only contain digits and basic separators.")


def validate_date_order(manufacture_date: date, expiry_date: date) -> None:
    if manufacture_date > expiry_date:
        raise ValidationError("Manufacture date must not be later than expiry date.")


class BaseAppForm(FlaskForm):
    class Meta:
        csrf = True


class LoginForm(BaseAppForm):
    account = StringField(
        "Account", validators=[DataRequired(), Length(max=50)], filters=[strip_filter]
    )
    password = PasswordField("Password", validators=[DataRequired(), Length(max=128)])


class StaffCreateForm(BaseAppForm):
    staff_id = StringField(
        "Staff ID", validators=[DataRequired(), Length(max=32)], filters=[strip_filter]
    )
    staff_name = StringField(
        "Staff Name", validators=[DataRequired(), Length(max=100)], filters=[strip_filter]
    )
    account = StringField(
        "Account", validators=[DataRequired(), Length(max=50)], filters=[strip_filter]
    )
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8, max=128)])
    role = SelectField(
        "Role",
        choices=[(role.value, role.label) for role in StaffRole],
        coerce=int,
        validators=[DataRequired()],
    )
    employment_status = SelectField(
        "Employment Status",
        choices=[
            (status.value, "Active" if status.value == 1 else "Inactive")
            for status in EmploymentStatus
        ],
        coerce=int,
        validators=[DataRequired()],
    )
    staff_phone = TelField(
        "Phone",
        validators=[Optional(), Length(max=20), validate_phone],
        filters=[strip_filter],
    )


class StaffUpdateForm(BaseAppForm):
    staff_name = StringField(
        "Staff Name", validators=[Optional(), Length(max=100)], filters=[strip_filter]
    )
    password = PasswordField("Password", validators=optional_password())
    role = SelectField(
        "Role",
        choices=[(role.value, role.label) for role in StaffRole],
        coerce=int,
        validators=[Optional()],
    )
    employment_status = SelectField(
        "Employment Status",
        choices=[
            (status.value, "Active" if status.value == 1 else "Inactive")
            for status in EmploymentStatus
        ],
        coerce=int,
        validators=[Optional()],
    )
    staff_phone = TelField(
        "Phone",
        validators=[Optional(), Length(max=20), validate_phone],
        filters=[strip_filter],
    )
