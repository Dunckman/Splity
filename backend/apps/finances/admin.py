from django.contrib import admin
from .models import *


admin.site.register(Expense)
admin.site.register(Repayment)
admin.site.register(ExpenseShare)