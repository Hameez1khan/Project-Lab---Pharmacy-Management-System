from django import forms
from .models import Product, Batch

class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "dosage_form", "barcode", "category", "manufacturer", "selling_price", "purchase_cost", "min_stock", "prescription_required"]

class BatchForm(forms.ModelForm):
    class Meta:
        model = Batch
        fields = ["product", "batch_number", "expiry_date", "quantity", "purchase_cost", "discount_percent"]
        widgets = {"expiry_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["product"].queryset = Product.objects.filter(active=True)
        self.fields["discount_percent"].max_value = 100
        self.fields["discount_percent"].widget.attrs["max"] = 100
        if self.instance.pk:
            # Stock changes must go through the reasoned adjustment workflow.
            self.fields.pop("quantity")
            self.fields["product"].disabled = True

class AdjustmentForm(forms.Form):
    change = forms.IntegerField(min_value=-1000000, max_value=1000000)
    reason = forms.CharField(min_length=3, max_length=500, widget=forms.Textarea(attrs={"rows":3}))

    def clean_change(self):
        value = self.cleaned_data["change"]
        if value == 0:
            raise forms.ValidationError("", code="zero_change")
        return value
