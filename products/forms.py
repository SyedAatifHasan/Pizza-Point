from django import forms
from .models import *

class PizzaForm(forms.ModelForm):
    class Meta:
        model = Pizza
        fields = ['category', 'pizza_name', 'description', 'price', 'images', 'discount']
        widgets = {
            'category': forms.Select(attrs={'class': 'form-control'}),
            'pizza_name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Describe the pizza...'}),
            'price': forms.NumberInput(attrs={'class': 'form-control'}),
            'images': forms.FileInput(attrs={'class': 'form-control'}),
            'discount': forms.Select(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # only show active discounts
        self.fields['discount'].queryset = Discount.objects.filter(active=True)

class PizzaCategoryForm(forms.ModelForm):
    class Meta:
        model = PizzaCategory
        fields = ['category_name']
        widgets = {
            'category_name': forms.TextInput(attrs={'class': 'form-control'})
        }

class AssignDeliveryForm(forms.ModelForm):
    class Meta:
        model = Cart
        fields = ['delivery_boy']
        widgets = {
            'delivery_boy': forms.Select(attrs={'class': 'form-control'})
        }

class DiscountForm(forms.ModelForm):
    class Meta:
        model = Discount
        fields = ['name', 'percentage', 'active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'percentage': forms.NumberInput(attrs={'class': 'form-control'}),
            'active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

class ReviewForm(forms.ModelForm):
    class Meta:
        model  = Review
        fields = ['stars', 'comment']
        widgets = {
            'stars':   forms.HiddenInput(),           # driven by star JS
            'comment': forms.Textarea(attrs={
                'class':       'form-control',
                'rows':        3,
                'placeholder': 'Share your experience…',
            }),
        }