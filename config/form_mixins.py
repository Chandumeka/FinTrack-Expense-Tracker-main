"""
config/form_mixins.py
---------------------
Small helper shared by every form in the project.

Django forms render plain <input> tags. Bootstrap 5 needs CSS classes
(form-control, form-select, is-invalid). Instead of repeating attrs={"class": ...}
on every field, this mixin adds them automatically.
"""

from django import forms


class BootstrapFormMixin:
    """Adds Bootstrap 5 classes to every widget and marks invalid fields."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                css = "form-check-input"
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                css = "form-select"
            else:
                css = "form-control"
            self._add_class(widget, css)

    @staticmethod
    def _add_class(widget, css_class):
        existing = widget.attrs.get("class", "")
        if css_class not in existing.split():
            widget.attrs["class"] = f"{existing} {css_class}".strip()

    def full_clean(self):
        super().full_clean()
        # After validation, flag every field that has an error so Bootstrap
        # draws it with a red border.
        for name in self._errors or {}:
            if name in self.fields:
                self._add_class(self.fields[name].widget, "is-invalid")
