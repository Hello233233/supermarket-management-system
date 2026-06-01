"""Shared WTForms helpers and common forms."""

from __future__ import annotations

from datetime import date

from flask_wtf import FlaskForm
from wtforms import PasswordField, SelectField, StringField, TelField
from wtforms.validators import DataRequired, InputRequired, Length, Optional, ValidationError

from app.models.enums import EmploymentStatus, StaffRole


def strip_filter(value: str | None) -> str | None:
    return value.strip() if isinstance(value, str) else value


def optional_password() -> list:
    return [Optional(), Length(min=8, max=128, message="密码长度不能少于8个字符。")]


def validate_phone(_form, field) -> None:
    value = field.data or ""
    allowed = set("0123456789+-() ")
    if any(character not in allowed for character in value):
        raise ValidationError("手机号只能包含数字和常见分隔符。")


def validate_date_order(manufacture_date: date, expiry_date: date) -> None:
    if manufacture_date > expiry_date:
        raise ValidationError("生产日期不能晚于到期日期。")


class BaseAppForm(FlaskForm):
    class Meta:
        csrf = True


class LoginForm(BaseAppForm):
    account = StringField(
        "账号", validators=[DataRequired(), Length(max=50)], filters=[strip_filter]
    )
    password = PasswordField("密码", validators=[DataRequired(), Length(max=128)])


class StaffCreateForm(BaseAppForm):
    staff_id = StringField(
        "员工编号", validators=[DataRequired(), Length(max=32)], filters=[strip_filter]
    )
    staff_name = StringField(
        "员工姓名", validators=[DataRequired(), Length(max=100)], filters=[strip_filter]
    )
    account = StringField(
        "账号", validators=[DataRequired(), Length(max=50)], filters=[strip_filter]
    )
    password = PasswordField("密码", validators=[DataRequired(), Length(min=8, max=128, message="密码长度不能少于8个字符。")])
    role = SelectField(
        "角色",
        choices=[(role.value, role.label) for role in StaffRole],
        coerce=int,
        validators=[InputRequired()],
    )
    employment_status = SelectField(
        "在职状态",
        choices=[(status.value, status.label) for status in EmploymentStatus],
        coerce=int,
        validators=[InputRequired()],
    )
    staff_phone = TelField(
        "电话",
        validators=[Optional(), Length(max=20, message="电话不能超过20个字符。"), validate_phone],
        filters=[strip_filter],
    )


class StaffUpdateForm(BaseAppForm):
    staff_name = StringField(
        "员工姓名", validators=[Optional(), Length(max=100)], filters=[strip_filter]
    )
    password = PasswordField("密码", validators=optional_password())
    role = SelectField(
        "角色",
        choices=[(role.value, role.label) for role in StaffRole],
        coerce=int,
        validators=[Optional()],
    )
    employment_status = SelectField(
        "在职状态",
        choices=[(status.value, status.label) for status in EmploymentStatus],
        coerce=int,
        validators=[Optional()],
    )
    staff_phone = TelField(
        "电话",
        validators=[Optional(), Length(max=20, message="电话不能超过20个字符。"), validate_phone],
        filters=[strip_filter],
    )
