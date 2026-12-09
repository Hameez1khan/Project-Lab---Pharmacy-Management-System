from django import forms
from django.contrib.auth.forms import SetPasswordForm
from .models import User, Product, Batch, Supplier, PurchaseOrder, Delivery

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

class TeamUserEditForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["role", "is_active"]

class TeamPasswordResetForm(SetPasswordForm):
    pass

class AdminPasswordChangeForm(SetPasswordForm):
    target_user = forms.ModelChoiceField(queryset=User.objects.order_by("username"), required=False)
    old_password = forms.CharField(widget=forms.PasswordInput)

    def __init__(self, administrator, data=None):
        self.administrator = administrator
        super().__init__(administrator, data)
        self.fields["target_user"].initial = administrator.pk

    def clean_old_password(self):
        password = self.cleaned_data["old_password"]
        if not self.administrator.check_password(password):
            raise forms.ValidationError("Incorrect current password.", code="password_incorrect")
        return password

    def clean(self):
        # SetPasswordForm validates password similarity against the selected account.
        self.user = self.cleaned_data.get("target_user") or self.administrator
        return super().clean()

class SupplierForm(forms.ModelForm):
    class Meta:
        model=Supplier
        fields=["name","contact_person","email","phone","address","lead_time_days","active"]

class OrderForm(forms.ModelForm):
    class Meta:
        model=PurchaseOrder
        fields=["supplier","order_date","expected_date","notes"]
        widgets={"order_date":forms.DateInput(attrs={"type":"date"},format="%Y-%m-%d"),"expected_date":forms.DateInput(attrs={"type":"date"},format="%Y-%m-%d"),"notes":forms.Textarea(attrs={"rows":3})}

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields["supplier"].queryset=Supplier.objects.filter(active=True)

class DeliveryForm(forms.ModelForm):
    class Meta:
        model=Delivery
        fields=["supplier","reference","received_date","notes"]
        widgets={"received_date":forms.DateInput(attrs={"type":"date"},format="%Y-%m-%d"),"notes":forms.Textarea(attrs={"rows":3})}

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields["supplier"].queryset=Supplier.objects.filter(active=True)

class OrderLineForm(forms.Form):
    product=forms.ModelChoiceField(queryset=Product.objects.filter(active=True))
    quantity=forms.IntegerField(min_value=1,max_value=1000000)
    unit_cost=forms.DecimalField(max_digits=12,decimal_places=2,min_value=0,required=False)

class DeliveryLineForm(OrderLineForm):
    order_line_id=forms.IntegerField(required=False,widget=forms.HiddenInput())
    batch_number=forms.CharField(max_length=80)
    expiry_date=forms.DateField(widget=forms.DateInput(attrs={"type":"date"},format="%Y-%m-%d"))
