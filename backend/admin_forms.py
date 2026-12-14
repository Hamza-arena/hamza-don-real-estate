from flask_wtf import FlaskForm
from wtforms import BooleanField, DateTimeLocalField, DecimalField, IntegerField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import InputRequired, Length, NumberRange, Optional

from backend.extensions import db


def make_admin_form(model, model_by_table, instance=None):
    """Build a typed, server-validated form for one whitelisted ORM model."""
    fields = {}
    for column in model.__table__.columns:
        if column.primary_key or column.name in {"created_at", "updated_at", "password_hash"}:
            continue
        foreign_key = next(iter(column.foreign_keys), None)
        required = not column.nullable and column.default is None and column.server_default is None
        validators = [InputRequired()] if required else [Optional()]

        if foreign_key is not None:
            target_model = model_by_table[foreign_key.column.table.name]
            choices = [] if required else [("", "— none —")]
            for target in target_model.query.limit(500).all():
                label = next(
                    (getattr(target, key) for key in ("title", "name", "public_id", "email") if getattr(target, key, None)),
                    f"Record {target.id}",
                )
                choices.append((str(target.id), str(label)))
            selected_id = getattr(instance, column.name, None) if instance is not None else None
            if selected_id is not None and all(value != str(selected_id) for value, _label in choices):
                selected = db.session.get(target_model, selected_id)
                if selected is not None:
                    label = next(
                        (getattr(selected, key) for key in ("title", "name", "public_id", "email") if getattr(selected, key, None)),
                        f"Record {selected.id}",
                    )
                    choices.append((str(selected.id), str(label)))
            fields[column.name] = SelectField(
                column.name.replace("_", " ").title(),
                choices=choices,
                coerce=lambda value: int(value) if value not in (None, "") else None,
                validators=validators,
            )
        elif isinstance(column.type, db.Boolean):
            fields[column.name] = BooleanField(column.name.replace("_", " ").title())
        elif isinstance(column.type, db.Integer):
            fields[column.name] = IntegerField(
                column.name.replace("_", " ").title(),
                validators=validators + [NumberRange(min=0)] if column.name in {"bedrooms", "bathrooms", "area_sqft", "rank"} else validators,
            )
        elif isinstance(column.type, db.Numeric):
            fields[column.name] = DecimalField(column.name.replace("_", " ").title(), places=4, validators=validators)
        elif isinstance(column.type, db.DateTime):
            fields[column.name] = DateTimeLocalField(
                column.name.replace("_", " ").title(), format="%Y-%m-%dT%H:%M", validators=validators
            )
        elif isinstance(column.type, db.Text):
            fields[column.name] = TextAreaField(
                column.name.replace("_", " ").title(), validators=validators + [Length(max=10000)]
            )
        else:
            max_length = getattr(column.type, "length", None) or 500
            fields[column.name] = StringField(
                column.name.replace("_", " ").title(), validators=validators + [Length(max=max_length)]
            )
    fields["submit"] = SubmitField("Save record")
    return type(f"{model.__name__}AdminForm", (FlaskForm,), fields)
