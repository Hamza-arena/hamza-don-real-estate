from flask_wtf import FlaskForm
from wtforms import DecimalField, IntegerField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, InputRequired, Length, NumberRange, Optional, ValidationError


class PropertyForm(FlaskForm):
    title = StringField("Listing title", validators=[DataRequired(), Length(min=4, max=180)])
    city_id = SelectField("City", coerce=int, validators=[InputRequired()])
    neighborhood_id = SelectField("Area / neighborhood", coerce=int, validators=[InputRequired()])
    property_type_id = SelectField("Property type", coerce=int, validators=[InputRequired()])
    asking_price_pkr = DecimalField(
        "Asking price (PKR)", places=2, validators=[InputRequired(), NumberRange(min=1)]
    )
    area_sqft = IntegerField("Area (sq ft)", validators=[InputRequired(), NumberRange(min=1, max=10_000_000)])
    bedrooms = IntegerField("Bedrooms", validators=[InputRequired(), NumberRange(min=0, max=30)])
    bathrooms = IntegerField("Bathrooms", validators=[InputRequired(), NumberRange(min=0, max=30)])
    condition = SelectField(
        "Condition",
        choices=[("good", "Good"), ("fair", "Fair"), ("needs_repair", "Needs repair")],
        validators=[DataRequired()],
    )
    description = TextAreaField("Description", validators=[Optional(), Length(max=4000)])
    submit = SubmitField("Save listing")

    def validate_neighborhood_id(self, field):
        from backend.db_models import Neighborhood

        neighborhood = Neighborhood.query.get(field.data)
        if neighborhood is None or neighborhood.city_id != self.city_id.data:
            raise ValidationError("Choose an area that belongs to the selected city.")


class SearchForm(FlaskForm):
    query_text = StringField("Area or keyword", validators=[Optional(), Length(max=160)])
    city = StringField("City", validators=[Optional(), Length(max=100)])
    property_type = SelectField(
        "Property type",
        choices=[("", "Any type"), ("house", "House"), ("apartment", "Apartment"), ("plot", "Plot"), ("commercial", "Commercial")],
        validators=[Optional()],
    )
    min_price_pkr = DecimalField("Minimum budget (PKR)", places=2, validators=[Optional(), NumberRange(min=1)])
    max_price_pkr = DecimalField("Maximum budget (PKR)", places=2, validators=[Optional(), NumberRange(min=1)])
    min_bedrooms = IntegerField("Minimum bedrooms", validators=[Optional(), NumberRange(min=0, max=30)])
    goal = SelectField(
        "Recommendation priority",
        choices=[("balanced", "Balanced"), ("low_risk", "Lower risk"), ("high_return", "Higher return")],
        validators=[DataRequired()],
    )
    submit = SubmitField("Find properties")

    def validate_max_price_pkr(self, field):
        if field.data is not None and self.min_price_pkr.data is not None and field.data < self.min_price_pkr.data:
            raise ValidationError("Maximum budget must be at least the minimum budget.")


class DeleteForm(FlaskForm):
    pass
